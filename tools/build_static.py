#!/usr/bin/env python3
"""포트폴리오 아티팩트 → 공개용 정적 사이트.

입력
  --src    아티팩트 index.html (covers/, thumb.jpg 가 같은 폴더에 있어야 함)
  --data   db_list 로 받은 jsonl 폴더: floors.jsonl, works.jsonl, site.jsonl
  --assets 업로드 파일 폴더: <opaque_id> 이름의 파일들 + assets.json(list_assets 결과)
  --config site.json (site_url, title, description, goatcounter)
  --out    출력 폴더 (통째로 GitHub Pages / Netlify 에 올림)
"""
import argparse, json, re, shutil, html
from pathlib import Path

EXT = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp', 'image/gif': '.gif',
       'video/mp4': '.mp4', 'video/webm': '.webm', 'audio/mpeg': '.mp3', 'audio/mp3': '.mp3',
       'audio/wav': '.wav', 'audio/x-wav': '.wav', 'audio/mp4': '.m4a', 'audio/aac': '.aac'}


def jsonl(p):
    out = []
    if not p.exists():
        return out
    for line in p.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line:
            d = json.loads(line)
            out.append({'id': d['id'], **(d.get('data') or {})})
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ('src', 'data', 'assets', 'config', 'out'):
        ap.add_argument('--' + k, required=k not in ('assets',))
    a = ap.parse_args()
    src, data, out = Path(a.src), Path(a.data), Path(a.out)
    cfg = json.loads(Path(a.config).read_text(encoding='utf-8'))

    floors = jsonl(data / 'floors.jsonl')
    works = [w for w in jsonl(data / 'works.jsonl') if not w.get('hidden')]
    prof = next((d for d in jsonl(data / 'site.jsonl') if d['id'] == 'profile'), {})
    prof.pop('id', None)

    # 업로드 파일: /_blob/<id> → media/<id>.<ext>
    types = {}
    if a.assets:
        meta = Path(a.assets) / 'assets.json'
        if meta.exists():
            for x in json.loads(meta.read_text(encoding='utf-8')).get('assets', []):
                types[x['opaque_id']] = x['content_type']
    used, missing = set(), set()

    def fix(u):
        m = re.fullmatch(r'/_blob/([\w.-]+)', u or '')
        if not m:
            return u
        i = m.group(1)
        f = Path(a.assets or '.') / i
        if not f.exists():
            missing.add(i)
            return ''
        used.add(i)
        return f'media/{i}{EXT.get(types.get(i, ""), "")}'

    for w in works:
        for k in ('img', 'video', 'audio'):
            if w.get(k):
                w[k] = fix(w[k])
        w['gallery'] = [g for g in (fix(g) for g in w.get('gallery') or []) if g]
    if prof.get('photo'):
        prof['photo'] = fix(prof['photo'])

    if out.exists():
        shutil.rmtree(out)
    (out / 'media').mkdir(parents=True)
    shutil.copytree(src.parent / 'covers', out / 'covers')
    for i in used:
        shutil.copy(Path(a.assets) / i, out / 'media' / f'{i}{EXT.get(types.get(i, ""), "")}')
    shutil.copy(src.parent / 'thumb.jpg', out / 'og.jpg')

    s = src.read_text(encoding='utf-8')
    blob = json.dumps({'floors': floors, 'works': works, 'profile': prof}, ensure_ascii=False).replace('</', '<\\/')
    s = s.replace('<script id="site-data" type="application/json"></script>',
                  f'<script id="site-data" type="application/json">{blob}</script>', 1)
    # 아티팩트 전용 태그·관리 링크 빼기
    s = re.sub(r'<link rel="artifact-thumbnail"[^>]*>\n?', '', s)
    s = re.sub(r'<meta name="claude:search"[^>]*>\n?', '', s)
    s = s.replace('<a href="#admin" id="toAdmin" hidden>카드 관리</a>', '')

    t, d = html.escape(cfg['title']), html.escape(cfg['description'])
    base = cfg.get('site_url', '').rstrip('/')
    img = f'{base}/og.jpg' if base else 'og.jpg'
    head = [f'<meta name="description" content="{d}">',
            f'<meta property="og:type" content="website">',
            f'<meta property="og:title" content="{t}">',
            f'<meta property="og:description" content="{d}">',
            f'<meta property="og:image" content="{html.escape(img)}">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            '<meta name="twitter:card" content="summary_large_image">']
    if base:
        head.append(f'<meta property="og:url" content="{html.escape(base)}/">')
        head.append(f'<link rel="canonical" href="{html.escape(base)}/">')
    gc = cfg.get('goatcounter', '').strip()
    if gc:  # 쿠키 없는 방문 통계 (goatcounter.com 무료 계정 코드)
        head.append(f'<script data-goatcounter="https://{html.escape(gc)}.goatcounter.com/count" '
                    'async src="https://gc.zgo.at/count.js"></script>')
    s = re.sub(r'<title>.*?</title>', f'<title>{t}</title>\n' + '\n'.join(head), s, count=1)
    (out / 'index.html').write_text(s, encoding='utf-8')
    (out / '.nojekyll').write_text('')

    n = sum(f.stat().st_size for f in out.rglob('*') if f.is_file())
    print(f'층 {len(floors)} · 카드 {len(works)} · 업로드 파일 {len(used)} · 전체 {n/1e6:.1f}MB → {out}')
    if missing:
        print('없는 업로드 파일(빈칸 처리):', ', '.join(sorted(missing)))


if __name__ == '__main__':
    main()

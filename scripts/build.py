#!/usr/bin/env python3
"""Build song lists + jackets for the arcade site's bounty board.

Sources
  chunithm, ongeki  arcade-songs (zetaraku), which tracks the official JP lists
  sdvx              SDVX INDEX (sdvxindex.com), which has a jacket per chart
                    (INF/GRV/HVN/VVD/XCD/MXM art), not just one per song
  iidx              Tachi (github.com/zkldi/Tachi), SP charts, newest
                    arcade version; IIDX has no jackets

Output (served by GitHub Pages, read by index.html):
  data/<game>.json         {"songs": [{t, a, c, img, k, s: [[diff, level, img?]]}]}
  jackets/<game>/<img>.jpg  small square JPEGs, downloaded once and kept

Only new jackets are downloaded; files already in jackets/ are reused, so
after the first run each daily run only fetches what was added.

Usage:  python scripts/build.py [chunithm ongeki sdvx]
Env:    ARCADE_SRC   arcade-songs base URL (a local folder works, for testing)
        SDVX_SONGS   SDVX INDEX song list, URL or path
                     (default: sources/sdvx-songs.json in this repo)
"""
import json, os, sys, time, io, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCADE_SRC = os.environ.get('ARCADE_SRC', 'https://dp4p6x0xfi5o9.cloudfront.net').rstrip('/')
SDVX_SONGS = os.environ.get('SDVX_SONGS') or os.path.join(ROOT, 'sources', 'sdvx-songs.json')
TACHI_SRC = os.environ.get('TACHI_SRC', 'https://raw.githubusercontent.com/zkldi/Tachi/main/db/seeds').rstrip('/')
JACKET_PX = 160   # site shows 36–52 px; 160 stays sharp on 3x phone screens
UA = {'User-Agent': 'arcade-data-builder (+https://github.com/boobufestu/arcade-data)'}

# Difficulty keys must match BOUNTY_GAMES[game].diffs[].k in index.html.
DIFFS = {
    'chunithm': {'basic': 'basic', 'advanced': 'advanced', 'expert': 'expert',
                 'master': 'master', 'ultima': 'ultima'},
    'ongeki':   {'basic': 'basic', 'advanced': 'advanced', 'expert': 'expert',
                 'master': 'master', 'lunatic': 'lunatic'},
    'sdvx':     {'novice': 'nov', 'advanced': 'adv', 'exhaust': 'exh', 'maximum': 'mxm',
                 'infinite': 'inf', 'gravity': 'grv', 'heavenly': 'hvn', 'vivid': 'vvd',
                 'exceed': 'xcd', 'ultimate': 'ult', 'nabla': 'nbl'},
}


def fetch(url, retries=3):
    if not url.startswith('http'):
        with open(url, 'rb') as f:
            return f.read()
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read()
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def level_str(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


# ── Sources → common shape ─────────────────────────────────────────────────
# Each song: {t, a, c, img: (key, url) | None, sheets: [(diff, level, (key, url) | None)]}
# A sheet's jacket is only set when it differs from the song's.

def from_arcade_songs(game):
    doc = json.loads(fetch(f'{ARCADE_SRC}/{game}/data.json'))
    jk = lambda name: (os.path.splitext(name)[0], f'{ARCADE_SRC}/{game}/img/cover/{name}') if name else None
    out = []
    for s in doc.get('songs', []):
        sheets = []
        for sh in s.get('sheets', []):
            if sh.get('type') == 'we':                        # WORLD'S END: not in the bounty form
                continue
            if (sh.get('regions') or {}).get('jp') is False:   # we play the JP versions
                continue
            d = DIFFS[game].get(sh.get('difficulty'))
            if d:
                sheets.append((d, level_str(sh.get('level')), jk(sh.get('imageName'))))
        if sheets and s.get('title'):
            out.append({'t': s['title'], 'a': s.get('artist') or '', 'c': s.get('category') or '',
                        'img': jk(s.get('imageName')), 'sheets': sheets})
    return out


def from_sdvx_index():
    doc = json.loads(fetch(SDVX_SONGS))
    songs = doc if isinstance(doc, list) else doc.get('songs', [])
    def jk(url):
        if not url:
            return None
        name = os.path.splitext(url.rsplit('/', 1)[-1])[0]   # jk_0001_4_b
        key = name.removeprefix('jk_').removesuffix('_b')      # 0001_4
        return (key, url.replace('.com//', '.com/'))
    out = []
    for s in songs:
        sid = s.get('songid')
        if not sid or not s.get('title'):
            continue
        song_jk = jk(f'https://sdvxindex.com/img/{sid}_{s.get("ascii", "")}/jk_{sid}_1_b.webp')
        sheets = []
        for x in s.get('difficulties', []):
            d = DIFFS['sdvx'].get(x.get('type'))
            if not d:
                continue
            own = jk(x.get('jacketArtPath'))
            sheets.append((d, level_str(x.get('level')), own if own and own[0] != song_jk[0] else None))
        if sheets:
            out.append({'t': s['title'], 'a': s.get('artist') or '',
                        'c': ' / '.join(s.get('genres') or []), 'img': song_jk, 'sheets': sheets})
    return out


def from_tachi_iidx():
    """SP charts from the newest arcade version in Tachi's song database.

    IIDX has no song jackets, so songs come without images (the site shows
    its IIDX tile). Beginner and 2dxtra / OMNIMIX charts are left out.
    """
    songs = json.loads(fetch(f'{TACHI_SRC}/songs-iidx.json'))
    charts = json.loads(fetch(f'{TACHI_SRC}/charts-iidx-sp.json'))
    diffs = {'NORMAL': 'normal', 'HYPER': 'hyper', 'ANOTHER': 'another', 'LEGGENDARIA': 'leggendaria'}
    latest = max(int(v) for ch in charts for v in ch.get('versions', []) if v.isdigit())
    by_song = {}
    for ch in charts:
        d = diffs.get(ch.get('difficulty'))
        if d and ch.get('isPrimary', True) and str(latest) in ch.get('versions', []):
            by_song.setdefault(ch['songID'], []).append((d, str(ch.get('level') or '')))
    order = list(diffs.values())
    out = []
    for s in songs:
        sheets = by_song.get(s['id'])
        if not sheets or not s.get('title'):
            continue
        sheets.sort(key=lambda r: order.index(r[0]))
        out.append({'t': s['title'], 'a': s.get('artist') or '', 'c': (s.get('data') or {}).get('genre') or '',
                    'img': None, 'k': (s.get('altTitles') or []) + (s.get('searchTerms') or []),
                    'sheets': [(d, lv, None) for d, lv in sheets]})
    print(f'iidx: version {latest}')
    return out


SOURCES = {'chunithm': lambda: from_arcade_songs('chunithm'),
           'ongeki':   lambda: from_arcade_songs('ongeki'),
           'sdvx':     from_sdvx_index,
           'iidx':     from_tachi_iidx}


# ── Jackets ────────────────────────────────────────────────────────────────

def save_jacket(key, url, out_dir):
    """Download one jacket → square JPEG. True if the file exists afterwards."""
    out = os.path.join(out_dir, key + '.jpg')
    if os.path.exists(out):
        return True
    try:
        im = Image.open(io.BytesIO(fetch(url))).convert('RGB')
        side = min(im.size)  # centre-crop to square (jackets already are, mostly)
        left, top = (im.width - side) // 2, (im.height - side) // 2
        im = im.crop((left, top, left + side, top + side)).resize((JACKET_PX, JACKET_PX), Image.LANCZOS)
        im.save(out, 'JPEG', quality=86, progressive=True)
        time.sleep(0.1)  # be gentle with fan-run servers
        return True
    except Exception as e:
        print(f'  ! jacket {key}: {e}', file=sys.stderr)
        return False


def build(game):
    songs = SOURCES[game]()
    out_dir = os.path.join(ROOT, 'jackets', game)
    os.makedirs(out_dir, exist_ok=True)

    wanted = {}
    for s in songs:
        for j in [s['img']] + [sh[2] for sh in s['sheets']]:
            if j:
                wanted[j[0]] = j[1]
    with ThreadPoolExecutor(4) as pool:
        ok = dict(zip(wanted, pool.map(lambda k: save_jacket(k, wanted[k], out_dir), wanted)))

    # Jackets that failed aren't referenced (the site would show a broken image);
    # a chart falls back to the song's jacket, a song to the coloured tile.
    good = lambda j: j[0] if j and ok.get(j[0]) else ''
    rows = []
    for s in songs:
        rows.append({'t': s['t'], 'a': s['a'], 'c': s['c'], 'img': good(s['img']), 'k': s.get('k') or [],
                     's': [[d, lv] + ([good(j)] if good(j) else []) for d, lv, j in s['sheets']]})

    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    with open(os.path.join(ROOT, 'data', f'{game}.json'), 'w', encoding='utf-8') as f:
        json.dump({'game': game, 'songs': rows}, f, ensure_ascii=False, separators=(',', ':'))
    failed = sum(1 for v in ok.values() if not v)
    print(f'{game}: {len(rows)} songs, {len(wanted)} jackets ({failed} failed)')


if __name__ == '__main__':
    for g in sys.argv[1:] or SOURCES:
        build(g)

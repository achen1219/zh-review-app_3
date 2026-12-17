"""Cut ChatGPT / Gemini picture sheets into study-card images and register them in the app.

Put downloaded images in card-art/inbox/ named either
    sheet-07.png / 101.jpg  a grid sheet (layout and characters come from sheets.json)
    拔.png / 檳榔.png     a single redo picture for that character (or pair)
then run
    py card-art/slice.py                 cut, install into images/cards/, rebuild card-images.js
    py card-art/slice.py --dry           cut and write review contact sheets only (nothing installed)
    py card-art/slice.py --from "C:\\Users\\me\\Downloads" --start 7
                                         take unnamed 'ChatGPT Image*' / 'Gemini_Generated_Image*' files
                                         from a folder, oldest first,
                                         as sheets 7, 8, 9 ... (check the contact sheets before trusting it)
    py card-art/slice.py --batch 1       unrenamed images in card-art/inbox (e.g. the downloads of one
                                         "10 sheets in one request" prompt), oldest first, as sheets
                                         1, 2, 3 ... (check the contact sheets: ChatGPT may reorder)
    py card-art/slice.py --manifest      only rebuild card-images.js from images/cards/

Every run writes card-art/review/<name>.png: the cut panels with their characters, so each
picture can be checked against what it is supposed to show before it goes live.
"""
import argparse, hashlib, json, re, shutil, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
INBOX, ORIG, REVIEW = HERE / 'inbox', HERE / 'originals', HERE / 'review'
OUT = REPO / 'images' / 'cards'
SIZE, QUALITY = 512, 82
FONT = r'C:\Windows\Fonts\msjhbd.ttc'
IMG_EXT = {'.png', '.jpg', '.jpeg', '.webp'}

SCENES = [s for f in ('scenes.json', 'scenes-earlier.json')           # 五上 sheets 1-43, earlier 101+
          for s in json.loads((HERE / f).read_text(encoding='utf-8'))['scenes']]
GROUPS = list(dict.fromkeys(s['chars'] for s in SCENES))  # '拔', '檳榔', ... (a "redo" scene repeats one)
GROUP_OF = {c: g for g in GROUPS for c in g}
SHEETS = {s['sheet']: s for s in json.loads((HERE / 'sheets.json').read_text(encoding='utf-8'))}
KID = json.loads((REPO / 'kid-definitions.json').read_text(encoding='utf-8'))['cards']


def fname(group):
    return f"u{ord(group[0]):04x}.webp"


# ---------- grid detection ----------
def _best_gutter(profile, expected, span):
    """Index near `expected` where the 1-D brightness/flatness profile looks most like a gutter."""
    lo, hi = max(1, int(expected - span)), min(len(profile) - 1, int(expected + span))
    seg = profile[lo:hi]
    if seg.size == 0 or seg.max() < 0.80:                    # no clear white gutter: trust the grid
        return int(expected)
    best = np.flatnonzero(seg >= seg.max() - 0.015)          # the whole white band, take its middle
    return lo + int(best[len(best) // 2])


def find_cuts(gray, cols, rows):
    h, w = gray.shape
    bright = gray / 255.0
    # a gutter column is bright AND flat along its length
    col_prof = bright.mean(axis=0) - bright.std(axis=0)
    row_prof = bright.mean(axis=1) - bright.std(axis=1)
    xs = [0] + [_best_gutter(col_prof, w * k / cols, w * 0.08) for k in range(1, cols)] + [w]
    ys = [0] + [_best_gutter(row_prof, h * k / rows, h * 0.08) for k in range(1, rows)] + [h]
    return xs, ys


def trim_light_edges(a, max_frac=0.10):
    """Trim near-white, flat border rows/cols left over from gutters (never more than max_frac a side)."""
    g = a.mean(axis=2) / 255.0
    def edge(prof_fn, n, from_start):
        limit = int(n * max_frac); k = 0
        while k < limit:
            idx = k if from_start else n - 1 - k
            line = prof_fn(idx)
            if line.mean() > 0.94 and line.std() < 0.03:
                k += 1
            else:
                break
        return k
    h, w = g.shape
    top = edge(lambda i: g[i, :], h, True); bot = edge(lambda i: g[i, :], h, False)
    left = edge(lambda i: g[:, i], w, True); right = edge(lambda i: g[:, i], w, False)
    return a[top:h - bot, left:w - right]


def to_card(arr):
    """Center-crop to a square and resize to SIZE."""
    h, w = arr.shape[:2]
    s = min(h, w)
    y0, x0 = (h - s) // 2, (w - s) // 2
    return Image.fromarray(arr[y0:y0 + s, x0:x0 + s]).resize((SIZE, SIZE), Image.LANCZOS)


def cut_sheet(path, sheet):
    im = Image.open(path).convert('RGB')
    a = np.asarray(im)
    xs, ys = find_cuts(a.mean(axis=2), sheet['cols'], sheet['rows'])
    panels = []
    pad = 3
    for r in range(sheet['rows']):
        for c in range(sheet['cols']):
            p = a[ys[r] + pad: ys[r + 1] - pad, xs[c] + pad: xs[c + 1] - pad]
            panels.append(to_card(trim_light_edges(p)))
    return panels[:len(sheet['panels'])], (im.size, xs, ys)


# ---------- review contact sheet ----------
def contact(title, items, dest):
    """items: [(group, PIL image)] -> labelled strip for a human check."""
    tile, lab = 300, 92
    cols = min(len(items), 3)
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * tile + (cols + 1) * 12, rows * (tile + lab) + (rows + 1) * 12 + 50), (250, 248, 255))
    d = ImageDraw.Draw(sheet)
    f_big, f_small, f_title = ImageFont.truetype(FONT, 46), ImageFont.truetype(FONT, 20), ImageFont.truetype(FONT, 26)
    d.text((12, 12), title, font=f_title, fill=(15, 118, 110))
    for i, (group, img) in enumerate(items):
        r, c = divmod(i, cols)
        x, y = 12 + c * (tile + 12), 62 + r * (tile + lab + 12)
        sheet.paste(img.resize((tile, tile)), (x, y))
        d.text((x, y + tile + 4), group, font=f_big, fill=(30, 41, 59))
        d.text((x + 60 * len(group), y + tile + 14), KID[group[0]]['en'][:28], font=f_small, fill=(100, 116, 139))
    REVIEW.mkdir(exist_ok=True)
    sheet.save(dest)
    return dest


# ---------- manifest ----------
def write_manifest():
    entries = {}
    for g in GROUPS:
        f = OUT / fname(g)
        if f.exists():
            v = hashlib.sha1(f.read_bytes()).hexdigest()[:8]
            for c in g:
                entries[c] = f"images/cards/{f.name}?v={v}"
    body = json.dumps(entries, ensure_ascii=False, indent=0).replace('\n', '')
    (REPO / 'card-images.js').write_text(
        "// Study-card pictures: character -> image path. Written by card-art/slice.py; do not edit by hand.\n"
        f"window.CARD_IMAGES = {body};\n", encoding='utf-8')
    have = sum(1 for g in GROUPS if (OUT / fname(g)).exists())
    print(f"card-images.js: {have}/{len(GROUPS)} pictures, {len(entries)} characters")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--manifest', action='store_true')
    ap.add_argument('--from', dest='src')
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--batch', type=int, metavar='START')
    args = ap.parse_args()
    if args.manifest:
        write_manifest(); return

    jobs = []   # (path, kind, key)
    if args.src:
        files = sorted((p for p in Path(args.src).iterdir()
                        if p.suffix.lower() in IMG_EXT
                        and p.name.lower().startswith(('chatgpt image', 'gemini_generated_image'))),
                       key=lambda p: p.stat().st_mtime)
        for i, p in enumerate(files):
            n = args.start + i
            if n in SHEETS:
                jobs.append((p, 'sheet', n))
    INBOX.mkdir(exist_ok=True)
    named = lambda p: re.fullmatch(r'(?:sheet[-_ ]?)?(\d+)', p.stem, re.I) or p.stem in GROUP_OF
    if args.batch:
        loose = sorted((p for p in INBOX.iterdir() if p.suffix.lower() in IMG_EXT and not named(p)),
                       key=lambda p: (p.stat().st_mtime, p.name))
        for i, p in enumerate(loose):
            if args.batch + i in SHEETS:
                jobs.append((p, 'sheet', args.batch + i))
    queued = {p for p, _, _ in jobs}
    for p in sorted(INBOX.iterdir()):
        if p.suffix.lower() not in IMG_EXT or p in queued:
            continue
        m = re.fullmatch(r'(?:sheet[-_ ]?)?(\d+)', p.stem, re.I)
        if m and int(m.group(1)) in SHEETS:
            jobs.append((p, 'sheet', int(m.group(1))))
        elif p.stem in GROUP_OF:
            jobs.append((p, 'single', GROUP_OF[p.stem]))
        else:
            print(f"  ? skipped {p.name} (name it sheet-NN.png or after its character)")
    if not jobs:
        print("nothing to do"); return

    OUT.mkdir(parents=True, exist_ok=True)
    for path, kind, key in jobs:
        if kind == 'sheet':
            sheet = SHEETS[key]
            panels, (size, xs, ys) = cut_sheet(path, sheet)
            items = list(zip(sheet['panels'], panels))
            title = f"Sheet {key:02d}  ←  {path.name}  {size[0]}×{size[1]}  cuts x={xs[1:-1]} y={ys[1:-1]}"
            dest = REVIEW / f"sheet-{key:02d}.png"
        else:
            items = [(key, to_card(np.asarray(Image.open(path).convert('RGB'))))]
            title = f"Single {key}  ←  {path.name}"
            dest = REVIEW / f"single-{fname(key)[:-5]}.png"
        contact(title, items, dest)
        print(f"{kind} {key}: {' '.join(g for g, _ in items)}  -> review/{dest.name}")
        if not args.dry:
            for group, img in items:
                img.save(OUT / fname(group), 'WEBP', quality=QUALITY, method=6)
            ORIG.mkdir(exist_ok=True)
            target = ORIG / (f"sheet-{key:02d}{path.suffix}" if kind == 'sheet' else f"{key}{path.suffix}")
            if path.parent == INBOX:
                shutil.move(str(path), target)
            else:
                shutil.copy2(path, target)
    if not args.dry:
        write_manifest()


if __name__ == '__main__':
    main()

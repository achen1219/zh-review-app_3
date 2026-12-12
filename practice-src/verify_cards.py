"""Proof sheets for the 260 study-card readings: each 生字 cropped from the publisher's
國語5上生字表.pdf together with its printed zhuyin (drawn as graphics, so a picture is the only
trustworthy source), next to the bopomofo the app's card shows.

Writes practice-src/proof/cards-NN.png
"""
import json, sys
from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PDF = r'C:\Users\herrs\OneDrive\Documents\中文課\康軒\康軒國語五上\大補帖\1.基本備課\01.國語5上生字表\國語5上生字表.pdf'
FONT = r'C:\Windows\Fonts\msjhbd.ttc'
lessons = json.loads((REPO / 'curriculum-g5a.json').read_text(encoding='utf-8'))['lessons']
raw = (REPO / 'game-data.js').read_text(encoding='utf-8')
E = json.loads(raw[raw.index('{'):raw.rindex('}') + 1])['entries']
kid = json.loads((REPO / 'kid-definitions.json').read_text(encoding='utf-8'))['cards']

page = pymupdf.open(PDF)[0]
# big glyphs = the 生字 themselves (headers and footer are other sizes)
glyphs = {}
for b in page.get_text('rawdict')['blocks']:
    for l in b.get('lines', []):
        for s in l['spans']:
            for c in s['chars']:
                r = pymupdf.Rect(c['bbox']) * page.rotation_matrix
                glyphs.setdefault(c['c'], []).append((s['size'], r))

rows = []
for i in range(1, 15):
    for ch in lessons[f"L{i}"]:
        cands = sorted(glyphs.get(ch, []), key=lambda t: -t[0])
        if not cands:
            print("not found:", ch); continue
        r = cands[0][1]
        w = r.width
        clip = pymupdf.Rect(r.x0 - 2, r.y0 - 3, r.x1 + w * 0.95, r.y1 + 3)   # char + zhuyin to its right
        pix = page.get_pixmap(matrix=pymupdf.Matrix(6, 6), clip=clip)
        rows.append((f"L{i}", ch, E[ch]['bopomofo'], kid[ch]['en'],
                     Image.frombytes('RGB', (pix.width, pix.height), pix.samples)))

out = HERE / 'proof'
out.mkdir(exist_ok=True)
f_big, f_mid = ImageFont.truetype(FONT, 36), ImageFont.truetype(FONT, 24)
PER, RH = 40, 96
for n in range(0, len(rows), PER):
    chunk = rows[n:n + PER]
    half = (len(chunk) + 1) // 2
    sheet = Image.new('RGB', (1500, 20 + RH * half), 'white')
    d = ImageDraw.Draw(sheet)
    for k, (L, ch, bp, en, im) in enumerate(chunk):
        col, row = divmod(k, half)
        x, y = 10 + col * 750, 10 + row * RH
        d.text((x, y + 26), f"{n + k + 1:3d} {L}", font=f_mid, fill=(120, 120, 120))
        crop = im.resize((max(1, int(im.width * (RH - 8) / im.height)), RH - 8))
        sheet.paste(crop, (x + 120, y + 2))
        d.text((x + 130 + crop.width, y + 22), bp, font=f_big, fill=(200, 0, 0))
        d.text((x + 300 + crop.width, y + 30), en[:22], font=f_mid, fill=(90, 90, 90))
    sheet.save(out / f"cards-{n // PER + 1:02d}.png")
print(f"{len(rows)} cards -> {len(range(0, len(rows), PER))} proof sheets")

"""Proof sheets for the 字音字形 readings: for every reading parsed by parse_ziyin.py, show the
zhuyin exactly as printed in the publisher PDF next to the zhuyin the parser assigned, so a
human can spot every mismatch. The PDF prints zhuyin with a zhuyin font whose text layer only
keeps the base character, so the picture is the only trustworthy source.

Writes practice-src/proof/ziyin-NN.png (about 36 rows each).
"""
import json, sys
from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
PDF = r'C:\Users\herrs\OneDrive\Documents\中文課\康軒\康軒國語五上\大補帖\1.基本備課\06.國語5上字音字形\國語5上字音字形.pdf'
ZHUYIN_SIZE = 22.0          # the zhuyin font is the only 22-pt font in the body
FONT = r'C:\Windows\Fonts\msjhbd.ttc'
data = json.loads((HERE / 'ziyin.json').read_text(encoding='utf-8'))
doc = pymupdf.open(PDF)

rows = []   # (lesson, member char, words, parsed zhuyin, PIL crop)
for pno, page in enumerate(doc):
    text = page.get_text()
    L = next((k for k in data if f"第{['一','二','三','四','五','六','七','八','九','十','十一','十二','十三','十四'][int(k[1:])-1]}課" in text), None)
    if not L:
        continue
    # zhuyin glyphs in reading order (rawdict order follows the columns)
    zglyphs = []
    for b in page.get_text('rawdict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                if abs(s['size'] - ZHUYIN_SIZE) < 0.5:
                    for c in s['chars']:
                        zglyphs.append(pymupdf.Rect(c['bbox']) * page.rotation_matrix)
    readings = [(m['char'], r) for g in data[L] for m in g['members'] for r in m['readings']]
    if len(zglyphs) != len(readings):
        print(f"{L}: {len(zglyphs)} printed zhuyin vs {len(readings)} parsed readings — check alignment")
    for (ch, r), rect in zip(readings, zglyphs):
        cx, cy = (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2
        hw, hh = max(rect.width / 2, 6) + 2, max(rect.height / 2, 6) + 2
        clip = pymupdf.Rect(cx - hw, cy - hh, cx + hw, cy + hh)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(5, 5), clip=clip)
        im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
        rows.append((L, ch, '、'.join(r['words']), r['zhuyin'] or '?', im))

out = HERE / 'proof'
out.mkdir(exist_ok=True)
f_big, f_mid = ImageFont.truetype(FONT, 34), ImageFont.truetype(FONT, 26)
PER = 36
for n in range(0, len(rows), PER):
    chunk = rows[n:n + PER]
    W, RH = 1500, 92
    sheet = Image.new('RGB', (W, 20 + RH * ((len(chunk) + 1) // 2)), 'white')
    d = ImageDraw.Draw(sheet)
    for i, (L, ch, words, z, im) in enumerate(chunk):
        col, row = divmod(i, (len(chunk) + 1) // 2)
        x, y = 10 + col * 750, 10 + row * RH
        d.text((x, y + 20), f"{n+i+1:3d} {L}", font=f_mid, fill=(120, 120, 120))
        d.text((x + 120, y + 14), ch, font=f_big, fill=(0, 0, 0))
        crop = im                                        # zhuyin as printed (vertical)
        scale = (RH - 8) / max(crop.height, 1)
        crop = crop.resize((max(1, int(crop.width * scale)), RH - 8))
        sheet.paste(crop, (x + 175, y + 2))
        d.text((x + 175 + crop.width + 14, y + 20), z, font=f_big, fill=(200, 0, 0))
        d.text((x + 175 + crop.width + 150, y + 26), words[:14], font=f_mid, fill=(60, 60, 60))
    sheet.save(out / f"ziyin-{n // PER + 1:02d}.png")
print(f"{len(rows)} readings -> {len(range(0, len(rows), PER))} proof sheets in practice-src/proof/")

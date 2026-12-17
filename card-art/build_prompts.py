"""Build the prompt sheets for the study-card pictures.

Reads  card-art/scenes.json          五上 L1-L14, one scene per character or pair (sheets 1-43)
       card-art/scenes-earlier.json  the earlier characters (二上-四下), backwards from 四下 (sheets 101+)
       card-art/earlier-order.json   the order (and lesson) of those earlier characters
Writes card-art/sheets.json          sheet -> grid layout + which characters, in panel order (both sets)
       card-art/prompts.html         五上: copy-paste page for ChatGPT
       card-art/prompts-gemini.html  earlier characters: copy-paste page for Gemini (Nano Banana 3)

Run:  py card-art/build_prompts.py
"""
import json, sys, html
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
EARLIER_FIRST_SHEET = 101

STYLE = ("soft pastel storybook illustration like a cozy children's picture book — gentle watercolor "
         "and colored-pencil texture; lavender, mint, peach and sky-blue palette; a few tiny sparkles; "
         "rounded, friendly shapes; cute chibi characters with big eyes. One simple, clear scene on a soft "
         "light background, so a 10-year-old understands it at a glance.")
NO_TEXT = ("VERY IMPORTANT: no text anywhere — no letters, words, numbers, Chinese characters, labels, "
           "captions, signs with writing, or speech bubbles.")


# ---------- ChatGPT prompts (五上) ----------
def sheet_prompt(scenes, cols, rows):
    n = len(scenes)
    if (cols, rows) == (3, 2):
        layout = ("ONE landscape image, 1536 × 1024, laid out as a 3 × 2 grid: six equal square panels, "
                  "three across and two down, separated by thin plain white gutters.")
        order = "Panels in reading order (top row left → right, then bottom row left → right):"
    else:
        layout = (f"ONE landscape image, 1536 × 1024, laid out as {n} equal panels side by side in a single row, "
                  "separated by thin plain white gutters.")
        order = "Panels from left to right:"
    lines = [f"Please create {layout} Each panel is its own little picture — keep every scene fully inside "
             "its panel and in the exact order listed.",
             "",
             f"Style (identical in every panel): {STYLE}",
             "",
             NO_TEXT,
             "",
             order]
    lines += [f"{i}. {s}" for i, s in enumerate(scenes, 1)]
    return "\n".join(lines)


def batch_prompt(sheets):
    """One ChatGPT request for several sheets: one separate image per sheet, in order."""
    n = len(sheets)
    grid = [s for s in sheets if (s['cols'], s['rows']) == (3, 2)]
    lines = [f"Please create {n} separate images, one after another: one image for each sheet below, "
             f"in this exact order (Sheet {sheets[0]['sheet']} first, Sheet {sheets[-1]['sheet']} last). "
             "Do not merge sheets, do not skip any, and do not change the order. If you can't make all of "
             "them in one go, make as many as you can in order and I'll say \"continue\".",
             ""]
    if grid:
        lines += ["Every image: ONE landscape image, 1536 × 1024, laid out as a 3 × 2 grid: six equal square "
                  "panels, three across and two down, separated by thin plain white gutters. Each panel is its "
                  "own little picture: keep every scene fully inside its panel, in the exact order listed "
                  "(top row left → right, then bottom row left → right).", ""]
    lines += [f"Style (identical in every panel of every image): {STYLE}", "", NO_TEXT]
    for k, s in enumerate(sheets, 1):
        lines += ["", f"Sheet {s['sheet']} (image {k} of {n})" + (
            ":" if (s['cols'], s['rows']) == (3, 2) else
            f": this one is different, ONE landscape image 1536 × 1024 with only {len(s['scenes'])} equal "
            "panels side by side in a single row, separated by thin plain white gutters. Panels left → right:")]
        lines += [f"{i}. {sc}" for i, sc in enumerate(s['scenes'], 1)]
    return "\n".join(lines)


def single_prompt(scene):
    return "\n".join([
        "Please create ONE square image, 1024 × 1024.",
        "",
        f"Style: {STYLE}",
        "",
        NO_TEXT,
        "",
        f"Scene: {scene}",
    ])


# ---------- Gemini prompts (earlier characters) ----------
# Panels are named by position, not numbered, so the model has no numbers to draw.
POS_GRID = ["Top left", "Top middle", "Top right", "Bottom left", "Bottom middle", "Bottom right"]
POS_ROW = ["Leftmost", "Second from left", "Third from left", "Fourth from left", "Rightmost"]
NO_TEXT_G = NO_TEXT[:-1] + ", and no panel numbers, titles, frames or borders."
GRID_G = ("ONE landscape image in a 3:2 aspect ratio, laid out as a 3 × 2 grid: six equal square panels, "
          "three across and two down, separated by thin plain white gutters that run straight across the "
          "whole image.")


def gemini_layout(n):
    if n == 6:
        return GRID_G, POS_GRID
    if n == 2:   # 16:9 keeps two panels close to square, so little is lost when they are cropped
        return ("ONE wide landscape image in a 16:9 aspect ratio with only 2 equal, nearly square panels side by "
                "side, separated by a thin plain white gutter.", ["Left", "Right"])
    return (f"ONE landscape image in a 3:2 aspect ratio with only {n} equal panels side by side in a single "
            "row, separated by thin plain white gutters.", POS_ROW[:n - 1] + POS_ROW[-1:])


def gemini_sheet_prompt(scenes):
    layout, pos = gemini_layout(len(scenes))
    lines = [f"Create {layout} Each panel is its own little picture: keep every scene fully inside its "
             "panel, exactly where it is listed.",
             "",
             f"Style (identical in every panel): {STYLE}",
             "",
             NO_TEXT_G,
             ""]
    lines += [f"{p}: {s}" for p, s in zip(pos, scenes)]
    return "\n".join(lines)


def gemini_batch_prompt(sheets):
    n = len(sheets)
    lines = [f"Create {n} separate images, one for each sheet below, in this exact order (Sheet "
             f"{sheets[0]['sheet']} first, Sheet {sheets[-1]['sheet']} last). Every sheet has different "
             "pictures: do not make several versions of one sheet, do not merge sheets, do not skip any.",
             "",
             f"Every image: {GRID_G} Each panel is its own little picture: keep every scene fully inside its "
             "panel, exactly where it is listed.",
             "",
             f"Style (identical in every panel of every image): {STYLE}",
             "",
             NO_TEXT_G]
    for k, s in enumerate(sheets, 1):
        layout, pos = gemini_layout(len(s['scenes']))
        lines += ["", f"Sheet {s['sheet']} (image {k} of {n})" + (
            ":" if len(s['scenes']) == 6 else f": this one is different, {layout}")]
        lines += [f"{p}: {sc}" for p, sc in zip(pos, s['scenes'])]
    return "\n".join(lines)


def gemini_single_prompt(scene):
    return "\n".join(["Create ONE square image (1:1 aspect ratio).", "", f"Style: {STYLE}", "",
                      NO_TEXT_G, "", f"Scene: {scene}"])


# ---------- shared ----------
def make_sheets(items, first, allow_tail=True):
    """Six pictures per sheet. A short tail becomes one single-row sheet, unless more pictures are
    still to come (then it waits, so sheet numbers never change as scenes are added).
    An item with "new_sheet": true starts a fresh sheet, so scenes added after a finished short
    sheet don't change it."""
    sheets, chunks = [], []
    for item in items:
        if not chunks or item.get('new_sheet') or len(chunks[-1]) == 6:
            chunks.append([])
        chunks[-1].append(item)
    for k, chunk in enumerate(chunks):
        if len(chunk) < 6 and not allow_tail and k == len(chunks) - 1:
            break
        cols, rows = (3, 2) if len(chunk) == 6 else (len(chunk), 1)
        sheets.append({"sheet": first + len(sheets), "cols": cols, "rows": rows,
                       "panels": [item['chars'] for item in chunk],
                       "scenes": [item['scene'] for item in chunk]})
    return sheets


PAGE_CSS = '''
  :root { --ink:#1e293b; --muted:#64748b; --line:#e2e8f0; --teal:#0d9488; --teal-dk:#0f766e; --lav:#f5f3ff; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:"Noto Sans TC","Microsoft JhengHei",system-ui,sans-serif; color:var(--ink);
         background:linear-gradient(160deg,#faf5ff,#f0fdfa); }
  .wrap { width:min(1000px,calc(100% - 28px)); margin:0 auto; padding:24px 0 60px; }
  h1 { margin:0 0 6px; color:var(--teal-dk); }
  .lead { color:var(--muted); margin:0 0 18px; line-height:1.6; }
  .steps { background:#fff; border:1px solid var(--line); border-radius:16px; padding:14px 18px; line-height:1.8; }
  .progress { margin:16px 0; font-weight:800; color:var(--teal-dk); }
  .bar { height:10px; background:#e9e3ff; border-radius:99px; overflow:hidden; }
  .bar i { display:block; height:100%; background:linear-gradient(90deg,#a78bfa,#2dd4bf); width:0; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:14px; margin-top:16px; }
  .sheet { background:#fff; border:1px solid var(--line); border-radius:16px; padding:14px; box-shadow:0 2px 8px rgba(15,23,42,.05); }
  .sheet.done { border-color:#86efac; background:#f0fdf4; }
  .sheet header { display:flex; justify-content:space-between; align-items:center; }
  .sheet h2 { margin:0; font-size:1.05rem; }
  .status { font-size:.85rem; font-weight:800; color:#16a34a; }
  .chips { display:flex; flex-wrap:wrap; gap:6px; margin:10px 0; }
  .chip { display:inline-flex; align-items:baseline; gap:4px; padding:4px 10px; border-radius:99px; background:var(--lav); border:1px solid #ddd6fe; }
  .chip b { font-size:1.25rem; } .chip small { color:var(--muted); }
  .chip.has { background:#dcfce7; border-color:#86efac; }
  .row { display:flex; gap:8px; flex-wrap:wrap; }
  button { font:inherit; border:0; cursor:pointer; border-radius:99px; padding:8px 14px; font-weight:800;
           background:var(--teal); color:#fff; }
  button:hover { background:var(--teal-dk); }
  button.ghost { background:#fff; color:var(--teal-dk); border:1px solid #99f6e4; }
  button.mini { padding:2px 10px; font-size:.8rem; }
  button.copied { background:#16a34a !important; color:#fff !important; }
  details { margin-top:8px; } summary { cursor:pointer; color:var(--muted); font-size:.85rem; }
  pre { white-space:pre-wrap; font-size:.78rem; background:#f8fafc; padding:10px; border-radius:10px; }
  .note { margin:8px 0 10px; color:var(--muted); font-size:.9rem; }
  .tag { font-size:.7rem; background:#fef3c7; color:#92400e; border-radius:99px; padding:2px 8px; vertical-align:middle; }
  .singles { columns:3 220px; padding-left:18px; }
  .singles li { break-inside:avoid; margin:4px 0; } .singles span { color:var(--muted); font-size:.85rem; }
'''

PAGE_JS = '''
  const have = window.CARD_IMAGES || {};
  let done = 0, total = 0;
  document.querySelectorAll('.sheet').forEach(card => {
    const panels = JSON.parse(card.dataset.chars);
    const got = panels.filter(p => have[p[0]]).length;
    if (card.classList.contains('batch')) {
      if (got === panels.length) { card.classList.add('done'); card.querySelector('.status').textContent = '✓ done'; }
      else if (got) card.querySelector('.status').textContent = got + ' / ' + panels.length + ' pictures';
      return;
    }
    card.querySelectorAll('.chip').forEach((chip, i) => chip.classList.toggle('has', !!have[panels[i][0]]));
    total += panels.length; done += got;
    if (got === panels.length) { card.classList.add('done'); card.querySelector('.status').textContent = '✓ done'; }
    else if (got) card.querySelector('.status').textContent = got + ' / ' + panels.length;
  });
  document.getElementById('progText').textContent = `Pictures in the app: ${done} / ${total}`;
  document.getElementById('progBar').style.width = (100 * done / total) + '%';

  async function copyText(t) {
    try { await navigator.clipboard.writeText(t); return true; } catch (e) { /* fall back below */ }
    const ta = document.createElement('textarea');
    ta.value = t; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  }
  // Optional: a saved Gemini custom style (e.g. @petcards) goes in front of every copied prompt.
  const tagBox = document.getElementById('styleTag');
  if (tagBox) {
    tagBox.value = localStorage.getItem('cardArtStyleTag') || '';
    tagBox.addEventListener('input', () => localStorage.setItem('cardArtStyleTag', tagBox.value.trim()));
  }
  const withTag = t => {
    let tag = tagBox ? tagBox.value.trim() : '';
    if (!tag || /\\.png$/.test(t)) return t;
    if (!tag.startsWith('@')) tag = '@' + tag;
    return `Use my ${tag} style.\\n\\n` + t;
  };
  document.addEventListener('click', async e => {
    const b = e.target.closest('button.copy'); if (!b) return;
    const ok = await copyText(withTag(b.dataset.text));
    const old = b.textContent;
    b.classList.toggle('copied', ok);
    b.textContent = ok ? '✓ Copied' : 'Copy blocked: open Show prompt';
    setTimeout(() => { b.classList.remove('copied'); b.textContent = old; }, 1600);
  });
'''


def page(title, intro, batch_intro, sheets, batches, singles, label_of, kid):
    def chips(panels):
        out = []
        for chars in panels:
            gloss = html.escape(kid[chars[0]]['en'])
            out.append(f'<span class="chip" title="{gloss}"><b>{html.escape(chars)}</b>'
                       f'<small>{html.escape(label_of[chars[0]])}</small></span>')
        return "".join(out)

    sheet_cards = []
    for s in sheets:
        n = s['sheet']
        sheet_cards.append(f'''
    <article class="sheet" data-chars="{html.escape(json.dumps(s['panels'], ensure_ascii=False))}">
      <header><h2>Sheet {n:02d}</h2><span class="status"></span></header>
      <div class="chips">{chips(s['panels'])}</div>
      <div class="row">
        <button class="copy" data-text="{html.escape(s['prompt'])}">📋 Copy prompt</button>
        <button class="copy ghost" data-text="sheet-{n:02d}.png">Save as sheet-{n:02d}.png</button>
      </div>
      <details><summary>Show prompt</summary><pre>{html.escape(s['prompt'])}</pre></details>
    </article>''')

    batch_cards = []
    for group, prompt in batches:
        a, b = group[0]['sheet'], group[-1]['sheet']
        panels = [p for s in group for p in s['panels']]
        batch_cards.append(f'''
    <article class="sheet batch" data-chars="{html.escape(json.dumps(panels, ensure_ascii=False))}">
      <header><h2>Sheets {a:02d}–{b:02d}</h2><span class="status"></span></header>
      <p class="note">{len(group)} images, {len(panels)} pictures</p>
      <div class="row">
        <button class="copy" data-text="{html.escape(prompt)}">📋 Copy prompt for {len(group)} sheets</button>
      </div>
      <details><summary>Show prompt</summary><pre>{html.escape(prompt)}</pre></details>
    </article>''')

    single_items = [f'<li><b>{html.escape(c)}</b> <span>{html.escape(kid[c[0]]["en"])}</span> '
                    f'<button class="copy mini" data-text="{html.escape(p)}">Copy</button></li>' for c, p in singles]

    return f'''<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{PAGE_CSS}</style>
<script src="../card-images.js"></script>
</head><body><div class="wrap">
{intro}
  <div class="progress"><span id="progText"></span><div class="bar"><i id="progBar"></i></div></div>
{batch_intro}
  <div class="grid">{"".join(batch_cards)}
  </div>
  <h2 style="margin-top:28px">One sheet at a time</h2>
  <div class="grid">{"".join(sheet_cards)}
  </div>
  <h2 style="margin-top:28px">Redo one picture</h2>
  <p class="lead">For a single panel that came out wrong: copy its prompt for one square image.</p>
  <ol class="singles">{"".join(single_items)}</ol>
</div>
<script>{PAGE_JS}</script>
</body></html>
'''


def main():
    kid = json.loads((REPO / 'kid-definitions.json').read_text(encoding='utf-8'))['cards']

    # ---- 五上 (ChatGPT) ----
    data = json.loads((HERE / 'scenes.json').read_text(encoding='utf-8'))['scenes']
    lessons = json.loads((REPO / 'curriculum-g5a.json').read_text(encoding='utf-8'))['lessons']
    flat = [c for i in range(1, 15) for c in lessons[f"L{i}"]]
    lesson_of = {c: i for i in range(1, 15) for c in lessons[f"L{i}"]}
    covered = [c for item in data for c in item['chars']]
    missing = [c for c in flat if c not in covered]
    extra = [c for c in covered if c not in flat]
    dup = sorted({c for c in covered if covered.count(c) > 1})
    assert not (missing or extra or dup), f"missing={missing} extra={extra} dup={dup}"
    assert covered == flat, "scenes are not in lesson order"
    print(f"五上: {len(data)} pictures covering all {len(flat)} characters")
    sheets = make_sheets(data, 1)
    for s in sheets:
        s['prompt'] = sheet_prompt(s['scenes'], s['cols'], s['rows'])
    print(f"  sheets 1-{len(sheets)} (last has {len(sheets[-1]['panels'])} panels)")

    # ---- earlier characters (Gemini) ----
    order = json.loads((HERE / 'earlier-order.json').read_text(encoding='utf-8'))['chars']
    pos = {x['c']: i for i, x in enumerate(order)}
    lesson_e = {x['c']: x['lesson'] for x in order}
    edata = json.loads((HERE / 'scenes-earlier.json').read_text(encoding='utf-8'))['scenes']
    # "redo": true = a new picture for a character that already has one, riding along on a new sheet
    # (its new picture replaces the old one when that sheet is sliced). It is not a new character.
    ecov = [c for item in edata if not item.get('redo') for c in item['chars']]
    bad = [c for c in ecov if c not in pos or c not in kid]
    edup = sorted({c for c in ecov if ecov.count(c) > 1})
    assert not (bad or edup), f"not earlier chars={bad} dup={edup}"
    seen, bad_redo = set(), []
    for item in edata:
        if item.get('redo') and item['chars'] not in seen:
            bad_redo.append(item['chars'])
        seen.add(item['chars'])
    assert not bad_redo, f"redo for a picture that has no earlier scene: {bad_redo}"
    nredo = sum(1 for item in edata if item.get('redo'))
    assert not set(ecov) & set(flat), "an earlier scene covers a 五上 character"
    assert ecov == [x['c'] for x in order][:len(ecov)], "earlier scenes must follow earlier-order.json, no gaps"
    complete = len(ecov) == len(order)
    esheets = make_sheets(edata, EARLIER_FIRST_SHEET, allow_tail=complete)
    for s in esheets:
        s['prompt'] = gemini_sheet_prompt(s['scenes'])
    in_sheets = sum(len(it['chars']) for it in edata[:sum(len(s['panels']) for s in esheets)]
                    if not it.get('redo'))
    print(f"earlier: {len(edata) - nredo} pictures (+{nredo} redo) for {len(ecov)} of {len(order)} characters; "
          f"sheets {EARLIER_FIRST_SHEET}-{EARLIER_FIRST_SHEET + len(esheets) - 1}"
          + ("" if complete else f" ({len(ecov) - in_sheets} characters wait for the next sheet)"))

    (HERE / 'sheets.json').write_text(json.dumps(
        [{k: s[k] for k in ('sheet', 'cols', 'rows', 'panels')} for s in sheets + esheets],
        ensure_ascii=False, indent=1), encoding='utf-8')

    # ---- prompts.html (五上, ChatGPT) ----
    intro = f'''  <h1>🎨 生字卡插圖 · Study-card pictures</h1>
  <p class="lead">{len(data)} pictures for the {len(flat)} characters of 康軒國語五上, made in ChatGPT six at a time ({len(sheets)} requests).
  Pairs that always go together (檳榔、珊瑚、琥珀、琉璃、鵪鶉、啁啾) share one picture.</p>
  <div class="steps">
    <b>How to use</b><br>
    1. Open <b>ChatGPT</b> (a new chat is fine for each sheet).<br>
    2. Click <b>📋 Copy prompt</b> on a sheet, paste it into ChatGPT, send.<br>
    3. Download the picture. Saving it as <code>sheet-NN.png</code> helps, but any name is OK — just tell Claude which sheets you made.<br>
    4. Do the sheets in order if you can. If one panel comes out wrong, use <b>Redo one picture</b> at the bottom.
  </div>'''
    batch_intro = '''  <h2 style="margin-top:22px">⚡ 10 sheets in one request <small class="tag">test</small></h2>
  <div class="steps">
    One prompt asks ChatGPT for up to 10 separate sheet images, in order. If it stops early, type <b>continue</b>.<br>
    Download every image <b>in the order ChatGPT shows them</b> and drop them all into <code>card-art/inbox</code>.
    No renaming needed: just tell Claude which sheets they are (e.g. "sheets 1–10"). Claude checks every panel
    before anything goes live, so if ChatGPT shuffled or skipped one, it gets caught.
  </div>'''
    batches = [(sheets[i:i + 10], batch_prompt(sheets[i:i + 10])) for i in range(0, len(sheets), 10)]
    singles = [(item['chars'], single_prompt(item['scene'])) for item in data]
    (HERE / 'prompts.html').write_text(page(
        "生字卡插圖 · ChatGPT prompts", intro, batch_intro, sheets, batches, singles,
        {c: f"L{i}" for c, i in lesson_of.items()}, kid), encoding='utf-8')
    print("wrote card-art/prompts.html")

    # ---- prompts-gemini.html (earlier characters, Gemini) ----
    sems = []
    for x in order[:len(ecov)]:
        sem = x['lesson'][:2]
        if not sems or sems[-1][0] != sem:
            sems.append([sem, 0])
        sems[-1][1] += 1
    sem_text = "、".join(f"{s} {n}" for s, n in sems)
    pairs = "、".join(item['chars'] for item in edata if len(item['chars']) > 1 and not item.get('redo')) or "none yet"
    refs = "".join(f'<a href="style-refs/style-{i}.jpg" download><img src="style-refs/style-{i}.jpg" alt="" '
                   f'style="width:72px;height:72px;border-radius:10px;margin:4px 4px 0 0;vertical-align:middle"></a>'
                   for i in range(1, 6))
    eintro = f'''  <h1>🍌 生字卡插圖 · earlier characters (Gemini)</h1>
  <p class="lead">Pictures for the characters she learned before 五上, going backwards: {sem_text} so far
  ({len(edata) - nredo} pictures for {len(ecov)} of the {len(order)} earlier characters{f", plus {nredo} redo" if nredo else ""}; more semesters get added here).
  Made in Gemini with Nano Banana 3, six per sheet. Pairs that only exist together share one picture ({pairs}).</p>
  <div class="steps">
    <b>One time: make a custom style</b> so every sheet matches the 五上 pictures.<br>
    Download these five card pictures {refs}<br>
    In Gemini, create a custom style from them (upload the five pictures) and name it, e.g. <code>petcards</code>.
    Type the name here and every copied prompt will start with it:
    <input id="styleTag" placeholder="@petcards" style="font:inherit;padding:4px 10px;border:1px solid #cbd5e1;border-radius:99px;width:150px"><br>
    If the pasted <code>@name</code> doesn't turn into your style, delete it and type <code>@</code> to pick the style from Gemini's list.
    (No style? Leave the box empty: the prompts describe the style in words too.)
  </div>
  <div class="steps" style="margin-top:12px">
    <b>Each sheet</b><br>
    1. Open <b>gemini.google.com/images</b>. If it asks how many images to make, choose <b>1</b> (more just gives other versions of the same sheet; 2 is fine if you like to pick the best).<br>
    2. Click <b>📋 Copy prompt</b> on a sheet, paste it into Gemini, send.<br>
    3. Download the picture at full size into <code>card-art/inbox</code>. Naming it <code>sheet-NNN.png</code> helps, but Gemini's own names are fine: just tell Claude which sheets you made.<br>
    4. Claude cuts the six panels, checks every picture against its character, and puts them in the app.
  </div>'''
    ebatch_intro = '''  <h2 style="margin-top:22px">⚡ 10 sheets in one request <small class="tag">test once first</small></h2>
  <div class="steps">
    Gemini can make up to 10 images per request on Google AI Pro, but Google doesn't say whether they can be
    10 <i>different</i> pictures. Try the first one below with the image count set to 10: if you get sheets
    101–110 (in any order), great, keep using these. If you get 10 versions of the same sheet, use
    <b>One sheet at a time</b> instead. Either way drop the downloads into <code>card-art/inbox</code> and tell
    Claude which sheets they are; Claude checks every panel before anything goes live.
  </div>'''
    ebatches = [(esheets[i:i + 10], gemini_batch_prompt(esheets[i:i + 10])) for i in range(0, len(esheets), 10)]
    esingles = [(item['chars'], gemini_single_prompt(item['scene'])) for item in edata if not item.get('redo')]
    (HERE / 'prompts-gemini.html').write_text(page(
        "生字卡插圖 · Gemini prompts (earlier characters)", eintro, ebatch_intro, esheets, ebatches, esingles,
        lesson_e, kid), encoding='utf-8')
    print("wrote card-art/prompts-gemini.html")


if __name__ == '__main__':
    main()

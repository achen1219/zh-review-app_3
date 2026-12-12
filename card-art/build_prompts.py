"""Build the ChatGPT prompt sheets for the study-card pictures.

Reads  card-art/scenes.json (one scene per character or character pair)
Writes card-art/sheets.json  (sheet -> grid layout + which characters, in panel order)
       card-art/prompts.html (copy-paste page, one ChatGPT request per sheet)

Run:  py card-art/build_prompts.py
"""
import json, sys, html
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
REPO = HERE.parent

STYLE = ("soft pastel storybook illustration like a cozy children's picture book — gentle watercolor "
         "and colored-pencil texture; lavender, mint, peach and sky-blue palette; a few tiny sparkles; "
         "rounded, friendly shapes; cute chibi characters with big eyes. One simple, clear scene on a soft "
         "light background, so a 10-year-old understands it at a glance.")
NO_TEXT = ("VERY IMPORTANT: no text anywhere — no letters, words, numbers, Chinese characters, labels, "
           "captions, signs with writing, or speech bubbles.")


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


def main():
    data = json.loads((HERE / 'scenes.json').read_text(encoding='utf-8'))['scenes']
    lessons = json.loads((REPO / 'curriculum-g5a.json').read_text(encoding='utf-8'))['lessons']
    kid = json.loads((REPO / 'kid-definitions.json').read_text(encoding='utf-8'))['cards']
    flat = [c for i in range(1, 15) for c in lessons[f"L{i}"]]
    lesson_of = {c: i for i in range(1, 15) for c in lessons[f"L{i}"]}

    covered = [c for item in data for c in item['chars']]
    missing = [c for c in flat if c not in covered]
    extra = [c for c in covered if c not in flat]
    dup = sorted({c for c in covered if covered.count(c) > 1})
    assert not (missing or extra or dup), f"missing={missing} extra={extra} dup={dup}"
    assert covered == flat, "scenes are not in lesson order"
    print(f"scenes: {len(data)} pictures covering all {len(flat)} characters")

    # 6 per sheet; a short tail becomes one single-row sheet
    sheets = []
    for i in range(0, len(data), 6):
        chunk = data[i:i + 6]
        cols, rows = (3, 2) if len(chunk) == 6 else (len(chunk), 1)
        sheets.append({"sheet": len(sheets) + 1, "cols": cols, "rows": rows,
                       "panels": [item['chars'] for item in chunk],
                       "scenes": [item['scene'] for item in chunk],
                       "prompt": sheet_prompt([item['scene'] for item in chunk], cols, rows)})
    (HERE / 'sheets.json').write_text(json.dumps(
        [{k: s[k] for k in ('sheet', 'cols', 'rows', 'panels')} for s in sheets],
        ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"sheets: {len(sheets)} (last has {len(sheets[-1]['panels'])} panels)")

    # ---- prompts.html ----
    def chips(panels):
        out = []
        for chars in panels:
            gloss = html.escape(kid[chars[0]]['en'])
            out.append(f'<span class="chip" title="{gloss}"><b>{html.escape(chars)}</b>'
                       f'<small>L{lesson_of[chars[0]]}</small></span>')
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

    BATCH = 10
    batch_cards = []
    for i in range(0, len(sheets), BATCH):
        group = sheets[i:i + BATCH]
        a, b = group[0]['sheet'], group[-1]['sheet']
        panels = [p for s in group for p in s['panels']]
        batch_cards.append(f'''
    <article class="sheet batch" data-chars="{html.escape(json.dumps(panels, ensure_ascii=False))}">
      <header><h2>Sheets {a:02d}–{b:02d}</h2><span class="status"></span></header>
      <p class="note">{len(group)} images, {len(panels)} pictures</p>
      <div class="row">
        <button class="copy" data-text="{html.escape(batch_prompt(group))}">📋 Copy prompt for {len(group)} sheets</button>
      </div>
      <details><summary>Show prompt</summary><pre>{html.escape(batch_prompt(group))}</pre></details>
    </article>''')

    singles = []
    for item in data:
        c = item['chars']
        singles.append(f'<li><b>{html.escape(c)}</b> <span>{html.escape(kid[c[0]]["en"])}</span> '
                       f'<button class="copy mini" data-text="{html.escape(single_prompt(item["scene"]))}">Copy</button></li>')

    page = f'''<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生字卡插圖 · ChatGPT prompts</title>
<style>
  :root {{ --ink:#1e293b; --muted:#64748b; --line:#e2e8f0; --teal:#0d9488; --teal-dk:#0f766e; --lav:#f5f3ff; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:"Noto Sans TC","Microsoft JhengHei",system-ui,sans-serif; color:var(--ink);
         background:linear-gradient(160deg,#faf5ff,#f0fdfa); }}
  .wrap {{ width:min(1000px,calc(100% - 28px)); margin:0 auto; padding:24px 0 60px; }}
  h1 {{ margin:0 0 6px; color:var(--teal-dk); }}
  .lead {{ color:var(--muted); margin:0 0 18px; line-height:1.6; }}
  .steps {{ background:#fff; border:1px solid var(--line); border-radius:16px; padding:14px 18px; line-height:1.8; }}
  .progress {{ margin:16px 0; font-weight:800; color:var(--teal-dk); }}
  .bar {{ height:10px; background:#e9e3ff; border-radius:99px; overflow:hidden; }}
  .bar i {{ display:block; height:100%; background:linear-gradient(90deg,#a78bfa,#2dd4bf); width:0; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:14px; margin-top:16px; }}
  .sheet {{ background:#fff; border:1px solid var(--line); border-radius:16px; padding:14px; box-shadow:0 2px 8px rgba(15,23,42,.05); }}
  .sheet.done {{ border-color:#86efac; background:#f0fdf4; }}
  .sheet header {{ display:flex; justify-content:space-between; align-items:center; }}
  .sheet h2 {{ margin:0; font-size:1.05rem; }}
  .status {{ font-size:.85rem; font-weight:800; color:#16a34a; }}
  .chips {{ display:flex; flex-wrap:wrap; gap:6px; margin:10px 0; }}
  .chip {{ display:inline-flex; align-items:baseline; gap:4px; padding:4px 10px; border-radius:99px; background:var(--lav); border:1px solid #ddd6fe; }}
  .chip b {{ font-size:1.25rem; }} .chip small {{ color:var(--muted); }}
  .chip.has {{ background:#dcfce7; border-color:#86efac; }}
  .row {{ display:flex; gap:8px; flex-wrap:wrap; }}
  button {{ font:inherit; border:0; cursor:pointer; border-radius:99px; padding:8px 14px; font-weight:800;
           background:var(--teal); color:#fff; }}
  button:hover {{ background:var(--teal-dk); }}
  button.ghost {{ background:#fff; color:var(--teal-dk); border:1px solid #99f6e4; }}
  button.mini {{ padding:2px 10px; font-size:.8rem; }}
  button.copied {{ background:#16a34a !important; color:#fff !important; }}
  details {{ margin-top:8px; }} summary {{ cursor:pointer; color:var(--muted); font-size:.85rem; }}
  pre {{ white-space:pre-wrap; font-size:.78rem; background:#f8fafc; padding:10px; border-radius:10px; }}
  .note {{ margin:8px 0 10px; color:var(--muted); font-size:.9rem; }}
  .tag {{ font-size:.7rem; background:#fef3c7; color:#92400e; border-radius:99px; padding:2px 8px; vertical-align:middle; }}
  .singles {{ columns:3 220px; padding-left:18px; }}
  .singles li {{ break-inside:avoid; margin:4px 0; }} .singles span {{ color:var(--muted); font-size:.85rem; }}
</style>
<script src="../card-images.js"></script>
</head><body><div class="wrap">
  <h1>🎨 生字卡插圖 · Study-card pictures</h1>
  <p class="lead">{len(data)} pictures for the {len(flat)} characters of 康軒國語五上, made in ChatGPT six at a time ({len(sheets)} requests).
  Pairs that always go together (檳榔、珊瑚、琥珀、琉璃、鵪鶉、啁啾) share one picture.</p>
  <div class="steps">
    <b>How to use</b><br>
    1. Open <b>ChatGPT</b> (a new chat is fine for each sheet).<br>
    2. Click <b>📋 Copy prompt</b> on a sheet, paste it into ChatGPT, send.<br>
    3. Download the picture. Saving it as <code>sheet-NN.png</code> helps, but any name is OK — just tell Claude which sheets you made.<br>
    4. Do the sheets in order if you can. If one panel comes out wrong, use <b>Redo one picture</b> at the bottom.
  </div>
  <div class="progress"><span id="progText"></span><div class="bar"><i id="progBar"></i></div></div>
  <h2 style="margin-top:22px">⚡ 10 sheets in one request <small class="tag">test</small></h2>
  <div class="steps">
    One prompt asks ChatGPT for up to 10 separate sheet images, in order. If it stops early, type <b>continue</b>.<br>
    Download every image <b>in the order ChatGPT shows them</b> and drop them all into <code>card-art/inbox</code>.
    No renaming needed: just tell Claude which sheets they are (e.g. "sheets 1–10"). Claude checks every panel
    before anything goes live, so if ChatGPT shuffled or skipped one, it gets caught.
  </div>
  <div class="grid">{"".join(batch_cards)}
  </div>
  <h2 style="margin-top:28px">One sheet at a time</h2>
  <div class="grid">{"".join(sheet_cards)}
  </div>
  <h2 style="margin-top:28px">Redo one picture</h2>
  <p class="lead">For a single panel that came out wrong: copy its prompt for one square image.</p>
  <ol class="singles">{"".join(singles)}</ol>
</div>
<script>
  const have = window.CARD_IMAGES || {{}};
  let done = 0, total = 0;
  document.querySelectorAll('.sheet').forEach(card => {{
    const panels = JSON.parse(card.dataset.chars);
    const got = panels.filter(p => have[p[0]]).length;
    if (card.classList.contains('batch')) {{
      if (got === panels.length) {{ card.classList.add('done'); card.querySelector('.status').textContent = '✓ done'; }}
      else if (got) card.querySelector('.status').textContent = got + ' / ' + panels.length + ' pictures';
      return;
    }}
    card.querySelectorAll('.chip').forEach((chip, i) => chip.classList.toggle('has', !!have[panels[i][0]]));
    total += panels.length; done += got;
    if (got === panels.length) {{ card.classList.add('done'); card.querySelector('.status').textContent = '✓ done'; }}
    else if (got) card.querySelector('.status').textContent = got + ' / ' + panels.length;
  }});
  document.getElementById('progText').textContent = `Pictures in the app: ${{done}} / ${{total}}`;
  document.getElementById('progBar').style.width = (100 * done / total) + '%';

  async function copyText(t) {{
    try {{ await navigator.clipboard.writeText(t); return true; }} catch (e) {{ /* fall back below */ }}
    const ta = document.createElement('textarea');
    ta.value = t; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    let ok = false;
    try {{ ok = document.execCommand('copy'); }} catch (e) {{ ok = false; }}
    ta.remove();
    return ok;
  }}
  document.addEventListener('click', async e => {{
    const b = e.target.closest('button.copy'); if (!b) return;
    const ok = await copyText(b.dataset.text);
    const old = b.textContent;
    b.classList.toggle('copied', ok);
    b.textContent = ok ? '✓ Copied' : 'Copy blocked: open Show prompt';
    setTimeout(() => {{ b.classList.remove('copied'); b.textContent = old; }}, 1600);
  }});
</script>
</body></html>
'''
    (HERE / 'prompts.html').write_text(page, encoding='utf-8')
    print("wrote card-art/prompts.html")


if __name__ == '__main__':
    main()

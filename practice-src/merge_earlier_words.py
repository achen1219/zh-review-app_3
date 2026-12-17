"""Merge a hand-written batch of earlier-character words into practice-src/earlier-words.json.

Batch format, one character per line:
  字|語詞=kid-friendly Chinese meaning。=English|...|S=example sentence|R=ㄅㄚˊ:詞、詞|R=…
Words: up to two 2-character, one 3-character and one 4-character word (only real, common words;
none is fine; two 4-character words only when there is no 2-character one), all in the card's reading.
Keep the character out of the meaning where you can (the app hides it as ○ in word fill-ins anyway).
成語 from her 成語 file (chengyu-data.js) that contain the character and belong to its lesson must be
listed too (if the lesson has none, ones from other lessons): write them as 成語==English and the
meaning is filled in from the file (tagged "cy": lesson). They don't count toward the 4-character word.
R= lines (多音字 only): every reading the MOE 國語小字典 gives, the card's reading first, each with
its common words (scratchpad pedia_readings.py lists them). The card shows them all.

Run:  py practice-src/merge_earlier_words.py <batch.txt> [--check]   |   --review (list page only)
      (also rewrites earlier-words.html, a one-page review list: /practice-src/earlier-words.html)
"""
import html, json, sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
OUT = HERE / 'earlier-words.json'
REPO = HERE.parent
_cy = (REPO / 'chengyu-data.js').read_text(encoding='utf-8')
CY = {i['w']: i for i in json.loads(_cy[_cy.index('{'):_cy.rindex('}') + 1])['items']}
_g = (REPO / 'game-data.js').read_text(encoding='utf-8')
CARD = {c: e.get('bopomofo', '') for c, e in json.loads(_g[_g.index('{'):_g.rindex('}') + 1])['entries'].items()}
_eo = json.loads((REPO / 'card-art' / 'earlier-order.json').read_text(encoding='utf-8'))['chars']
CN = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
      '十一': 11, '十二': 12, '十三': 13, '十四': 14}
LESSON = {x['c']: f"{x['lesson'][:2]}{CN[x['lesson'][2:]]:02d}" for x in _eo if x['lesson'][2:] in CN}


def lesson_chengyu(c):
    """成語 in her file that contain c: its own lesson's, else (二上/二下 or none there) other lessons' before 五上."""
    hits = [i for i in CY.values() if c in i['w']]
    own = [i for i in hits if LESSON.get(c) in i['L']]
    return own or [i for i in hits if not i['L'][0].startswith('五上')]


def parse(path):
    chars = {}
    for n, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        c, *parts = line.split('|')
        d = {'words': [], 'sentence': ''}
        for p in parts:
            if p.startswith('S='):
                d['sentence'] = p[2:]
            elif p.startswith('R='):
                z, ws = p[2:].split(':')
                d.setdefault('readings', []).append({'zhuyin': z, 'words': ws.split('、') if ws else []})
            else:
                w, zh, en = p.split('=')
                if w in CY:                                   # a 成語 from her file: its own meaning
                    zh = zh or CY[w]['m'].rstrip('。') + '。'
                    d['words'].append({'w': w, 'zh': zh, 'en': en, 'cy': CY[w]['L'][0]})
                else:
                    d['words'].append({'w': w, 'zh': zh, 'en': en})
        assert c not in chars, f'line {n}: {c} twice'
        chars[c] = d
    return chars


LESSON_OF_G5 = {ch for v in json.loads((REPO / 'curriculum-g5a.json').read_text(encoding='utf-8'))['lessons'].values() for ch in v}


def problems(c, d):
    out = []
    lens = Counter(len(w['w']) for w in d['words'] if 'cy' not in w)
    if lens[2] > 2 or lens[3] > 1 or lens[4] > (1 if lens[2] else 2) or any(l < 2 or l > 4 for l in lens):
        out.append(f'word lengths {dict(lens)}')
    for w in d['words']:
        if c not in w['w']:
            out.append(f"{w['w']} lacks {c}")
        if 'cy' in w:
            continue
        if c in w['zh']:
            out.append(f"{w['w']} meaning contains {c}")
        if not w['zh'].endswith('。') or len(w['zh']) > 24:
            out.append(f"{w['w']} meaning length/end: {w['zh']}")
    for w in d['words']:
        if not w['en']:
            out.append(f"{w['w']} no English")
    listed = {w['w'] for w in d['words']}
    miss = [i['w'] for i in lesson_chengyu(c) if i['w'] not in listed]
    if miss and c not in LESSON_OF_G5:
        out.append('成語 not listed: ' + '、'.join(miss))
    rs = d.get('readings')
    if rs:
        if rs[0]['zhuyin'] != CARD.get(c):
            out.append(f"first reading {rs[0]['zhuyin']} is not the card's {CARD.get(c)}")
        for r in rs:
            for w in r['words']:
                if c not in w:
                    out.append(f"reading word {w} lacks {c}")
    s = d['sentence']
    if c not in s:                      # repeats are fine: the quiz blanks every copy
        out.append(f'sentence lacks {c}')
    if not s.endswith(('。', '！', '？')):
        out.append('sentence end')
    return out


def main():
    if '--review' in sys.argv:
        write_review(json.loads(OUT.read_text(encoding='utf-8'))['chars'])
        return
    batch = parse(sys.argv[1])
    bad = {c: p for c, d in batch.items() if (p := problems(c, d))}
    for c, p in bad.items():
        print(c, '；'.join(p))
    if '--check' in sys.argv or bad:
        print(len(batch), 'characters,', sum(len(d['words']) for d in batch.values()), 'words,', len(bad), 'with problems')
        return
    data = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {
        '_about': 'Kid-friendly words (2+2+3+4 characters when real ones exist), English and an everyday '
                  'sentence for the earlier characters (二上–四下), written a batch at a time going back from '
                  '2026-08-15. merge_earlier_words.py adds batches; build_practice.py puts them in practice-data.js.',
        'chars': {}}
    data['chars'].update(batch)
    body = ',\n'.join(f'    {json.dumps(c, ensure_ascii=False)}: {json.dumps(d, ensure_ascii=False)}' for c, d in data['chars'].items())
    OUT.write_text('{\n  "_about": ' + json.dumps(data['_about'], ensure_ascii=False) + ',\n  "chars": {\n' + body + '\n  }\n}\n', encoding='utf-8')
    print('earlier-words.json:', len(data['chars']), 'characters')
    write_review(data['chars'])


def write_review(chars):
    esc = html.escape
    rows = []
    for i, (c, d) in enumerate(chars.items(), 1):
        if i % 100 == 1:
            rows.append(f'<h2>第 {(i - 1) // 100 + 1} 批（{i}–{min(i + 99, len(chars))}）</h2>')
        words = ''.join(f'<li><b>{esc(w["w"])}</b>{"<span class=cy>成語</span>" if "cy" in w else ""}：{esc(w["zh"])} <i>{esc(w["en"])}</i></li>' for w in d['words'])
        reads = '　'.join(f'<b>{esc(r["zhuyin"])}</b> {esc("、".join(r["words"]))}' for r in d.get('readings', []))
        rows.append(f'<section><div class="c">{esc(c)}<small>{i}</small></div><div><ul>{words or "<li class=none>（沒有常用語詞）</li>"}</ul>'
                    f'<p>{esc(d["sentence"])}</p>' + (f'<div class=rd>多音字：{reads}</div>' if reads else '') + '</div></section>')
    (HERE / 'earlier-words.html').write_text(
        '<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>早期生字：語詞與例句</title><style>body{font:17px/1.6 system-ui,"Noto Sans TC",sans-serif;max-width:900px;margin:auto;padding:16px;color:#1f2937}'
        'h1{font-size:22px}h2{margin-top:28px;color:#0d9488}section{display:flex;gap:14px;border-top:1px solid #e5e7eb;padding:10px 0}'
        '.c{font-size:40px;min-width:64px;text-align:center;color:#0f766e}.c small{display:block;font-size:12px;color:#9ca3af}'
        'ul{margin:0;padding-left:18px}i{color:#2563eb}p{margin:6px 0 0;padding:6px 10px;background:#f0fdfa;border-left:3px solid #0d9488}.none{color:#9ca3af}.cy{font-size:12px;background:#fef3c7;color:#b45309;border-radius:4px;padding:0 4px;margin-left:4px}.rd{margin-top:6px;font-size:15px;color:#be123c}.rd b{margin-right:2px}</style></head>'
        f'<body><h1>早期生字：語詞與例句（{len(chars)} 字）</h1><p>從 8/15 往回排。語詞以兩個二字詞、一個三字詞、一個四字詞為原則，沒有常用的就不湊。</p>'
        + ''.join(rows) + '</body></html>\n', encoding='utf-8')


if __name__ == '__main__':
    main()

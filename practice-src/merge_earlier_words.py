"""Merge a hand-written batch of earlier-character words into practice-src/earlier-words.json.

Batch format, one character per line:
  字|語詞=kid-friendly Chinese meaning。=English|...|S=example sentence
Words: up to two 2-character, one 3-character and one 4-character word (only real, common words;
none is fine; two 4-character words only when there is no 2-character one). Keep the character out of the
meaning where you can (the app hides it as ○ in word fill-ins anyway).

Run:  py practice-src/merge_earlier_words.py <batch.txt> [--check]   |   --review (list page only)
      (also rewrites earlier-words.html, a one-page review list: /practice-src/earlier-words.html)
"""
import html, json, sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
OUT = HERE / 'earlier-words.json'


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
            else:
                w, zh, en = p.split('=')
                d['words'].append({'w': w, 'zh': zh, 'en': en})
        assert c not in chars, f'line {n}: {c} twice'
        chars[c] = d
    return chars


def problems(c, d):
    out = []
    lens = Counter(len(w['w']) for w in d['words'])
    if lens[2] > 2 or lens[3] > 1 or lens[4] > (1 if lens[2] else 2) or any(l < 2 or l > 4 for l in lens):
        out.append(f'word lengths {dict(lens)}')
    for w in d['words']:
        if c not in w['w']:
            out.append(f"{w['w']} lacks {c}")
        if c in w['zh']:
            out.append(f"{w['w']} meaning contains {c}")
        if not w['zh'].endswith('。') or len(w['zh']) > 24:
            out.append(f"{w['w']} meaning length/end: {w['zh']}")
        if not w['en']:
            out.append(f"{w['w']} no English")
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
        words = ''.join(f'<li><b>{esc(w["w"])}</b>：{esc(w["zh"])} <i>{esc(w["en"])}</i></li>' for w in d['words'])
        rows.append(f'<section><div class="c">{esc(c)}<small>{i}</small></div><div><ul>{words or "<li class=none>（沒有常用語詞）</li>"}</ul>'
                    f'<p>{esc(d["sentence"])}</p></div></section>')
    (HERE / 'earlier-words.html').write_text(
        '<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>早期生字：語詞與例句</title><style>body{font:17px/1.6 system-ui,"Noto Sans TC",sans-serif;max-width:900px;margin:auto;padding:16px;color:#1f2937}'
        'h1{font-size:22px}h2{margin-top:28px;color:#0d9488}section{display:flex;gap:14px;border-top:1px solid #e5e7eb;padding:10px 0}'
        '.c{font-size:40px;min-width:64px;text-align:center;color:#0f766e}.c small{display:block;font-size:12px;color:#9ca3af}'
        'ul{margin:0;padding-left:18px}i{color:#2563eb}p{margin:6px 0 0;padding:6px 10px;background:#f0fdfa;border-left:3px solid #0d9488}.none{color:#9ca3af}</style></head>'
        f'<body><h1>早期生字：語詞與例句（{len(chars)} 字）</h1><p>從 8/15 往回排。語詞以兩個二字詞、一個三字詞、一個四字詞為原則，沒有常用的就不湊。</p>'
        + ''.join(rows) + '</body></html>\n', encoding='utf-8')


if __name__ == '__main__':
    main()

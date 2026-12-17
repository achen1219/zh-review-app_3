"""Merge a hand-written batch of earlier-character words into practice-src/earlier-words.json.

Batch format, one character per line:
  字|語詞=kid-friendly Chinese meaning。=English|...|S=example sentence
Words: up to two 2-character, one 3-character and one 4-character word (only real, common words;
none is fine; two 4-character words only when there is no 2-character one). Keep the character out of the
meaning where you can (the app hides it as ○ in word fill-ins anyway).

Run:  py practice-src/merge_earlier_words.py <batch.txt> [--check]
"""
import json, sys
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


if __name__ == '__main__':
    main()

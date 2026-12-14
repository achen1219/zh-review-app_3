"""Fetch the 注音 of every 成語 in chengyu-data.js that practice-src/chengyu-zhuyin.json doesn't
have yet, from 教育百科 (pedia.cloud.edu.tw/Entry/Detail?title=…: the first dictionary block,
國語辭典簡編本 or 成語典). When the site has no entry (四字詞語 like 溫馨動人, 塞翁失馬，焉知非福),
the parts are looked up instead: each half of a comma, then two-character words (also in the
dictionary's own spelling: 慾 for 欲, 游 for 遊), then single characters.
Uses curl: Python 3.14's strict certificate check rejects the site's certificate.

Run:  py practice-src/fetch_chengyu_zhuyin.py     (then py practice-src/build_chengyu.py)
"""
import json, re, subprocess, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
REPO = Path(__file__).resolve().parent.parent
OUT = REPO / 'practice-src' / 'chengyu-zhuyin.json'
TONE = {'1': '', '2': 'ˊ', '3': 'ˇ', '4': 'ˋ'}


def parse(page):
    i = page.find('<b>注音：</b>')
    if i < 0: return None
    block = page[i:page.find('</label>', i)]
    syl = []
    for tone, top, bottom in re.findall(r'zhuyin-h-item tone-(\d)-\d">\s*<span class="top">([^<]*)</span>\s*'
                                        r'<span class="bottom">([^<]*)</span>', block):
        top, bottom = top.strip(), bottom.strip()
        syl.append(('˙' + bottom) if (top == '˙' or tone in '05') else bottom + TONE.get(tone, ''))
    return syl or None


def lookup(w):
    url = 'https://pedia.cloud.edu.tw/Entry/Detail?title=' + urllib.parse.quote(w)
    for _ in range(3):
        r = subprocess.run(['curl', '-s', '-m', '30', url], capture_output=True)
        if not r.returncode and len(r.stdout) > 1000:
            z = parse(r.stdout.decode('utf-8'))
            return z if z and len(z) == len(w) else None
        time.sleep(3)
    return 'ERR'


SPELLING = str.maketrans({'欲': '慾', '遊': '游'})


def by_parts(p):
    for q in dict.fromkeys([p, p.translate(SPELLING)]):
        z = lookup(q)
        if isinstance(z, list): return z
    if len(p) == 1: return None
    halves = [p[i:i + 2] for i in range(0, len(p), 2)] if len(p) > 2 else list(p)
    zs = [by_parts(h) for h in halves]
    return [s for x in zs for s in x] if all(isinstance(x, list) for x in zs) else None


def fetch(w):
    z = lookup(w.replace('，', ''))
    if isinstance(z, list): return w, z
    zs = [by_parts(p) for p in w.split('，')]
    return w, ([s for x in zs for s in x] if all(isinstance(x, list) for x in zs) else z)


def save(have):
    """One 成語 per line."""
    rows = [json.dumps(w, ensure_ascii=False) + ': ' + json.dumps(z, ensure_ascii=False, separators=(',', ':'))
            for w, z in sorted(have.items())]
    OUT.write_text('{\n' + ',\n'.join(rows) + '\n}\n', encoding='utf-8')


def main():
    t = (REPO / 'chengyu-data.js').read_text(encoding='utf-8')
    words = [it['w'] for it in json.loads(t[t.index('{'):t.rindex('}') + 1])['items']]
    have = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    todo = [w for w in words if not isinstance(have.get(w), list)]
    print('to fetch:', len(todo), flush=True)
    with ThreadPoolExecutor(4) as ex:
        for w, z in ex.map(fetch, todo):
            have[w] = z
            print(w, z, flush=True)
    save(have)
    print('saved', len(have), '| not found:', [w for w, z in have.items() if not z or z == 'ERR'])


if __name__ == '__main__':
    main()

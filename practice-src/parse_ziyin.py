"""Parse 康軒《國語5上字音字形》(publisher PDF) into look-alike groups and multi-reading characters.

Each line of the PDF's 「字音字形辨析」 is one of
    ⒈拔拔：拔河、提拔        new group; character 拔, reading-hint 拔, example words
     跋跋：跋涉、跋扈         next member of the same group
      秤：稱職、稱心          one character only = another reading of the previous member,
                              read like the hint character 秤
The hint character stands in for the zhuyin (the PDF draws zhuyin as graphics), so a
reading is the hint character's dictionary reading. Hints that equal the character itself
use the character's own reading from game-data.js (with this app's corrections).

Writes practice-src/ziyin.json:
  {"L1": [ {"members": [ {"char": "拔", "readings": [ {"hint": "拔", "zhuyin": "ㄅㄚˊ", "words": [...]}, ...]}, ...]}, ...], ...}
"""
import json, re, sys
from pathlib import Path
import pymupdf

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PDF = r'C:\Users\herrs\OneDrive\Documents\中文課\康軒\康軒國語五上\大補帖\1.基本備課\06.國語5上字音字形\國語5上字音字形.pdf'
CN_NUM = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
          '十一': 11, '十二': 12, '十三': 13, '十四': 14}

raw = (REPO / 'game-data.js').read_text(encoding='utf-8')
ENTRIES = json.loads(raw[raw.index('{'):raw.rindex('}') + 1])['entries']
TZ = json.loads((REPO / 'tzdict.json').read_text(encoding='utf-8'))


# Readings checked one by one against the zhuyin printed in the PDF (practice-src/proof/,
# 2026-12-12): 356 of 368 matched the hint-character lookup; these 12 did not, because the
# dictionary lists a rarer reading first. Key: (character, first example word).
PRINTED = {
    ('衰', '衰老'): 'ㄕㄨㄞ',  ('喝', '喝水'): 'ㄏㄜ',   ('渴', '口渴'): 'ㄎㄜˇ',
    ('仔', '仔細'): 'ㄗˇ',     ('陸', '陸仟元'): 'ㄌㄧㄡˋ', ('說', '說明'): 'ㄕㄨㄛ',
    ('坊', '街坊'): 'ㄈㄤ',    ('棲', '棲身'): 'ㄑㄧ',   ('繳', '繳交'): 'ㄐㄧㄠˇ',
    ('寞', '寂寞'): 'ㄇㄛˋ',   ('漠', '沙漠'): 'ㄇㄛˋ',  ('莫', '莫非'): 'ㄇㄛˋ',
}


def reading_of(ch):
    if ch in ENTRIES:
        return ENTRIES[ch]['bopomofo']
    if ch in TZ:
        return TZ[ch]['bopomofo']
    return None


def is_han(c):
    return 0x4E00 <= ord(c) <= 0x9FFF or 0x3400 <= ord(c) <= 0x4DBF


GROUP_START = re.compile(r'^[\u2488-\u249B]')          # ⒈ … ⒛
LINE = re.compile(r'^\s*[\u2488-\u249B]?\s*([^\s：]{1,2})\s*：\s*(.+?)\s*$')


def parse():
    doc = pymupdf.open(PDF)
    out = {}
    for page in doc:
        text = page.get_text()
        m = re.search(r'第([一二三四五六七八九十]+)課', text)
        if not m:
            continue
        L = f"L{CN_NUM[m.group(1)]}"
        groups, cur_group, cur_member = [], None, None
        body = text.split('◎字音字形辨析', 1)[1] if '◎字音字形辨析' in text else text
        for line in body.split('\n'):
            if not line.strip():
                continue
            lm = LINE.match(line)
            if not lm:
                # wrapped continuation of the previous word list
                if cur_member and all(is_han(c) or c in '、，' for c in line.strip()):
                    cur_member['readings'][-1]['words'] += [w for w in re.split('[、，]', line.strip()) if w]
                continue
            head, words = lm.group(1), [w.strip() for w in re.split('[、，]', lm.group(2)) if w.strip()]
            if GROUP_START.match(line.strip()):
                cur_group = {"members": []}
                groups.append(cur_group)
            if cur_group is None:
                continue
            if len(head) == 2:                                    # char + hint
                ch, hint = head[0], head[1]
                cur_member = {"char": ch, "readings": [{"hint": hint, "words": words}]}
                cur_group['members'].append(cur_member)
            elif len(head) == 1 and cur_member:                   # extra reading of previous member
                cur_member['readings'].append({"hint": head, "words": words})
        out[L] = groups
    return out


def main():
    data = parse()
    problems = []
    for L, groups in data.items():
        for g in groups:
            for mem in g['members']:
                for r in mem['readings']:
                    z = PRINTED.get((mem['char'], r['words'][0])) or reading_of(r['hint'])
                    r['zhuyin'] = z
                    if z is None:
                        problems.append(f"{L} {mem['char']}: no reading for hint {r['hint']}")
                    bad = [w for w in r['words'] if mem['char'] not in w]
                    if bad:
                        problems.append(f"{L} {mem['char']}: words without the character: {bad}")
                zs = [r['zhuyin'] for r in mem['readings']]
                if len(zs) != len(set(zs)):
                    problems.append(f"{L} {mem['char']}: two readings resolve to the same zhuyin {zs}")
    (HERE / 'ziyin.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    n_groups = sum(len(g) for g in data.values())
    n_members = sum(len(g['members']) for gs in data.values() for g in gs)
    multi = [(L, m['char'], [(r['zhuyin'], '、'.join(r['words'])) for r in m['readings']])
             for L, gs in data.items() for g in gs for m in g['members'] if len(m['readings']) > 1]
    print(f"lessons: {len(data)} | groups: {n_groups} | members: {n_members} | multi-reading: {len(multi)}")
    print("\n多音字 found:")
    for L, ch, rs in multi:
        print(f"  {L:>3} {ch}: " + "  /  ".join(f"{z} {w}" for z, w in rs))
    print("\nproblems:", len(problems))
    for p in problems:
        print("  ", p)


if __name__ == '__main__':
    main()

"""Build chengyu-data.js: every 成語 she has studied, by grade and lesson, for the
🏮 成語挑戰 game and the 📖 成語庫 library.

Sources (her own lesson materials, all 康軒):
  三上 / 三下  康軒/成語/PDF/國語3上|3下成語加油站第NN課(學).pdf   (file names are Big5 read as CP437)
  四上 / 四下  四年級/暑假複習/G1..G6/成語總複習表.docx            (課別 | 成語 | 白話解釋 | 例句)
  五上 L1-L9  康軒國語五上/上課教材/第NN課/來源/成語清單_第NN課.docx (解釋, 例句, English, 對應生字)
  五上 L10-14 大補帖/3.學習單/04.國語5上成語加油站(課外補充)/PDF/學用/NN.國語5上成語加油站第NN課(學).pdf
Lesson titles: practice-src/chengyu-titles.json (教育百科 生字詞彙表, 康軒 110 edition).
注音: practice-src/chengyu-zhuyin.json (教育百科 dictionary entry per 成語; fetch_chengyu_zhuyin.py
adds any missing ones). Characters the zhuyin font would read differently there are listed per
成語 (zf), so the app draws them plain instead of with the font's wrong reading.

Run:  py practice-src/fetch_chengyu_zhuyin.py   (only after adding 成語)
      py practice-src/build_chengyu.py          (then py practice-src/stamp_versions.py)
"""
import json, os, re, sys, zipfile
from collections import Counter
from pathlib import Path
import pypdf

sys.stdout.reconfigure(encoding='utf-8')
REPO = Path(__file__).resolve().parent.parent
DOCS = Path(r'C:\Users\herrs\OneDrive\Documents\中文課')
G3_DIR = DOCS / '康軒' / '成語' / 'PDF'
G4_DIR = DOCS / '四年級' / '暑假複習'
G5_PREP = DOCS / '康軒' / '康軒國語五上' / '上課教材'
G5_PDF = DOCS / '康軒' / '康軒國語五上' / '大補帖' / '3.學習單' / '04.國語5上成語加油站(課外補充)' / 'PDF' / '學用'
CN = '一二三四五六七八九十'
# The sheets' own answer typos (the 成語 list on page 1 is right).
ANSWER_TYPOS = {'塞翁之馬': '塞翁失馬', '韋篇三絕': '韋編三絕', '朝夕令改': '朝令夕改'}


def cn_num(s):
    """第十四課 -> 14"""
    s = s.strip('第課')
    if s.isdigit(): return int(s)
    if s == '十': return 10
    if s.startswith('十'): return 10 + CN.index(s[1]) + 1
    if '十' in s: a, b = s.split('十'); return (CN.index(a) + 1) * 10 + (CN.index(b) + 1 if b else 0)
    return CN.index(s) + 1


def squash(t):
    """Drop whitespace and undo the PDF's bold rendering, which repeats each run 4 times
    (出類 出類 出類 出類 拔拔拔拔 -> 出類拔)."""
    t = re.sub(r'/uni([0-9A-Fa-f]{4})', lambda m: chr(int(m.group(1), 16)), t)   # glyphs pypdf names only
    t = re.sub(r'\s+', '', t)
    prev = None
    while prev != t:
        prev, t = t, re.sub(r'(.{1,4}?)\1{3}', r'\1', t)
    return t


def jiayouzhan(pdf):
    """成語加油站 sheet: page 1 lists 「N. 成語：解釋」, page 2 has 「看句子寫成語」 sentences
    with the answer in （ ）. Returns [{w, m, s}] in page-1 order."""
    pages = [p.extract_text() or '' for p in pypdf.PdfReader(str(pdf)).pages]
    defs_txt, sent_txt = squash(pages[0]), squash(''.join(pages[1:]))
    defs_txt = re.split(r'成語加油站\(', defs_txt)[0]
    defs_txt = defs_txt.split('（含四字詞語）', 1)[-1].split('(含四字詞語)', 1)[-1]
    items = []
    for part in re.split(r'(?<![\d.])\d{1,2}\.(?!\d)', defs_txt)[1:]:
        if '：' not in part: continue
        w, m = part.split('：', 1)
        items.append({'w': w, 'm': m})
    sents = {}
    for seg in re.split(r'(?<![\d.])\d{1,2}\.(?!\d)', sent_txt.split('看句子寫成語', 1)[-1])[1:]:
        for raw in re.findall(r'（([^（）]+)）', seg):
            ans = ANSWER_TYPOS.get(raw, raw)
            if any(ans == it['w'] for it in items):
                sents.setdefault(ans, re.sub(r'（' + re.escape(raw) + r'）', ans, seg).strip())
            elif len(raw) >= 3:
                print(f'  {pdf.name[:6]}: answer 「{raw}」 is not in the 成語 list')
    for it in items:
        it['s'] = [sents[it['w']]] if it['w'] in sents else []
    if len(sents) != len(items):
        print(f'  {pdf.name[:28]}: {len(items)} 成語, {len(sents)} sentences;',
              'no sentence for', [it['w'] for it in items if not it['s']])
    return items


def clean_sentence(t, w):
    t = re.sub(r'（課文原句）|\(課文原句\)', '', t).strip()
    t = re.sub(r'(?<=[。！？])（.*$', '', t)          # a stray note after the sentence
    return t if w in t else ''


def docx_xml(p):
    return zipfile.ZipFile(p).read('word/document.xml').decode('utf-8')


def cell_texts(row):
    return [''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>', c)).strip() for c in re.findall(r'<w:tc>.*?</w:tc>', row, re.S)]


def review_tables():
    """四年級 summer review: 課別 | 成語 | 白話解釋 | 例句 (4-cell rows only; the 2/3-cell rows
    are the worksheet's matching exercise)."""
    out = []
    for d in sorted(os.listdir(G4_DIR)):
        p = G4_DIR / d / '成語總複習表.docx'
        if not p.exists(): continue
        term = '四上' if '四上' in d else '四下'
        for row in re.findall(r'<w:tr[ >].*?</w:tr>', docx_xml(p), re.S):
            c = cell_texts(row)
            if len(c) == 4 and re.fullmatch(r'第?[一二三四五六七八九十]+課?', c[0]):    # 「第一課」 or 「十一」
                out.append((term, cn_num(c[0]), {'w': c[1], 'm': c[2], 's': [c[3]] if c[3] else []}))
    return out


def g5_prep(n):
    """五上 成語清單_第NN課.docx (lesson prep): per 成語 slide: 來源 / 解釋 / 例句 / English."""
    p = G5_PREP / f'第{n:02d}課' / '來源' / f'成語清單_第{n:02d}課.docx'
    if not p.exists(): return None
    body = re.sub(r'<w:tbl>.*?</w:tbl>', '', docx_xml(p), flags=re.S)
    paras = [''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>', x)).strip() for x in re.findall(r'<w:p[ >].*?</w:p>', body, re.S)]
    items, cur = [], None
    for t in paras:
        m = re.match(r'第\s*\d+\s*張投影片：(.+)', t)
        if m:
            cur = {'w': m.group(1).strip(), 'm': '', 's': []}; items.append(cur); continue
        if not cur or '：' not in t: continue
        k, v = t.split('：', 1)
        if k == '解釋': cur['m'] = v
        elif k == '例句': cur['s'] = [re.sub(r'（' + re.escape(cur['w']) + r'）', cur['w'], v)]
        elif k == 'English': cur['en'] = v
        elif k == '來源':
            ch = re.search(r'對應生字「(.)」', v)
            if ch: cur['ch'] = ch.group(1)
    return items


def font_misreads(zh):
    """Does the ToneOZ zhuyin font draw a reading other than s for character c? Each font glyph
    composes the character with a zhuyin block, and the font draws each reading with one block
    shared by every character it gives that reading. A block's reading is known when at least two
    characters vouch for it (card readings in game-data.js, readings inside these 成語). Then:
    if s has a known block, c is misread unless it uses that block; otherwise c is misread if its
    own block is known to read differently. Unknown: assume the font is right."""
    cache = REPO / 'practice-src' / '.cache' / 'fontblocks.json'
    if cache.exists():
        blocks = json.loads(cache.read_text(encoding='utf-8'))
    else:
        from fontTools.ttLib import TTFont                     # ~75 s to load the glyf table
        print('  reading the zhuyin font (about a minute)...', flush=True)
        f = TTFont(str(REPO / 'fonts' / 'ToneOZ-Zhuyin-Tsuipita-TC.woff2'))
        glyf, blocks = f['glyf'], {}
        for cp, name in f.getBestCmap().items():
            if cp >= 0x3400 and glyf[name].isComposite():
                for c in glyf[name].components:
                    if c.x == 1536: blocks[chr(cp)] = c.glyphName
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(blocks, ensure_ascii=False), encoding='utf-8')
    src = (REPO / 'game-data.js').read_text(encoding='utf-8')
    entries = json.loads(src[src.index('{'):src.rindex('}') + 1])['entries']
    vouch = {}                                   # block -> reading -> characters
    def add(c, r):
        if blocks.get(c) and r: vouch.setdefault(blocks[c], {}).setdefault(r, set()).add(c)
    for c, e in entries.items(): add(c, e.get('bopomofo'))
    for w, z in zh.items():
        if isinstance(z, list) and len(z) == len(w.replace('，', '')):
            for c, r in zip(w.replace('，', ''), z): add(c, r)
    known, drawn_by = {}, {}
    for b, rd in vouch.items():
        top = sorted(rd.items(), key=lambda kv: -len(kv[1]))
        if len(top[0][1]) >= 2 and (len(top) == 1 or len(top[0][1]) >= 2 * len(top[1][1])):
            known[b] = top[0][0]
            drawn_by[top[0][0]] = b
    def misread(c, s):
        b = blocks.get(c)
        if not b: return False
        if s in drawn_by: return drawn_by[s] != b
        return b in known and known[b] != s
    return misread


def main():
    titles = json.loads((REPO / 'practice-src' / 'chengyu-titles.json').read_text(encoding='utf-8'))
    lessons, items, by_w = [], [], {}

    RANK = {'review': 0, 'prep': 1, 'pdf': 2}       # whose 解釋 wins when lessons share a 成語: the 白話 one

    def add(term, n, entries, src):
        key = f'{term}{n:02d}'
        if key not in [l['key'] for l in lessons]:
            lessons.append({'key': key, 'term': term, 'n': n, 'title': titles.get(key, '')})
        for e in entries:
            w = e['w']
            if not re.fullmatch(r'[\u3400-\u9fff\uf900-\ufaff，]{3,12}', w):
                print('  skipped odd entry', key, w); continue
            if not e.get('m'):
                print('  no meaning', key, w)
            e['s'] = [x for x in (clean_sentence(t, w) for t in e.get('s', [])) if x]
            if w in by_w:                      # same 成語 in another lesson: filed under the first, add the lesson
                it = by_w[w]
                if key not in it['L']: it['L'].append(key)
                if e.get('m') and RANK[src] < it['_r']: it['m'], it['_r'] = e['m'], RANK[src]
                it['s'] += [s for s in e.get('s', []) if s not in it['s']]
                for k in ('en', 'ch'):
                    if e.get(k) and not it.get(k): it[k] = e[k]
                continue
            it = {'w': w, 'm': e.get('m', ''), 's': list(e.get('s', [])), 'L': [key], '_r': RANK[src]}
            for k in ('en', 'ch'):
                if e.get(k): it[k] = e[k]
            by_w[w] = it; items.append(it)

    # 三上 / 三下, in lesson order
    g3 = []
    for f in os.listdir(G3_DIR):
        name = f.encode('cp437').decode('big5') if not re.search(r'[\u4e00-\u9fff]', f) else f
        m = re.match(r'\d+\.國語3([上下])成語加油站第(\d+)課', name)
        if not m: print('  ?', name); continue
        g3.append(('上下'.index(m.group(1)), int(m.group(2)), '三' + m.group(1), f))
    for _, n, term, f in sorted(g3):
        add(term, n, jiayouzhan(G3_DIR / f), 'pdf')
    # 四上 / 四下
    for term, n, e in sorted(review_tables(), key=lambda r: ('上下'.index(r[0][1]), r[1])):
        add(term, n, [e], 'review')
    # 五上
    for n in range(1, 15):
        prep = g5_prep(n)
        if prep:
            add('五上', n, prep, 'prep')
        else:
            pdf = next(G5_PDF.glob(f'{n:02d}.國語5上成語加油站第{n:02d}課(學).pdf'))
            add('五上', n, jiayouzhan(pdf), 'pdf')

    # 五上 sheets list one 成語 per 生字, in 生字 order: name the 生字 where the prep file didn't
    g5 = json.loads((REPO / 'curriculum-g5a.json').read_text(encoding='utf-8'))['lessons']
    for it in items:
        if it.get('ch'): continue
        for key in it['L']:
            if key.startswith('五上'):
                hits = [c for c in g5.get(f'L{int(key[2:])}', '') if c in it['w']]
                if len(hits) == 1: it['ch'] = hits[0]; break

    # 注音, and where the zhuyin font would read a character differently
    zh = json.loads((REPO / 'practice-src' / 'chengyu-zhuyin.json').read_text(encoding='utf-8'))
    wrong, misread, nz = font_misreads(zh), Counter(), []
    for it in items:
        z = zh.get(it['w'])
        han = [i for i, c in enumerate(it['w']) if c != '，']
        if not isinstance(z, list) or len(z) != len(han):
            nz.append(it['w']); continue
        it['z'] = ' '.join(z)
        zf = [i for i, syl in zip(han, z) if wrong(it['w'][i], syl)]
        if zf:
            it['zf'] = zf
            misread.update(f"{it['w'][i]}{syl}" for i, syl in zip(han, z) if i in zf)
    print('no 注音:', nz)
    print('font would misread', sum(misread.values()), 'characters, e.g.', misread.most_common(12))

    order = {t: i for i, t in enumerate(['三上', '三下', '四上', '四下', '五上'])}
    lessons.sort(key=lambda l: (order[l['term']], l['n']))
    counts = {}
    for it in items:
        for k in it['L']: counts[k] = counts.get(k, 0) + 1
    for l in lessons: l['count'] = counts.get(l['key'], 0)
    for it in items: del it['_r']
    data = {'source': 'Her 康軒 成語 materials: 三上/三下 and 五上 成語加油站, 四年級暑假複習 成語總複習表, 五上 成語清單 (lesson prep).',
            'lessons': lessons, 'items': items}
    js = '// Generated by practice-src/build_chengyu.py: do not edit by hand.\nwindow.ZH_CHENGYU = ' + \
         json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
    (REPO / 'chengyu-data.js').write_text(js, encoding='utf-8')
    print('lessons', len(lessons), 'idioms', len(items), '| with sentence', sum(1 for i in items if i['s']),
          '| with English', sum(1 for i in items if i.get('en')))
    for t in order:
        ls = [l for l in lessons if l['term'] == t]
        print(' ', t, len(ls), 'lessons', sum(l['count'] for l in ls), 'idioms')


if __name__ == '__main__':
    main()

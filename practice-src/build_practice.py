"""Build practice-data.js: per-character study material for the review app, assembled from the
publisher pack and the user's own lesson-prep tables. Character-focused on purpose (the app
reviews characters, not the lesson's article), so 課文 quotes are stripped.

Sources
  words      上課教材/第XX課/生字語詞表_第XX課.docx  (user's tables: word, Chinese gloss, English)
             fallback: 康軒《國語5上生字解釋》 example words (no gloss) when a lesson has no table yet
  sentence   康軒《國語5上各課生字詞語解釋》 例句 (everyday example sentences)
  senses     康軒《國語5上生字解釋》 (the character's meanings, with part of speech)
  look-alikes / other readings   康軒《國語5上字音字形》 via practice-src/ziyin.json (proof-read)
  earlier chars  practice-src/earlier-words.json (kid words + English + sentence, written in batches)

Run:  py practice-src/build_practice.py         (writes ../practice-data.js and a coverage report)
"""
import html, json, re, sys, zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PREP = Path(r'C:\Users\herrs\OneDrive\Documents\中文課\康軒\康軒國語五上\上課教材')
CN = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十', '十一', '十二', '十三', '十四']

LESSONS = {k: list(v) for k, v in json.loads((REPO / 'curriculum-g5a.json').read_text(encoding='utf-8'))['lessons'].items()}
LESSON_OF = {c: int(k[1:]) for k, v in LESSONS.items() for c in v}
ZIYIN = json.loads((HERE / 'ziyin.json').read_text(encoding='utf-8'))


def is_han(c):
    return 0x4E00 <= ord(c) <= 0x9FFF or 0x3400 <= ord(c) <= 0x4DBF


def split_lessons(text):
    """'第一課 …' headings -> {1: text, 2: text, ...}"""
    parts = re.split(r'第([一二三四五六七八九十]+)課', text)
    out = {}
    for i in range(1, len(parts) - 1, 2):
        out[CN.index(parts[i]) + 1] = out.get(CN.index(parts[i]) + 1, '') + parts[i + 1]
    return out


# ---------- 1. the user's 生字語詞表 (word tables) ----------
def docx_blocks(path):
    xml = zipfile.ZipFile(path).read('word/document.xml').decode('utf-8')
    body = xml.split('<w:body>')[1]
    def text_of(frag):
        frag = frag.replace('<w:tab/>', '\t').replace('<w:br/>', '\n')
        return html.unescape(''.join(re.findall(r'<w:t(?:\s[^>]*)?>(.*?)</w:t>', frag, re.S))).strip()
    for b in re.findall(r'(<w:tbl>.*?</w:tbl>|<w:p[ >].*?</w:p>)', body, re.S):
        if b.startswith('<w:tbl>'):
            rows = []
            for r in re.findall(r'<w:tr[ >].*?</w:tr>', b, re.S):
                rows.append([text_of(c) for c in re.findall(r'<w:tc>.*?</w:tc>', r, re.S)])
            yield ('table', rows)
        else:
            t = text_of(b)
            if t:
                yield ('p', t)


def clean_gloss(zh):
    zh = re.sub(r'課文[：:].*$', '', zh).strip()          # character focus: drop the article quote
    zh = re.sub(r'\s+', '', zh)
    return zh


def parse_word_table(lesson):
    path = PREP / f'第{lesson:02d}課' / f'生字語詞表_第{lesson:02d}課.docx'
    if not path.exists():
        return {}
    words, cur = {}, None
    for kind, val in docx_blocks(path):
        if kind == 'p':
            m = re.match(r'^(\S)\s*[　 ]+[ㄅ-ㄩˊˇˋ˙]', val)
            if m and m.group(1) in LESSONS[f'L{lesson}']:
                cur = m.group(1)
                words.setdefault(cur, [])
        elif kind == 'table' and cur:
            for row in val[1:]:
                if len(row) < 5:
                    continue
                cat, w, src, zh, en = row[:5]
                if not w or '查無' in w or cur not in w:
                    continue
                g = clean_gloss(zh)
                words[cur].append({'w': w, 'zh': g, 'en': en.strip(), 'src': src.strip()})
    return words


# ---------- 2. publisher 生字詞語解釋 (word + explanation + example sentence) ----------
def parse_ciyu():
    text = (HERE / 'src-text' / '生字詞語解釋.txt').read_text(encoding='utf-8')
    out = {}                                               # char -> [{w, zh, s}]
    for L, body in split_lessons(text).items():
        for m in re.finditer(r'^\s*\d+\.(.+?)：(.*?)$', body, re.M):
            word, rest = m.group(1).strip(), m.group(2).strip()
            expl, _, sent = rest.partition('例句')
            for c in word:
                if LESSON_OF.get(c) == L:
                    out.setdefault(c, []).append({'w': word, 'zh': expl.strip(), 's': sent.strip()})
    return out


# ---------- 3. publisher 生字解釋 (senses with example words) ----------
POS = {'動': '動詞', '名': '名詞', '形': '形容詞', '副': '副詞', '量': '量詞', '助': '助詞', '代': '代詞', '連': '連詞', '介': '介詞', '嘆': '嘆詞'}


def parse_senses():
    text = (HERE / 'src-text' / '生字解釋.txt').read_text(encoding='utf-8')
    out = {}
    for L, body in split_lessons(text).items():
        blocks = re.split(r'^\s*\d{2}(\S)\s*$', body, flags=re.M)
        for i in range(1, len(blocks) - 1, 2):
            ch, chunk = blocks[i], blocks[i + 1]
            if LESSON_OF.get(ch) != L:
                continue
            senses = []
            for line in chunk.strip().split('\n'):
                line = re.sub(r'^[⑴-⒇]', '', line.strip())
                if not line:
                    continue
                pos = line[0] if line[0] in POS else ''
                body_ = line[1:] if pos else line
                d, _, ex = body_.partition('例：')
                exw = [w.strip('。 ') for w in re.split('[、，]', ex) if w.strip('。 ')]
                senses.append({'pos': POS.get(pos, ''), 'def': d.strip('。 ') + '。', 'ex': exw})
            out[ch] = senses
    return out


TZ = json.loads((REPO / 'tzdict.json').read_text(encoding='utf-8'))


def moe_sentences(c):
    """Sentence-like [例] examples for c from the MOE dictionary (skip bare word lists and classical quotes)."""
    out = []
    for ex in re.findall(r'\[例\]([^\n\[]+)', TZ.get(c, {}).get('definition', '')):
        ex = ex.strip()
        if '《' in ex or '〈' in ex or c not in ex:
            continue
        if len(ex) >= 9 and ex[-1] in '。！？' and '、' not in ex[:6]:
            out.append(ex)
    return out


ENCYCLOPEDIC = ('動物名', '植物名', '鳥綱', '哺乳綱', '國名', '地名', '人名', '書名')


def quiz_gloss(zh):
    """A short explanation that works as a multiple-choice option: first sentence, no
    reading notes or 此處 asides, not an encyclopedia line. '' when nothing suitable."""
    g = re.sub(r'[（(][^）)]*[）)]', '', zh)                  # drop parenthetical notes
    g = re.split(r'此處|本課|念ㄅ|念[ㄅ-ㄩ]', g)[0]
    g = g.split('。')[0].strip('，、；： ')
    if not g or g.startswith(ENCYCLOPEDIC) or len(g) > 24 or len(g) < 2:
        return ''
    return g + '。'


def chengyu_gloss(m):
    """Quiz meaning for a 成語 from her file: the figurative sense (after 比喻) if it has one, else the
    first sentence; '' when it is too long for a choice."""
    g = re.sub(r'[⑴-⒇]', '', m)
    if '比喻' in g:
        g = g.split('比喻')[-1]
    g = g.split('。')[0].strip('，、；：:「」 ')
    g = re.sub(r'^(指|形容|也)', '', g) if len(g) > 24 else g
    return g + '。' if 2 <= len(g) <= 24 else ''


def main():
    ciyu, senses = parse_ciyu(), parse_senses()
    tables = {}
    for L in range(1, 15):
        tables.update(parse_word_table(L))

    chars = {}
    report = {'table words': 0, 'fallback words': 0, 'with sentence': 0, 'with senses': 0, 'with look-alikes': 0, 'multi-reading': 0}
    missing_sentence, missing_words = [], []
    for L in range(1, 15):
        for c in LESSONS[f'L{L}']:
            d = {'lesson': L}
            # words
            if tables.get(c):
                d['words'] = tables[c]
                report['table words'] += 1
            else:
                seen, ws = set(), []
                for e in ciyu.get(c, []):                       # publisher word with explanation first
                    if e['w'] not in seen:
                        seen.add(e['w']); ws.append({'w': e['w'], 'zh': e['zh'].rstrip('。') + '。', 'en': '', 'src': '康軒詞語解釋'})
                for s in senses.get(c, []):
                    for w in s['ex']:
                        if c in w and w not in seen and 2 <= len(w) <= 4:
                            seen.add(w); ws.append({'w': w, 'zh': '', 'en': '', 'src': '康軒生字解釋'})
                d['words'] = ws[:5]
                if ws:
                    report['fallback words'] += 1
            if not d['words']:
                missing_words.append(c)
            for w in d['words']:
                w['q'] = quiz_gloss(w['zh'])
                if w['src'].startswith('康軒') and not tables.get(c):   # placeholder until her table exists:
                    w['zh'] = w['q']                                   # short explanation or none at all
                if len(w['zh']) > 60:                            # keep the card readable
                    w['zh'] = w['zh'][:58].rstrip('，、；') + '…'
            # example sentences: publisher sentences that contain the character,
            # else full everyday sentences from the MOE dictionary's [例] (no classical quotes)
            sents = [e['s'] for e in ciyu.get(c, []) if e['s'] and c in e['s']]
            src = '康軒'
            if not sents:
                sents, src = moe_sentences(c), '教育部國語辭典'
            if sents:
                d['sentences'] = sents[:3]
                d['sentenceSource'] = src
                report['with sentence'] += 1
                if src != '康軒':
                    report['dictionary sentence'] = report.get('dictionary sentence', 0) + 1
            else:
                missing_sentence.append(c)
            if senses.get(c):
                d['senses'] = senses[c]
                report['with senses'] += 1
            # look-alikes and readings from 字音字形
            for g in ZIYIN.get(f'L{L}', []):
                mem = next((m for m in g['members'] if m['char'] == c), None)
                if not mem:
                    continue
                others = [{'char': m['char'], 'zhuyin': m['readings'][0]['zhuyin'], 'word': m['readings'][0]['words'][0]}
                          for m in g['members'] if m['char'] != c]
                if others:
                    d['lookalikes'] = others
                    report['with look-alikes'] += 1
                if len(mem['readings']) > 1:
                    d['readings'] = [{'zhuyin': r['zhuyin'], 'words': r['words']} for r in mem['readings']]
                    report['multi-reading'] += 1
                break
            chars[c] = d

    # Earlier characters (二上–四下, reviewed before 五上): hand-written kid words with English and an
    # everyday sentence from earlier-words.json (merge_earlier_words.py). No lesson number, so their
    # cards keep the plain title; the quiz uses the words and sentence like a lesson character's.
    early = json.loads((HERE / 'earlier-words.json').read_text(encoding='utf-8'))['chars']
    for c, e in early.items():
        if c in chars:                  # a 五上 character: keep her words, borrow the sentence if it has none
            if e['sentence'] and not chars[c].get('sentences'):
                chars[c]['sentences'], chars[c]['sentenceSource'] = [e['sentence']], '字卡例句'
            continue
        d = {}
        if e['words']:
            d['words'] = [{'w': w['w'], 'zh': w['zh'], 'en': w['en'], 'src': '成語' if 'cy' in w else '字卡語詞',
                           'q': chengyu_gloss(w['zh']) if 'cy' in w else quiz_gloss(w['zh'])} for w in e['words']]
        if e.get('readings'):                      # 多音字: every 國語小字典 reading, card's first
            d['readings'] = e['readings']
        if e['sentence']:
            d['sentences'], d['sentenceSource'] = [e['sentence']], '字卡例句'
        chars[c] = d
    report['earlier chars'] = sum(1 for c in early if c not in LESSON_OF)

    # games: groups and multi-reading characters by lesson (all members, not only lesson chars)
    # keep single-member groups too: they carry multi-reading characters (縱, 禁, 稱 …) for 讀音對決;
    # the look-alike game skips groups with fewer than two characters on its own
    groups = {L: [{'members': [{'char': m['char'], 'readings': m['readings']} for m in g['members']]}
                  for g in ZIYIN[f'L{L}']] for L in range(1, 15)}
    # first scheduled day of each lesson (games only use lessons she has reached)
    sched = json.loads((REPO / 'schedule.json').read_text(encoding='utf-8'))
    starts = {}
    for day in sorted(d for d in sched if d >= '2026-08-16'):     # Grade-5 curriculum began 8/16
        for c in sched[day][:2]:
            L = LESSON_OF.get(c)
            if L and f'L{L}' not in starts and LESSONS[f'L{L}'][0] == c:
                starts[f'L{L}'] = day
    # Card data for look-alike characters the app has no entry for (so every look-alike chip opens a
    # card): 教育部國語辭典簡編本 (tzdict.json) sense 1, same conversion as the app's other entries.
    game = (REPO / 'game-data.js').read_text(encoding='utf-8')
    have = set(json.loads(game[game.index('{'):game.rindex('}') + 1])['entries'])
    extra = {}
    for L in groups.values():
        for g in L:
            for m in g['members']:
                c = m['char']
                if c in have or c in extra or c not in TZ:
                    continue
                t = TZ[c]
                sense1 = re.split(r'\n\s*2\.', t['definition'])[0]
                sense1 = re.sub(r'^1\.', '', sense1).split('[例]')[0].strip()
                phrases = [{'word': ph['word'], 'zh': ph['zh']} for k in sorted(t.get('phrases') or {})
                           for ph in t['phrases'][k]][:5]
                extra[c] = {'radical': t['radical'], 'bopomofo': t['bopomofo'], 'definition': sense1, 'phrases': phrases}
    # Characters with an official stroke-order animation (教育部《國字標準字體筆順學習網》 embed list,
    # 全筆順動畫嵌入碼網址列表.csv, kept in src-text/ and not published). Without the CSV, keep the
    # list from the last build.
    stroke_csv = HERE / 'src-text' / 'moe-stroke-embeds.csv'
    if stroke_csv.exists():
        import csv
        rows = list(csv.reader(stroke_csv.open(encoding='utf-8-sig')))[1:]
        stroke = ''.join(sorted({r[2] for r in rows if len(r) >= 4 and r[1].strip().isdigit()
                                 and chr(int(r[1])) == r[2] and 'dictFrame.jsp?ID=' in r[3]}))
    else:
        old_js = (REPO / 'practice-data.js').read_text(encoding='utf-8')
        stroke = json.loads(old_js[old_js.index('{'):old_js.rindex('}') + 1]).get('strokeChars', '')
    payload = {'source': 'practice-src/build_practice.py', 'chars': chars,
               'groups': {f'L{k}': v for k, v in groups.items()}, 'lessonStarts': starts,
               'extraEntries': extra, 'strokeChars': stroke}
    (REPO / 'practice-data.js').write_text(
        '// Per-character practice material (words, example sentences, look-alikes, readings).\n'
        '// Built by practice-src/build_practice.py from the publisher pack + lesson-prep tables; do not edit by hand.\n'
        'window.ZH_PRACTICE = ' + json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + ';\n',
        encoding='utf-8')

    print("characters:", len(chars), "| extra look-alike cards:", ''.join(extra) or '-',
          "| stroke animations:", len(stroke), "| lesson chars without:", ''.join(c for c in chars if c not in stroke) or '-')
    for k, v in report.items():
        print(f"  {k:18s} {v}")
    print("  no words at all   ", ''.join(missing_words) or '-')
    print("  no sentence       ", ''.join(missing_sentence) or '-')
    print("lessons with a 生字語詞表:", sorted({LESSON_OF[c] for c in tables}))
    print("practice-data.js:", round((REPO / 'practice-data.js').stat().st_size / 1024), "KB")


if __name__ == '__main__':
    main()

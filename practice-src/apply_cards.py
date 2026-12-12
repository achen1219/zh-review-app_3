"""Apply kid-definitions.json (kid definition, English, corrected readings) to game-data.js entries.
Idempotent; re-run after editing kid-definitions.json or after game-data.js is regenerated.
Run:  py practice-src/apply_cards.py
"""
import json, sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
REPO = Path(__file__).resolve().parent.parent
GP = REPO / 'game-data.js'
kid = json.loads((REPO / 'kid-definitions.json').read_text(encoding='utf-8'))
raw = GP.read_text(encoding='utf-8')
i, j = raw.index('{'), raw.rindex('}')
obj = json.loads(raw[i:j + 1])
E = obj['entries']
changed = []
for c, v in kid['cards'].items():
    new = dict(E[c], definition=v['def'], en=v['en'])
    if c in kid['bopomofo_fixes']:
        new['bopomofo'] = kid['bopomofo_fixes'][c]
    if new != E[c]:
        changed.append(c)
        E[c] = new
body = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
assert json.loads(body)['schedule'] == json.loads(raw[i:j + 1])['schedule']
GP.write_text(raw[:i] + body + raw[j + 1:], encoding='utf-8', newline='')
print("entries updated:", ''.join(changed) or 'none')

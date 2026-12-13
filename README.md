# 🐾 小寵物中文練習店 — Little Pet Chinese Practice Shop

A gamified Traditional Chinese (繁體中文) character-practice app for kids.
Answer questions to earn coins, then spend them feeding, cleaning, and dressing up a virtual pet.

**Live app:** https://achen1219.github.io/zh-review-app_3/

## How it works

Each day the app presents a set of scheduled review characters (生字卡 flashcards with zhuyin,
radical, definition, and example phrases). After reviewing the cards, the child unlocks the
practice games and earns coins for correct answers. A daily goal of 30 questions keeps the
pet happy — skipping a day has consequences!

### Games

| Game | Skill practiced |
| --- | --- |
| ⚡ 快問快答 | Character/phrase meaning and fill-in-the-blank, against the clock |
| 🫧 泡泡快打 | Pop the bubble showing the target character — watch out for lookalikes |
| 🃏 配對遊戲 | Match characters to meanings |
| 🔊 讀音對決 | Heteronyms (破音字): pick the right pronunciation in context |
| 🔍 字形捉迷藏 | Visually confusable characters: find the right one |
| 🎧 聽音選詞 | Hear a word, tap it among look-alike, close-sounding and same-length words (not part of 每日練習) |

### Features

- 🛍️ Pet shop with pets, food, baths, toys, clothes, and shoes
- 📖 Missed-answer review: get a question wrong and the flashcard comes back
- ☁️ Cross-device sync via a 6-character family code (Firebase Firestore)
- 📊 Parent dashboard with practice days, accuracy, per-day history, and 🧩 最需要加強的字 (her
  hardest characters, tap one to open its card)
- 🔊 Sound: the device's own Taiwanese Mandarin voice (iPad Mei-Jia; Windows Yating/Hanhan/Zhiwei)
  reads the character, each word, the example sentence and the other readings; hidden where no
  Mandarin voice exists. 縱/禁 alone or in their card-reading words (縱谷, 不禁) are spoken as
  蹤/金, because the voices default to the other reading
- ✍️ Stroke order: the official animation of 教育部《國字標準字體筆順學習網》 (Taiwan standard),
  shown in the app through the site's own embed frame (`dictFrame.jsp?ID=<code point>`); tap to
  play, needs internet. The button only appears for characters on the site's embed list
  (`strokeChars` in practice-data.js; every lesson character except 鶇)
- 🔁 Mistake memory per character (`state.charStats`, synced): a miss adds 2 to its "needs practice"
  score, a second-try answer 0.7, each first-try answer shrinks it ×0.7. The daily deck gives each
  character a share of the 30 questions: 1, +1.5 in its first 3 days on the schedule, + its score
  (max 3); up to 3 characters from earlier days with a score ≥ 1 join the day (marked 🔁 常錯的字).
  Only multiple-choice answers count, not the speed games (bubbles, matching)
- 📱 Installable as a home-screen app on iPad/Android (PWA manifest)

## Project structure

```
index.html          App shell, styles, and all game logic (vanilla JS, no build step)
game-data.js        Generated review schedule + per-character data (zhuyin, definitions, phrases)
confusable-data.js  Heteronym and confusable-character question banks
manifest.json       PWA manifest
icons/              App icons
fonts/              ToneOZ zhuyin font (WOFF2)
schedule.json       Source data used to generate game-data.js (not loaded by the app)
tzdict.json         Source dictionary used to generate game-data.js (not loaded by the app)
curriculum-g5a.json 康軒國語五上 lessons 1-14 生字, from the publisher's 生字表
kid-definitions.json Kid-friendly definitions + English for those 260 characters, plus the 407
                    earlier (二上–四下) characters the 2026 review covers
card-images.js      Character -> picture map for the study cards (written by card-art/slice.py)
images/cards/       Study-card pictures, 512px WebP, named by code point (u62d4.webp = 拔)
card-art/           How the pictures are made (see below)
```

## Practice material (practice-data.js)

Review is about understanding each character, not the lesson's article. For every 生字 the
app has words, an everyday example sentence, other readings (多音字) and look-alike characters,
all assembled (not invented) by `practice-src/`:

| Script | Does |
|---|---|
| `doc2txt.py` | reads the publisher's old `.doc` files without Word |
| `parse_ziyin.py` | 康軒《字音字形》 → look-alike groups + readings (`ziyin.json`); readings proof-read against the printed zhuyin with `verify_ziyin.py` |
| `build_practice.py` | words from the lesson-prep 生字語詞表 (課文 quotes stripped; publisher words as a placeholder for lessons without a table), sentences from 康軒《生字詞語解釋》, senses from 《生字解釋》 → `practice-data.js` |
| `apply_cards.py` | applies `kid-definitions.json` (kid definition, English, corrected readings) to `game-data.js` |
| `verify_cards.py` | proof sheets of every card reading against the printed 生字表 |
| `stamp_versions.py` | adds `?v=<hash>` to the data `<script>` tags so browsers reload changed data |

After a new lesson's 生字語詞表 exists: `py practice-src/build_practice.py` then
`py practice-src/stamp_versions.py`.

**Daily questions** are dealt from a deck (`dealDeck` in index.html): every possible question about
the day's characters has a key, keys already asked are kept per day in localStorage so nothing
repeats, characters take turns, and the harder kinds come first: 哪一個語詞有錯字, 句子裡的錯字,
sentence/word fill-ins whose choices all look or sound alike, meaning → character, and tones. A
wrong choice that would form a real word (checked against every word the app knows) is never
offered. A missed character comes back three questions later, asked another way.

Look-alike chips on a card open that character's card (`openCharCard`), including characters
outside her lessons (dictionary entries; `extraEntries` in practice-data.js covers the few the app
lacked).

The zhuyin web font only knows each character's default reading; characters whose lesson
reading differs (`FONT_READING_FIX` in index.html: 縱 ㄗㄨㄥ, 禁 ㄐㄧㄣ) are drawn in the
plain font with the correct zhuyin beside them.

Stroke-order coverage comes from the site's list 全筆順動畫嵌入碼網址列表.csv (6,063 characters),
kept as `practice-src/src-text/moe-stroke-embeds.csv` (not published). `build_practice.py` turns
it into `strokeChars`; without the CSV it keeps the list from the last build.

## Study-card pictures

Each 生字卡 can show a picture that explains the character. A card without a picture
looks exactly as before, so pictures can be added a few at a time.

1. `card-art/scenes.json` holds one scene per character (pairs like 珊瑚 share one).
   `py card-art/build_prompts.py` groups them six per ChatGPT request and writes
   `card-art/prompts.html` (also online at `/card-art/prompts.html`) with copy buttons.
2. Paste a sheet's prompt into ChatGPT, download the 3 × 2 grid it draws, and save it in
   `card-art/inbox/` as `sheet-NN.png` (or `拔.png` for a single redo).
3. `py card-art/slice.py` finds the gutters, cuts the panels, saves them to `images/cards/`,
   rebuilds `card-images.js`, and writes labelled contact sheets to `card-art/review/` so
   every picture can be checked against its character before it is pushed.

## Development

No build step — serve the folder with any static server:

```sh
python -m http.server 3456
# open http://localhost:3456
```

Progress is stored in `localStorage`; cloud sync only activates once a family code is created.

## Deployment

Pushes to `main` deploy automatically via GitHub Pages.

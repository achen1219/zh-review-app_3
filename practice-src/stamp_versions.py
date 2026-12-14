"""Stamp each data <script src> in index.html with a short hash of the file's contents
(e.g. practice-data.js?v=3f9a1c2e), so browsers fetch a data file again exactly when it
changes and keep using the cached copy otherwise. Run after any data rebuild.
Run:  py practice-src/stamp_versions.py
"""
import hashlib, re, sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
REPO = Path(__file__).resolve().parent.parent
FILES = ['game-data.js', 'confusable-data.js', 'card-images.js', 'practice-data.js', 'chengyu-data.js']
p = REPO / 'index.html'
html = p.read_text(encoding='utf-8')
for f in FILES:
    v = hashlib.sha1((REPO / f).read_bytes()).hexdigest()[:8]
    html, n = re.subn(r'<script src="' + re.escape(f) + r'(\?v=[0-9a-f]+)?"></script>',
                      f'<script src="{f}?v={v}"></script>', html)
    print(f"{f:20s} v={v}  ({n} tag)")
p.write_text(html, encoding='utf-8', newline='')

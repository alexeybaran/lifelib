"""Score (Cython's count of Python C-API interactions) of every source line of the named
functions in a Cython annotation html: usage annot.py FILE.html NAME [NAME ...]"""
import re, sys, html
src = open(sys.argv[1]).read()
rows = re.findall(r'<pre class="cython line score-(\d+)"[^>]*>(.*?)</pre>', src, re.S)
lines = [(int(s), re.sub('<[^>]+>', '', html.unescape(t)).rstrip()) for s, t in rows]
names = sys.argv[2:]
cur = None; indent = None
for s, t in lines:
    m = re.match(r'\+?\s*\d+:\s?(\s*)def (\w+)\(', t)
    if m:
        cur = m.group(2) if m.group(2) in names else None
    if cur:
        print(f'{s:4d} {t[:170]}')

from pathlib import Path
import re

tag = '<meta name="google-site-verification" content="bNEd929pKWnv3eiyLRpK56n4W0SSEIggL_geAzB2jk4" />'
token = "bNEd929pKWnv3eiyLRpK56n4W0SSEIggL_geAzB2jk4"
files = list(Path("dist").rglob("*.html"))
added = 0
already = 0
missing_head = 0

for f in files:
    s = f.read_text(encoding="utf-8")
    if token in s:
        already += 1
    elif re.search(r"</head\s*>", s, re.I):
        s = re.sub(r"</head\s*>", tag + "\n</head>", s, count=1, flags=re.I)
        f.write_text(s, encoding="utf-8")
        added += 1
    else:
        missing_head += 1

print("HTML files:", len(files))
print("Tags added:", added)
print("Already verified:", already)
print("Files without closing head:", missing_head)
print("Total tagged:", added + already)

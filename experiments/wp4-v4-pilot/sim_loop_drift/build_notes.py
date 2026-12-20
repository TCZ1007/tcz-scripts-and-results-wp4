"""assemble the notes: notes/part*.md with {{tables_x}} replaced by tables_x.md -> destination"""
import re, sys
from pathlib import Path
H = Path(__file__).resolve().parent
DEST = Path(r"F:\ETH\Vision Algorithm\scripts-and-results\research_notes\位姿图加回环处理漂移\D_real_data_experiments.md")
txt = "".join(open(H / "notes" / ("part%d.md" % i), encoding="utf-8").read() for i in (0, 1, 2, 3, 4, 5, 6))
def sub(m):
    raw = open(H / (m.group(1) + ".md"), "rb").read()
    try:
        t = raw.decode("utf-8")
    except UnicodeDecodeError:
        t = raw.decode("cp1252")
    return t.replace("\r\n", "\n").strip("\n")
txt = re.sub(r"\{\{(tables_[a-z0-9_]+)\}\}", sub, txt)
if "--dry" in sys.argv:
    print(len(txt), txt.count("\n")); sys.exit()
DEST.write_text(txt, encoding="utf-8")
print("written", DEST, len(txt), "chars", txt.count("\n"), "lines")

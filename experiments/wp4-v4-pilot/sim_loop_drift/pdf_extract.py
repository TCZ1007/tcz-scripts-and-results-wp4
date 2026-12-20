import sys, re, zlib
# minimal text extraction: inflate Flate streams and print text-show operators (good enough to locate sentences)
data = open(sys.argv[1], "rb").read()
out = []
for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
    try:
        s = zlib.decompress(m.group(1))
    except Exception:
        continue
    if b"BT" not in s:
        continue
    for t in re.finditer(rb"\[(.*?)\]\s*TJ|\((.*?)\)\s*Tj", s, re.S):
        if t.group(1) is not None:
            parts = re.findall(rb"\(((?:\\.|[^\\)])*)\)|(-?\d+\.?\d*)", t.group(1))
            line = b""
            for a, b in parts:
                if a:
                    line += a
                elif b and float(b) < -200:
                    line += b" "
            out.append(line)
        else:
            out.append(t.group(2))
txt = b"\n".join(out).decode("latin-1")
open(sys.argv[2], "w", encoding="utf-8").write(txt)
print(len(txt))

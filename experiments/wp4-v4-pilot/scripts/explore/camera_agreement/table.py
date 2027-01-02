"""One table for the three methods: do the cameras agree with each other (px at revisits), does the map stand where the robot expects it (px at the reference view), and what follows in the scores."""
import re, sys
from pathlib import Path
D = Path(sys.argv[1]); S = Path(sys.argv[2]); out = []
agree = {}
for f in ("agree_fr1.txt", "agree_fr3.txt", "agree_drift_fr1.txt", "agree_drift_fr3.txt"):
    sc = None
    for l in open(S / f, encoding="utf-8"):
        if l.startswith("=="): sc = l.split()[1]; continue
        m = re.match(r"(\w+)\s+(input|A L\+D\+E|A H\+D\+E|A H\+D|B|ORB-SLAM3)\s+n=(\d).*?1 apart\s+([\d.]+).*?10 apart\s+([\d.]+).*?revisits\s+([\d.]+)", l)
        if m: agree[sc, m[1], m[2]] = (int(m[3]), float(m[4]), float(m[5]), float(m[6]))
shift = {}; sc = None
for l in open(D / "displacement_px_and_test_psnr.txt", encoding="utf-8"):
    if l.strip() in ("desk", "office"): sc = l.strip(); continue
    m = re.match(r"\s+(\w+)\s+(Exposure Only|L\+Depth\+E|Method B|ORB-SLAM3)\s+n=(\d)\s+([\d.]+) \|\s+([\d.]+) \(.*?\) \|\s*([-\d.]+|no test score here)(?: \| ([\d.]+))?", l)
    if m: shift[sc, m[1], m[2]] = (float(m[5]), m[6], m[7])
fit = {}
for l in open(D / "query_view_fitting_validation.txt", encoding="utf-8"):
    m = re.match(r"(\w+)\s+(Exposure Only|Method B|ORB-SLAM3).*?desk [\d.]+ -> ([\d.]+) dB.*?office [\d.]+ -> ([\d.]+) dB", l)
    if m: fit["desk", m[1], m[2]] = m[3]; fit["office", m[1], m[2]] = m[4]
N = {"input": "Exposure Only", "A L+D+E": "L+Depth+E", "B": "Method B", "ORB-SLAM3": "ORB-SLAM3"}
for sc in ("desk", "office"):
    print(sc); print("  condition  method          px at revisits | px at the reference view | test PSNR against Clean | test LPIPS | validation PSNR after fitting every view")
    for c in ("clean", "rot4", "trans4", "mix4", "rot5", "trans5", "mix5", "yaw4", "dtr4", "yaw5", "dtr5"):
        for a, n in N.items():
            g = agree.get((sc, c, a)) or (agree.get((sc, "clean", a)) if a == "ORB-SLAM3" or c == "clean" and a == "B" else None) or (agree.get((sc, "clean", "input")) if c == "clean" and a == "B" else None)
            h = shift.get((sc, c, n)); f = fit.get((sc, c, n), "-")
            if g is None and h is None: continue
            print("  %-9s  %-14s  %s | %s | %s | %s | %s" % (c, n, "%6.2f%s" % (g[3], "" if g[0] == 3 else " (one run)") if g else "   -  ", "%5.1f" % h[0] if h else "  -  ", h[1] if h else "-", h[2] if h and h[2] else "-", f))
print("\nJoint optimisation with the larger step H and both extra losses under drift (k4 to k6), px at revisits, input -> result")
for sc in ("desk", "office"): print("  ", sc, ", ".join("%s %.1f -> %.1f" % (c, agree[sc, c, "input"][3], agree[sc, c, "A H+D+E"][3]) for c in ("yaw3", "yaw4", "yaw5", "dtr4", "dtr5") if (sc, c, "A H+D+E") in agree))

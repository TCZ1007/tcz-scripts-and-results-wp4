#!/usr/bin/env python
"""s03 step 1 (plan §2.2): fetch the TUM RGB-D 'file_formats' page once, keep a copy, and extract the Freiburg 1 RGB
calibration row that the plan froze (K = 517.3 516.5 318.6 255.3, D = 0.2624 -0.9531 -0.0054 0.0026 1.1633, read as OpenCV
(k1, k2, p1, p2, k3)). Writes logs/data/tum_file_formats_<ts>.html and logs/data/tum_calib_evidence.json.
Exit 0 iff the page row equals the frozen constants. Public page, no personal data in the request (generic user agent).
"""
import html
import os
import re
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v2_common as V  # noqa: E402

URL = "https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats"


def rows_of(page):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
        if cells:
            out.append(cells)
    return out


def main():
    os.makedirs(V.LOGS_DATA, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    req = urllib.request.Request(URL, headers={"User-Agent": "research-data-client/1.0"})
    raw = urllib.request.urlopen(req, timeout=60).read()
    pth = os.path.join(V.LOGS_DATA, "tum_file_formats_%s.html" % ts)
    with open(pth, "wb") as f:
        f.write(raw)
    page = raw.decode("utf-8", "replace")
    rows = rows_of(page)
    header = next((r for r in rows if r and r[0] == "Camera" and "d4" in r), None)
    fr1 = [r for r in rows if r and r[0] == "Freiburg 1 RGB"]
    fr3 = [r for r in rows if r and r[0] == "Freiburg 3 RGB"]
    notes = [html.unescape(re.sub(r"<[^>]+>", "", s)).strip() for s in re.findall(r"(Note[^<]{0,40}(?:<[^>]+>)?[^<]*undistort[^<]*)", page)]
    rec = {"url": URL, "fetched": V.now_iso(), "host": V.host(), "page_file": os.path.relpath(pth, V.WS),
           "page_sha256": V.sha256_bytes(raw), "header_row": header, "fr1_rgb_rows": fr1, "fr3_rgb_rows": fr3,
           "notes_on_undistortion": sorted(set(notes)), "frozen_K": V.FR1_K, "frozen_D": V.FR1_D,
           "order_assumed": "OpenCV (k1, k2, p1, p2, k3) = page columns d0..d4 (plan §2.2, S02-6)"}
    ok = False
    if header and len(fr1) >= 1:
        vals = [float(x) for x in fr1[0][1:10]]
        rec["fr1_rgb_values"] = vals
        ok = header[1:10] == ["fx", "fy", "cx", "cy", "d0", "d1", "d2", "d3", "d4"] and \
            all(len(r) >= 10 and [float(x) for x in r[1:10]] == vals for r in fr1) and \
            tuple(vals[:4]) == V.FR1_K and tuple(vals[4:9]) == V.FR1_D
    rec["equals_frozen_constants"] = ok
    V.write_json(os.path.join(V.LOGS_DATA, "tum_calib_evidence.json"), rec)
    print("page sha256 %s; fr1 row %s; header %s; equals frozen: %s" % (rec["page_sha256"][:16], fr1[:1], header, ok))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

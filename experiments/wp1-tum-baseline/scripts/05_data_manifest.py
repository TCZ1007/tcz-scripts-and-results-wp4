#!/usr/bin/env python
"""Write data/tum/DATA_MANIFEST.json (EXPERIMENT_PLAN §4 步骤 1): per-file sha256, whole-tree digest (algorithm of the
truck manifest: sha256 over sorted 'relpath\\0file_sha256\\n'), tgz sha256/size, stream counts/time ranges, URL, download
date and the evidence for the intrinsics (URL + the original lines of the official file_formats page, fetched now).
The official site gives no checksum (plan 依据与未核实项): the sha256 values are first-download fingerprints.
Usage: python scripts/05_data_manifest.py --raw data/tum/<seq> --tgz <file> --content-length N --tar-exit 0 --out <json>
"""
import argparse
import html
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tum_lib as t  # noqa: E402


def docs_evidence():
    ev = {"url": t.FILE_FORMATS_URL, "fetched": False}
    try:
        raw = urllib.request.urlopen(t.FILE_FORMATS_URL, timeout=60).read()
        txt = raw.decode("utf-8", errors="replace")
        ev["page_sha256"] = __import__("hashlib").sha256(raw).hexdigest()
        txt = re.sub(r"<script.*?</script>|<style.*?</style>", "", txt, flags=re.S)
        txt = re.sub(r"<[^>]+>", "|", txt)
        txt = html.unescape(re.sub(r"[ \t\r\f\v]+", " ", txt))
        txt = re.sub(r"(\|\s*\n?)+", "|", txt)
        ev["fetched"] = True
        for key, pat in (("intrinsics_row_fr3_rgb", r"Freiburg 3 RGB\|535\.4[^A-Za-z]*"),
                         ("undistorted_sentence", r"Note that both the color and IR images of the Freiburg 3 sequences[^.]*\."),
                         ("depth_scale_sentence", r"The depth images are scaled by a factor of 5000.*?etc\."),
                         ("registered_sentence", r"the depth images in our datasets are reprojected into the frame of the color camera[^.]*\.")):
            m = re.search(pat, txt)
            ev[key] = m.group(0) if m else None
    except Exception as e:  # evidence is informative; the frozen values live in tum_lib.py
        ev["error"] = repr(e)
    return ev


def stream_info(path, ncols):
    rows = t.read_tum_list(path)
    ts = [r[0] for r in rows]
    return {"n": len(rows), "first_ts": rows[0][1] if rows else None, "last_ts": rows[-1][1] if rows else None,
            "duration_s": (ts[-1] - ts[0]) if rows else None, "strictly_increasing": t.strictly_increasing(ts),
            "n_fields_ok": all(len(r[2]) == ncols for r in rows)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--tgz", required=True)
    ap.add_argument("--content-length", type=int, required=True)
    ap.add_argument("--tar-exit", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("refusing to overwrite " + a.out)
    digest, files = t.tree_digest(a.raw)
    man = {
        "sequence": t.SEQ, "url": t.TGZ_URL, "download_date": time.strftime("%Y-%m-%d"),
        "tgz": {"path": a.tgz, "bytes": os.path.getsize(a.tgz), "sha256": t.sha256_file(a.tgz),
                "content_length_head": a.content_length, "frozen_expected_bytes": t.TGZ_EXPECTED_BYTES,
                "tar_list_exit": a.tar_exit},
        "files_digest_sha256": digest, "n_files": len(files),
        "digest_algorithm": "sha256 over lines 'relpath\\0file_sha256\\n' sorted by (relpath, sha), all regular files under the sequence dir",
        "streams": {"rgb": stream_info(os.path.join(a.raw, "rgb.txt"), 1), "depth": stream_info(os.path.join(a.raw, "depth.txt"), 1),
                    "groundtruth": stream_info(os.path.join(a.raw, "groundtruth.txt"), 7)},
        "n_rgb_pngs": sum(1 for r in files if r.startswith("rgb/")), "n_depth_pngs": sum(1 for r in files if r.startswith("depth/")),
        "intrinsics": {"values": dict(t.INTR), "source": "plan §3 (fr3 calibration, official file_formats page)",
                       "docs_evidence": docs_evidence()},
        "note": "The official site provides no checksums; sha256 values are first-download fingerprints (plan: 依据与未核实项).",
        "file_sha256": files,
    }
    with open(a.out, "w") as f:
        json.dump(man, f, indent=1)
    print("manifest: %d files, digest %s, rgb=%d depth=%d gt=%d, duration rgb %.3f s" % (
        len(files), digest[:16], man["streams"]["rgb"]["n"], man["streams"]["depth"]["n"], man["streams"]["groundtruth"]["n"],
        man["streams"]["rgb"]["duration_s"]))


if __name__ == "__main__":
    main()

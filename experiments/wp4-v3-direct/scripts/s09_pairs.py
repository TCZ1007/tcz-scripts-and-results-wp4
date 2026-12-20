"""s09 test depth pairs on common support (S2), CPU, the same pair lists as on val:
s06: s06_runs.pairs() (84) -> outputs/test/s06/pairs/<scene>/<minuend>__minus__<subtrahend>.json
s07: the val list outputs/s07/pairs.tsv (read only; 72) -> outputs/test/s07/pairs/<scene>/<file name>
each with  python -m robust3dgs.v3.score_v3 pair --split test  (bundle d; reads <run>/sealed_v3/test_*).

    python s09_pairs.py -> outputs/test/s09_pairs.json"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s09_common import OUT, TEST, WS, read_json, status, write_json  # noqa: E402
import s06_runs as RL6  # noqa: E402

LOG = WS / "logs" / "train" / "s09_pairs.log"


def run(ra, ba, rb, bb, out: Path) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "robust3dgs.v3.score_v3", "pair", "--run-a", str(ra), "--branch-a", ba, "--run-b", str(rb),
           "--branch-b", bb, "--split", "test", "--out", str(out)]
    with open(LOG, "a") as fh:
        fh.write("# %s\n" % " ".join(cmd))
        fh.flush()
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL).returncode
    ok = rc == 0 and out.exists()
    d = read_json(out) if ok else {}
    return {"file": str(out), "exit": rc, "pass": bool(ok and all(d.get("checks", {}).values()) and d.get("mae_b_minus_a_m") is not None),
            "n_views_used": d.get("n_views_used"), "n_views_missing": d.get("n_views_missing")}


def main() -> int:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    res = {"s06": [], "s07": []}
    for scene, ck, k, mi, su, cmp in RL6.pairs():
        o = TEST / "s06" / "pairs" / scene / ("%s__minus__%s.json" % (mi, su))
        res["s06"].append(run(OUT / scene / "runs" / su, "U", OUT / scene / "runs" / mi, "U", o))
    for row in [l.split("\t") for l in (OUT / "s07" / "pairs.tsv").read_text().splitlines() if l.strip()]:
        scene, ck, k, ra, ba, rb, bb, cmp, fn = row
        o = TEST / "s07" / "pairs" / scene / fn
        res["s07"].append(run(OUT / scene / "runs" / ra, ba, OUT / scene / "runs" / rb, bb, o))
    doc = {g: {"n": len(v), "n_pass": sum(x["pass"] for x in v), "failed": [x for x in v if not x["pass"]]} for g, v in res.items()}
    doc["pass"] = doc["s06"]["n"] == doc["s06"]["n_pass"] == 84 and doc["s07"]["n"] == doc["s07"]["n_pass"] == 72
    doc["pairs"] = res
    write_json(TEST / "s09_pairs.json", doc)
    status("PAIRS %s s06 %d/%d s07 %d/%d" % ("PASS" if doc["pass"] else "FAIL", doc["s06"]["n_pass"], doc["s06"]["n"],
                                             doc["s07"]["n_pass"], doc["s07"]["n"]))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

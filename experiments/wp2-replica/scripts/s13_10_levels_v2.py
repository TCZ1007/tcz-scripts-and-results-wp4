#!/usr/bin/env python
"""wp2-replica s13 (2026-12-07): plan revision V2 levels (refine-logs/EXPERIMENT_PLAN_V2.md §3). CPU only.
  python scripts/s13_10_levels_v2.py write     recompute the V2 §3.2 rule from the locked data/<scene>/levels.json and the
                                               frozen validation (b) results outputs/<scene>/report_val_frozen/
                                               onset_collapse.csv; gate: result == V.REPLICA_LEVELS_V2 (element-wise ==),
                                               C1-C3 (V2 §3.2); write data/<scene>/levels_v2.json + levels_v2.lock.json
                                               (read-only, refuses to overwrite)
  python scripts/s13_10_levels_v2.py check     recompute again and verify the written files (lock, values, input hashes)
Rule (V2 §3.2), per kind, with L = the 6 coarse levels (equal in both scenes), r = levels.json kinds.<kind>.source_r:
  u_scene = index(L, l_tol) + 1 for psnr_b case 'interpolated', 0 for 'first_exceeds' / 'no_crossing', else STOP;
  u = max over the two scenes; below = [round3(L[0] / r), round3(L[0] / sqrt(r))]; mids = [round3(sqrt(L[j] L[j+1]))
  for j < u]; NEW = sorted(below + mids). Checks: C1 below[0] < below[1] < L[0], every mid strictly inside its interval,
  NEW disjoint from L, no duplicates; C2 0 < level <= the kind's native ceiling (levels.json); C3 NEW[0] <= the smaller
  record-only Replica probe start (levels.json kinds.<kind>.record_only.replica_l0) of the two scenes.
The coarse levels.json / levels.lock.json are only read (their lock is verified by V.load_levels).
"""
import argparse
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402

RULE = "plan revision V2 §3.2 (refine-logs/EXPERIMENT_PLAN_V2.md; O16/O17)"


def psnr_b_rows(ws, scene):
    """{kind: psnr_b dict} of the fixed arm, primary (aligned) score from the frozen validation report"""
    p = RS.outp(ws, scene, "report_val_frozen", "onset_collapse.csv")
    out = {}
    with open(p, newline="") as f:
        for r in csv.DictReader(f):
            if r["arm"] == "fixed" and r["score_type"] == RS.PRIMARY:
                out[r["kind"]] = json.loads(r["psnr_b"])
    return out, p


def compute(ws=None):
    """-> (per-kind record, input file sha256 map); raises on STOP / C1-C3 failure"""
    Lj = {sc: V.load_levels(sc) for sc in R.SCENE_SHORT}
    inputs = {}
    for sc in R.SCENE_SHORT:
        inputs[os.path.relpath(V.P(sc, "levels.json"), V.WS)] = V.sha256_file(V.P(sc, "levels.json"))
        inputs[os.path.relpath(V.P(sc, "levels.lock.json"), V.WS)] = V.sha256_file(V.P(sc, "levels.lock.json"))
    pb = {}
    for sc in R.SCENE_SHORT:
        pb[sc], p = psnr_b_rows(ws, sc)
        inputs[os.path.relpath(p, ws or V.WS)] = V.sha256_file(p)
    kinds = {}
    for kind in V.REPLICA_KINDS:
        L = [float(x) for x in Lj[R.SCENE_SHORT[0]]["kinds"][kind]["levels"]]
        for sc in R.SCENE_SHORT[1:]:
            if [float(x) for x in Lj[sc]["kinds"][kind]["levels"]] != L:
                raise RuntimeError("coarse %s levels differ between scenes" % kind)
        if len(L) != 6 or sorted(L) != L:
            raise RuntimeError("coarse %s levels are not 6 ascending values" % kind)
        r = float(Lj[R.SCENE_SHORT[0]]["kinds"][kind]["source_r"])
        us, per = [], {}
        for sc in R.SCENE_SHORT:
            b = pb[sc].get(kind)
            if b is None:
                raise RuntimeError("STOP: no psnr_b row for %s %s" % (sc, kind))
            if b["case"] == "interpolated":
                if b.get("l_tol") is None or float(b["l_tol"]) not in L:
                    raise RuntimeError("STOP: %s %s interpolated without a coarse l_tol (%r)" % (sc, kind, b.get("l_tol")))
                u = L.index(float(b["l_tol"])) + 1
                if u > 5:
                    raise RuntimeError("STOP: %s %s interpolated with l_tol at the top level" % (sc, kind))
            elif b["case"] in ("first_exceeds", "no_crossing"):
                u = 0
            else:
                raise RuntimeError("STOP: %s %s psnr_b case %r (V2 §3.2)" % (sc, kind, b["case"]))
            us.append(u)
            per[sc] = {"case": b["case"], "l_tol": b.get("l_tol"), "crossing": b.get("crossing"), "u": u}
        u = max(us)
        below = [V.round3(L[0] / r), V.round3(L[0] / math.sqrt(r))]
        mids = [V.round3(math.sqrt(L[j] * L[j + 1])) for j in range(u)]
        new = sorted(below + mids)
        # C1
        if not (below[0] < below[1] < L[0]):
            raise RuntimeError("C1: %s below levels %s not strictly below %r" % (kind, below, L[0]))
        for j, m in enumerate(mids):
            if not (L[j] < m < L[j + 1]):
                raise RuntimeError("C1: %s midpoint %r not strictly inside (%r, %r)" % (kind, m, L[j], L[j + 1]))
        if len(set(new)) != len(new) or set(new) & set(L):
            raise RuntimeError("C1: %s new levels %s duplicate or overlap the coarse levels" % (kind, new))
        # C2
        ceil = min(float(Lj[sc]["kinds"][kind]["native_ceiling"]) for sc in R.SCENE_SHORT)
        if not all(0 < x <= ceil for x in new):
            raise RuntimeError("C2: %s new levels %s outside (0, %r]" % (kind, new, ceil))
        # C3
        l0 = {sc: float(Lj[sc]["kinds"][kind]["record_only"]["replica_l0"]) for sc in R.SCENE_SHORT}
        if not new[0] <= min(l0.values()):
            raise RuntimeError("C3: %s lowest new level %r > min probe start %r" % (kind, new[0], min(l0.values())))
        kinds[kind] = {"levels": new, "unit": Lj[R.SCENE_SHORT[0]]["kinds"][kind]["unit"], "coarse_levels": L,
                       "reused_coarse_levels": L[:u + 1], "merged_grid": sorted(set(new) | set(L)), "u": u,
                       "upper_end": L[u], "below": below, "mids": mids, "source_r": r, "psnr_b_val_fixed_aligned": per,
                       "native_ceiling": ceil, "replica_l0_record_only": l0, "c3_lowest_le_min_l0": True}
    return kinds, inputs


def gate_table(kinds):
    bad = []
    for kind in V.REPLICA_KINDS:
        got = [float(x) for x in kinds[kind]["levels"]]
        want = [float(x) for x in V.REPLICA_LEVELS_V2[kind]]
        if got != want:
            bad.append("%s: rule %s != REPLICA_LEVELS_V2 %s" % (kind, got, want))
    return bad


def cmd_write(a):
    kinds, inputs = compute(a.ws)
    bad = gate_table(kinds)
    if bad:
        raise SystemExit("REFUSED: %s" % bad)
    for sc in R.SCENE_SHORT:
        lp, kp = V.P(sc, V.LEVELS_V2_JSON), V.P(sc, V.LEVELS_V2_LOCK)
        if os.path.exists(lp) or os.path.exists(kp):
            raise SystemExit("REFUSED: %s or its lock exists" % lp)
    for sc in R.SCENE_SHORT:
        lp, kp = V.P(sc, V.LEVELS_V2_JSON), V.P(sc, V.LEVELS_V2_LOCK)
        rec = {"scene": sc, "rule": RULE, "arm": V.V2_ARM, "k": list(V.REPLICA_K_PERT), "kinds": kinds,
               "inputs_sha256": inputs, "n_new_levels": sum(len(kinds[k]["levels"]) for k in V.REPLICA_KINDS),
               "generator_sha256": V.sha256_file(os.path.abspath(__file__)), "host": V.host(), "created": V.now_iso()}
        V.write_json(lp, rec, readonly=True)
        V.write_lock(kp, [lp], extra={"inputs_sha256": inputs, "rule": RULE})
        V.load_levels_v2(sc)                                    # verifies lock + table
        print("WROTE %s (%d levels) + lock" % (os.path.relpath(lp, V.WS), rec["n_new_levels"]))


def cmd_check(a):
    kinds, inputs = compute(a.ws)
    bad = gate_table(kinds)
    for sc in R.SCENE_SHORT:
        try:
            L = V.load_levels_v2(sc)
        except Exception as e:                                  # missing file, lock mismatch, table mismatch
            bad.append("%s: %s" % (sc, e))
            continue
        if L["inputs_sha256"] != inputs:
            bad.append("%s: input files changed since levels_v2.json was written" % sc)
        for kind in V.REPLICA_KINDS:
            if [float(x) for x in L["kinds"][kind]["levels"]] != [float(x) for x in kinds[kind]["levels"]]:
                bad.append("%s %s: written levels != recomputed" % (sc, kind))
    out = {"ok": not bad, "errors": bad, "levels": {k: kinds[k]["levels"] for k in V.REPLICA_KINDS},
           "n_new_levels": sum(len(kinds[k]["levels"]) for k in V.REPLICA_KINDS), "inputs_sha256": inputs,
           "time": V.now_iso()}
    print(json.dumps(out, indent=1))
    sys.exit(0 if not bad else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("write", "check"):
        p = sub.add_parser(n)
        p.add_argument("--ws", help="workspace whose outputs/ holds the frozen val reports (default: this workspace)")
    a = ap.parse_args()
    {"write": cmd_write, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    main()

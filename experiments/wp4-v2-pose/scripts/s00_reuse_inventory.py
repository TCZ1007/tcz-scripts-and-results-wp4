#!/usr/bin/env python3
"""s00 (wp4-v2-pose): inventory of the round-1 models WP4 v2 can reuse.  Read-only, standard library, no GPU.

    python3 s00_reuse_inventory.py            -> $WS/data/reuse_inventory.tsv, $WS/data/reuse_inventory_summary.json

One row per (scene, condition, k, method).  Cells: both scenes x {clean, pose_rot L5, pose_trans L5, drift_scale L4,
drift_yaw L4, exposure L5} (plan source WP4_V2/WP4_Pose_Refinement_Experiments.md §1.1, levels from WP2's levels.json).
Methods / repeats and what they are for (column `uses`):
  so3hi_exp_linear k0, k1  exp1 (the 24 models of experiment 1) and conf_H_k1 (k1 = confirmation-stage H)
  fixed            k0, k1  exp1_fixed (fixed-camera reference of the §2.2 difference), conf_fixed_k1 (k1);
                           WP2's own runs (checkpoint through WP2's manifest lock), re-scored by WP4 round 1
  exp_linear       clean, exposure L5, k0, k1   exp1_negctl (exposure only)
  so3hi            clean, pose_rot L5, pose_trans L5, k0, k1   exp1_negctl (pose only)
  fixed, so3hi_exp_linear k2                    conf_k2 (does a k2 model exist already?)
Status: present = checkpoint there, its sha256 equals the recorded one (WP4 run_meta / WP2 manifest lock), one config.yml,
and an evaluation (val_metrics.json) there; otherwise missing (with the reason).  Nothing is trained or written outside
$WS/data and $WS/logs.
"""
import csv
import glob
import hashlib
import json
import os
import sys
import time

WS = "/home/ryan/ws/vamr/wp4v2"
R1 = "/home/ryan/ws/vamr/wp4/outputs"                 # WP4 round 1 OUT (read only)
WP2 = "/home/ryan/ws/vamr/wp2v2"                      # WP2 v2 on tool (read only)
ARCH = "/data/vamr-va/vamr/wp2v2"                     # va archive of WP2 v2 (read only)
SCENES = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
UNIT = {"pose_rot": "deg", "pose_trans": "cm", "drift_scale": "pct", "drift_yaw": "degpm", "exposure": "ev"}
PER_K = {"pose_rot", "pose_trans", "exposure"}         # random kinds: condition folder per repeat (WP2 naming)
CELLS = [("clean", 0), ("pose_rot", 5), ("pose_trans", 5), ("drift_scale", 4), ("drift_yaw", 4), ("exposure", 5)]
MAIN = "so3hi_exp_linear"


def read_json(p):
    with open(p) as fh:
        return json.load(fh)


def token(x):
    return ("%.10f" % float(x)).rstrip("0").rstrip(".").replace(".", "p")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cond_base(scene, kind, value):
    return scene + "_clean" if kind == "clean" else "%s_%s_%s%s" % (scene, kind, token(value), UNIT[kind])


def cond_dirs(scene, kind, base, k):
    name = "%s_k%d" % (base, k) if kind in PER_K else base
    out = {}
    for tag, root in (("tool", WP2), ("archive", ARCH)):
        d = os.path.join(root, "data", SCENES[scene], "conditions", name)
        out[tag] = d if os.path.exists(os.path.join(d, "transforms.json")) else ""
    return name, out


def main():
    t0 = time.time()
    lock = {r["run_id"]: r for r in read_json(os.path.join(WP2, "outputs", "manifest.lock.json"))["runs"]}
    rows = []
    want = []                                         # (scene, kind, level, value, method, k, uses)
    for sc in SCENES:
        L = read_json(os.path.join(WP2, "data", SCENES[sc], "levels.json"))["kinds"]
        for kind, lv in CELLS:
            val = "" if kind == "clean" else L[kind]["levels"][lv - 1]
            for k in (0, 1):
                want.append((sc, kind, lv, val, MAIN, k, "exp1" + (";conf_H_k1" if k == 1 else "")))
                want.append((sc, kind, lv, val, "fixed", k, "exp1_fixed" + (";conf_fixed_k1" if k == 1 else "")))
                if kind in ("clean", "exposure"):
                    want.append((sc, kind, lv, val, "exp_linear", k, "exp1_negctl"))
                if kind in ("clean", "pose_rot", "pose_trans"):
                    want.append((sc, kind, lv, val, "so3hi", k, "exp1_negctl"))
            for m in ("fixed", MAIN):
                want.append((sc, kind, lv, val, m, 2, "conf_k2"))
    for sc, kind, lv, val, m, k, uses in want:
        base = cond_base(sc, kind, val)
        rid = "%s_k%d_%s" % (base, k, m)
        cname, cd = cond_dirs(sc, kind, base, k)
        r = {"scene": sc, "kind": kind, "level": lv, "value": val, "cond_base": base, "k": k, "method": m, "uses": uses,
             "run_id": rid, "cond_dir_name": cname, "cond_on_tool_wp2v2": "yes" if cd["tool"] else "no",
             "cond_in_va_archive": "yes" if cd["archive"] else "no"}
        reasons = []
        if m == "fixed":                                # WP2's own run, through WP2's manifest lock
            e = lock.get(rid)
            if not e or e.get("status") != "ok":
                run_dir, want_sha, src = "", None, "wp2 (not in lock)"
                reasons.append("no ok entry in WP2 manifest lock")
            else:
                root = {"tool": WP2, "va": ARCH}.get(e.get("host"))
                run_dir = os.path.join(root, "outputs", sc, "runs", rid, "a%d" % int(e["attempt"])) if root else ""
                want_sha, src = e.get("slim_sha256"), "wp2_%s" % ("tool" if e.get("host") == "tool" else "va_archive")
            ev = os.path.join(R1, "wp2_rescore", sc, rid, "eval", "val_metrics.json")
        else:
            run_dir = os.path.join(R1, sc, "runs", rid)
            src = "wp4_round1"
            meta = os.path.join(run_dir, "run_meta.json")
            want_sha = read_json(meta).get("slim", {}).get("slim_sha256") if os.path.exists(meta) else None
            if run_dir and not os.path.exists(meta):
                reasons.append("no run_meta.json")
            ev = os.path.join(run_dir, "eval", "val_metrics.json")
        ck = os.path.join(run_dir, "slim.ckpt") if run_dir else ""
        cfg = sorted(glob.glob(os.path.join(run_dir, "ns", "*", "*", "run", "config.yml"))) if run_dir else []
        r.update(source=src, run_dir=run_dir, slim_ckpt=ck if ck and os.path.exists(ck) else "")
        if not r["slim_ckpt"]:
            reasons.append("no slim.ckpt")
            r["slim_sha256_ok"] = ""
        else:
            got = sha256(ck)
            r["slim_sha256_ok"] = "yes" if want_sha and got == want_sha else ("no_record" if not want_sha else "MISMATCH")
            if r["slim_sha256_ok"] != "yes":
                reasons.append("slim sha256 " + r["slim_sha256_ok"])
        r["config_yml"] = cfg[0] if len(cfg) == 1 else ""
        if len(cfg) != 1 and run_dir:
            reasons.append("%d config.yml" % len(cfg))
        if os.path.exists(ev):
            m_ = read_json(ev)
            r["eval_val_metrics"] = ev
            r["score_types"] = ",".join(sorted(m_.get("score_types", {})))
            r["aligned_is_unaligned"] = m_.get("aligned_is_unaligned")
        else:
            r["eval_val_metrics"], r["score_types"], r["aligned_is_unaligned"] = "", "", ""
            reasons.append("no val_metrics.json")
        r["status"] = "present" if not reasons else "missing"
        r["note"] = "; ".join(reasons)
        rows.append(r)
    os.makedirs(os.path.join(WS, "data"), exist_ok=True)
    out = os.path.join(WS, "data", "reuse_inventory.tsv")
    fields = ["uses", "scene", "kind", "level", "value", "cond_base", "k", "method", "status", "note", "source", "run_id",
              "run_dir", "slim_ckpt", "slim_sha256_ok", "config_yml", "eval_val_metrics", "score_types", "aligned_is_unaligned",
              "cond_dir_name", "cond_on_tool_wp2v2", "cond_in_va_archive"]
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fields, delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    summ = {"written": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "wall_s": round(time.time() - t0, 1), "rows": len(rows), "by_use": {}}
    for r in rows:
        for u in r["uses"].split(";"):
            d = summ["by_use"].setdefault(u, {"present": 0, "missing": 0})
            d[r["status"]] += 1
    summ["missing"] = [(r["run_id"], r["note"]) for r in rows if r["status"] != "present"]
    summ["k2_conditions_missing"] = sorted({r["cond_dir_name"] for r in rows if r["k"] == 2 and r["cond_on_tool_wp2v2"] == "no"
                                            and r["cond_in_va_archive"] == "no"})
    with open(os.path.join(WS, "data", "reuse_inventory_summary.json"), "w") as fh:
        json.dump(summ, fh, indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k != "missing"}, indent=1))
    print("missing: %d" % len(summ["missing"]))
    for x in summ["missing"]:
        print("  %s: %s" % x)
    return 0


if __name__ == "__main__":
    sys.exit(main())

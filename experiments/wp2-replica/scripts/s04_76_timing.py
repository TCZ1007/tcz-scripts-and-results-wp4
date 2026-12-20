#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2: the 2 va timing runs on room0, the frozen projection of plan §10
P = (106 t_fixed + 58 t_so3) / 2 / 3600 h with the 50 h budget gate (O6, P2-2), the footprint sample = room0's largest
selftest image conditions; EXPERIMENT_PLAN §10, §11 s04). t_fixed, t_so3 (projection only) = wall time from the start
of the train stage to the end of the eval stage (the evaluation record is written inside eval; C5), from stages.tsv
start/end stamps; per_run_s (queue estimate, unchanged v2 meaning) stays the sum of all stage wall times.
  python scripts/s04_76_timing.py [--condition-sample DIR ...]          -> docs/timing.json
The v2 text below (three runs incl. tool, fr1 conditions, 438 runs, 34 h cut gate) does not apply. Original docstring:
WP2 v2 s05 timing, footprint and budget (EXPERIMENT_PLAN §8.4, §9, §10 s05; s04, 2026-12-02). CPU only, run on va after
the tool timing run's records were pushed (s04_72_push_results.sh).
  python scripts/s04_76_timing.py [--condition-sample DIR ...]
Reads the three timing runs (fr1_clean_k0_{fixed,so3}__timing_va, fr1_clean_k0_fixed__timing_tool): stage wall times,
TB 'Train Total (time)', VRAM peaks, JIT records per slot; per-run disk footprint = run dir + log dir (measured) + the
largest given condition directory (default: the fr1 blur and noise ceiling conditions of the s05 determinism set, data/fr1_desk/selftest_xhost/, the largest kinds);
projects the plan §9 run count (438) on 3 slots and on va only, and states whether the cut gate (> 34 h) is reached.
-> docs/timing.json (per_run_s used by assign_queue, footprint_gb_per_run used by the start gate).
"""
import argparse
import glob
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_runs as R  # noqa: E402

N_FIXED, N_SO3 = 106, 58           # plan §10: 164 runs (106 fixed, 58 so3)
BUDGET_GATE_H = 50.0               # plan §10 (O6): P > 50 h -> conditional user gate 3 after s04, before s05


def du(path):
    n = 0
    for dp, dns, fns in R.walk_unsealed(path):              # sizes only, and never of sealed/ (plan §6.8)
        for f in fns:
            p = os.path.join(dp, f)
            if not os.path.islink(p):
                n += os.path.getsize(p)
    return n


def stage_interval(rid, tr, ev):
    """C5: train.start <= train.end <= eval.start <= eval.end, all finite and > 0 -> eval.end - train.start (s)"""
    try:
        ts = [float(tr["start"]), float(tr["end"]), float(ev["start"]), float(ev["end"])]
    except (KeyError, TypeError, ValueError):
        raise SystemExit("timing run %s: stage stamps missing: train %s eval %s" % (rid, tr, ev))
    if not all(math.isfinite(t) and t > 0 for t in ts) or ts != sorted(ts) or ts[3] - ts[0] <= 0:
        raise SystemExit("timing run %s: bad stage stamps train %s eval %s" % (rid, tr, ev))
    return ts[3] - ts[0]


def run_info(rid):
    spec = R.parse_run_id(rid)
    att = max(R.attempts(spec)) if R.attempts(spec) else None
    if att is None:
        raise SystemExit("missing timing run %s" % rid)
    rd = R.run_dir(spec, att)
    st = V.read_json(os.path.join(rd, "status.json"))
    meta = V.read_json(os.path.join(rd, "run_meta.json"))
    post = meta.get("post") or {}
    stages = post.get("stages") or {}
    total = sum(v["wall_s"] for v in stages.values())
    tr, ev = stages.get("train"), stages.get("eval")
    if not tr or not ev or tr.get("exit") != 0 or ev.get("exit") != 0:
        raise SystemExit("timing run %s: train/eval stage missing or failed: %s" % (rid, {"train": tr, "eval": ev}))
    t_plan = stage_interval(rid, tr, ev)
    return {"t_train_start_to_eval_end_s": round(t_plan, 1), "run_id": rid, "attempt": att, "ok": st.get("ok"), "host": meta.get("host_key"), "slot": meta.get("slot"),
            "stage_wall_s": {k: v["wall_s"] for k, v in stages.items()}, "total_wall_s": round(total, 1),
            "tb_train_total_s": post.get("tb_train_total_s"), "vram_peak_MiB": (post.get("vram") or {}).get("peak_MiB"),
            "n_gaussians": post.get("n_gaussians"), "run_dir_bytes": du(rd), "log_dir_bytes": du(R.log_dir(spec, att))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--condition-sample", action="append")
    a = ap.parse_args()
    runs = {k: run_info(R.make_run_id("room0", [], 0, arm, "timing_va")) for k, arm in (("va_fixed", "fixed"), ("va_so3", "so3"))}
    if not all(r["ok"] for r in runs.values()):
        raise SystemExit("a timing run failed: %s" % {k: r["ok"] for k, r in runs.items()})
    g = os.path.join(V.scene_dir("room0"), "selftest_levels_k0")
    conds = a.condition_sample or sorted(glob.glob(os.path.join(g, "room0_blur_*")) + glob.glob(os.path.join(g, "room0_exposure_*")))
    if not conds or not all(os.path.isdir(c) for c in conds):
        raise SystemExit("REFUSED: condition samples for the footprint missing: %s" % conds)
    cond_bytes = max(du(c) for c in conds)
    run_bytes = max(r["run_dir_bytes"] + r["log_dir_bytes"] for r in runs.values())
    fp_gb = (run_bytes + cond_bytes) / 1e9
    per = {"va": {"fixed": runs["va_fixed"]["total_wall_s"], "so3": runs["va_so3"]["total_wall_s"]}}
    t_fixed = runs["va_fixed"]["t_train_start_to_eval_end_s"]
    t_so3 = runs["va_so3"]["t_train_start_to_eval_end_s"]
    P = (N_FIXED * t_fixed + N_SO3 * t_so3) / 2.0 / 3600.0
    jit = {s_: V.read_json(R.jit_record(s_)) for s_ in R.SLOT_ORDER if os.path.exists(R.jit_record(s_))}
    out = {"runs": runs, "per_run_s": per, "per_run_note": "total stage wall time (pre+train+slim+eval+drop+post) of the "
           "va timing runs (room0 clean seed 0, 30k steps)",
           "footprint_gb_per_run": round(fp_gb, 3), "footprint_parts_bytes": {"run_and_logs_max": run_bytes,
                                                                              "largest_condition": cond_bytes,
                                                                              "conditions_measured": conds},
           "jit_compile_s": {s_: j.get("cold_compile_wall_s") for s_, j in jit.items()},
           "projection": {"formula": "P = (106 t_fixed + 58 t_so3) / 2 / 3600 h (plan §10, frozen)", "n_fixed": N_FIXED,
                          "n_so3": N_SO3, "t_fixed_s": t_fixed, "t_so3_s": t_so3,
                          "t_definition": "train stage start -> eval stage end (stages.tsv), plan §10",
                          "P_h": round(P, 3), "budget_gate_h": BUDGET_GATE_H, "budget_gate_reached": bool(P > BUDGET_GATE_H),
                          "consequence": "P > 50 h: s05 does not start; user gate 3 (plan §10, §11 s04)"},
           "created": V.now_iso(), "host": V.host()}
    p = os.path.join(V.WS, "docs", "timing.json")
    V.write_json(p, out)
    print("per run s: %s; footprint %.2f GB; P = %.2f h; budget gate (> %g h) reached: %s"
          % (per, fp_gb, P, BUDGET_GATE_H, out["projection"]["budget_gate_reached"]))


if __name__ == "__main__":
    main()

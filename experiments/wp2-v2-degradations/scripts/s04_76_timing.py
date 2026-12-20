#!/usr/bin/env python
"""WP2 v2 s05 timing, footprint and budget (EXPERIMENT_PLAN §8.4, §9, §10 s05; s04, 2026-12-02). CPU only, run on va after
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
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_runs as R  # noqa: E402

N_RUNS_PLAN = 438                 # plan §9 upper bound (342 without densify)
N_RUNS_VA_ONLY = 428
CUT_GATE_H = 34.0                 # plan §9


def du(path):
    n = 0
    for dp, dns, fns in R.walk_unsealed(path):              # sizes only, and never of sealed/ (plan §6.8)
        for f in fns:
            p = os.path.join(dp, f)
            if not os.path.islink(p):
                n += os.path.getsize(p)
    return n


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
    return {"run_id": rid, "attempt": att, "ok": st.get("ok"), "host": meta.get("host_key"), "slot": meta.get("slot"),
            "stage_wall_s": {k: v["wall_s"] for k, v in stages.items()}, "total_wall_s": round(total, 1),
            "tb_train_total_s": post.get("tb_train_total_s"), "vram_peak_MiB": (post.get("vram") or {}).get("peak_MiB"),
            "n_gaussians": post.get("n_gaussians"), "run_dir_bytes": du(rd), "log_dir_bytes": du(R.log_dir(spec, att))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--condition-sample", action="append")
    a = ap.parse_args()
    runs = {k: run_info(R.make_run_id("fr1", [], 0, arm, role)) for k, arm, role in
            (("va_fixed", "fixed", "timing_va"), ("va_so3", "so3", "timing_va"), ("tool_fixed", "fixed", "timing_tool"))}
    if not all(r["ok"] for r in runs.values()):
        raise SystemExit("a timing run failed: %s" % {k: r["ok"] for k, r in runs.items()})
    conds = a.condition_sample or sorted(glob.glob(os.path.join(V.scene_dir("fr1"), "selftest_xhost", "fr1_blur_0p032s")) +
                                         glob.glob(os.path.join(V.scene_dir("fr1"), "selftest_xhost", "fr1_noise_127dn_k0")))
    if not conds or not all(os.path.isdir(c) for c in conds):
        raise SystemExit("REFUSED: condition samples for the footprint missing: %s" % conds)
    cond_bytes = max(du(c) for c in conds)
    run_bytes = max(r["run_dir_bytes"] + r["log_dir_bytes"] for r in runs.values())
    fp_gb = (run_bytes + cond_bytes) / 1e9
    per = {"va": {"fixed": runs["va_fixed"]["total_wall_s"], "so3": runs["va_so3"]["total_wall_s"]},
           "tool": {"fixed": runs["tool_fixed"]["total_wall_s"], "so3": runs["tool_fixed"]["total_wall_s"]}}
    va_rate = 2 * 3600.0 / ((per["va"]["fixed"] + per["va"]["so3"]) / 2)
    tool_rate = 3600.0 / per["tool"]["fixed"]
    h3 = N_RUNS_PLAN / (va_rate + tool_rate)
    hva = N_RUNS_VA_ONLY / va_rate
    jit = {s: V.read_json(R.jit_record(s)) for s in R.SLOT_ORDER if os.path.exists(R.jit_record(s))}
    out = {"runs": runs, "per_run_s": per, "per_run_note": "total stage wall time (pre+train+slim+eval+drop+post) of the "
           "timing runs; tool so3 = tool fixed (tool runs no so3 run, plan §8.1)",
           "footprint_gb_per_run": round(fp_gb, 3), "footprint_parts_bytes": {"run_and_logs_max": run_bytes,
                                                                              "largest_condition": cond_bytes,
                                                                              "conditions_measured": conds},
           "jit_compile_s": {s: j.get("cold_compile_wall_s") for s, j in jit.items()},
           "projection": {"runs_plan": N_RUNS_PLAN, "throughput_runs_per_h_3slots": round(va_rate + tool_rate, 2),
                          "idealized_h_3slots": round(h3, 2), "runs_va_only": N_RUNS_VA_ONLY, "idealized_h_va_only": round(hva, 2),
                          "cut_gate_h": CUT_GATE_H, "cut_gate_reached": bool(h3 > CUT_GATE_H)},
           "created": V.now_iso(), "host": V.host()}
    p = os.path.join(V.WS, "docs", "timing.json")
    V.write_json(p, out)
    print("per run s: %s; footprint %.2f GB; 438 runs ~ %.1f h on 3 slots (va only %.1f h); cut gate (> %g h) reached: %s"
          % (per, fp_gb, h3, hva, CUT_GATE_H, out["projection"]["cut_gate_reached"]))


if __name__ == "__main__":
    main()

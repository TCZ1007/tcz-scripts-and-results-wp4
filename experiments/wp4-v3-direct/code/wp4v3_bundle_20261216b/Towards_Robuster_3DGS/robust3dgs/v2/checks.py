"""Pass checks on v2 run records (plan §3.2 E2-4, §4.1 K1, K2, K3, R0).  No GPU.

    python -m robust3dgs.v2.checks lrlog  --run-dir <v2 run>              closed-form lr check of lr_log.tsv
    python -m robust3dgs.v2.checks k1     --run-dir <v2 smoke run>        exit 0, finite losses, lr log, DOF, E, exports, snapshots
    python -m robust3dgs.v2.checks k2     --a <v2 H smoke> --b <round-1 H smoke> --rerun <v2 H rerun smoke>
    python -m robust3dgs.v2.checks k3     --a <v2 HE lambda0 smoke> --b <v2 H smoke> --rerun <v2 H rerun smoke>
    python -m robust3dgs.v2.checks r0     --new <eval_v2 dir of R0> --ref <eval_v2 dir of RS> [--tol-db 0.20]
Each prints PASS / FAIL lines and a JSON verdict (``--json`` to write it); exit 0 = pass.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import sys
from typing import Dict, List

import numpy as np

from robust3dgs.v2 import schedule as S

REL_TOL = 1e-6
ZERO_TOL = 1e-15


def read_tsv(path) -> List[Dict[str, str]]:
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def run_strategy(meta: Dict):
    """(strategy H/L/S/D or None, dof) of a v2 run from its resolved flags."""
    f = meta["resolved_flags"]
    if not f.get("pose_split"):
        return None, None
    rot, trans = f.get("pose_rot_lr"), f.get("pose_trans_lr")
    rot = 1e-3 if rot is None else float(rot)
    trans = 1e-3 if trans is None else float(trans)
    for k, (r, t, d) in S.STRATEGIES.items():
        if bool(f.get("pose_damp")) == d and (f["pose_dof"] == "trans" or math.isclose(r, rot)) and \
                (f["pose_dof"] == "rot" or math.isclose(t, trans)):
            return k, f["pose_dof"]
    raise ValueError("no strategy matches %s" % f)


def lrlog(run_dir: str) -> Dict:
    meta = json.load(open(os.path.join(run_dir, "run_meta.json")))
    rows = read_tsv(os.path.join(run_dir, "v2rec", "lr_log.tsv"))
    strat, dof = run_strategy(meta)
    out = {"run": os.path.basename(run_dir), "strategy": strat, "dof": dof, "rows": len(rows), "problems": []}
    if strat is None:
        out["note"] = "no pose groups (fixed or round-1 layout): exposure only"
    max_iters = int(meta["max_iters"])
    progress = max_iters if meta["resolved_flags"].get("pose_damp") else S.TOTAL_STEPS
    want_steps = set(S.lr_log_steps(max_iters, int(meta["lr_log_every"])))
    got_steps = {int(r["step"]) for r in rows}
    if want_steps - got_steps:
        out["problems"].append("missing steps %s" % sorted(want_steps - got_steps)[:10])
    groups = [g for g in rows[0] if g != "step"] if rows else []
    pose_groups = [g for g in groups if g.startswith("camera_opt")]
    if strat is not None:
        want_groups = sorted(S.expected_lrs(0, strat, dof))
        if sorted(g for g in groups if g in ("camera_opt_rot", "camera_opt_trans", "camera_opt", "exposure")) != want_groups:
            out["problems"].append("groups %s, expected %s" % (groups, want_groups))
    if dof in ("rot", "trans") and len(pose_groups) != 1:
        out["problems"].append("DOF run with %d pose groups" % len(pose_groups))
    worst = 0.0
    for r in rows:
        st = int(r["step"])
        exp = S.expected_lrs(st, strat, dof, progress) if strat else {"exposure": S.exposure_lr(st)}
        for g, e in exp.items():
            if g not in r:
                continue
            v = float(r[g])
            if e == 0.0:
                if abs(v) > ZERO_TOL:
                    out["problems"].append("step %d %s = %r, expected exactly 0" % (st, g, v))
            else:
                rel = abs(v - e) / e
                worst = max(worst, rel)
                if rel > REL_TOL:
                    out["problems"].append("step %d %s = %r, closed form %r (rel %.2e)" % (st, g, v, e, rel))
        if strat == "S" and st >= 1:
            ratio = float(r["camera_opt_rot"]) / float(r["camera_opt_trans"])
            if abs(ratio - 10.0) > 10.0 * REL_TOL:
                out["problems"].append("step %d S ratio rot/trans = %r" % (st, ratio))
        if strat == "D" and st >= 1:
            for g in pose_groups:
                lr0 = S.STRATEGIES["D"][0 if g.endswith("rot") else 1]
                hval = S.pose_lr(st, lr0, False)
                m = float(r[g]) / hval
                want = S.damp_multiplier(st / float(progress))
                if abs(m - want) > REL_TOL * max(want, 1e-12):
                    out["problems"].append("step %d %s / H = %r, m_D = %r" % (st, g, m, want))
    out["worst_rel"] = worst
    out["pass"] = not out["problems"]
    return out


def finite_losses(run_dir: str) -> Dict:
    rows = read_tsv(os.path.join(run_dir, "v2rec", "loss_log.tsv"))
    bad = [(r["step"], k, v) for r in rows for k, v in r.items() if k != "step" and v != "" and not np.isfinite(float(v))]
    return {"rows": len(rows), "nonfinite": bad[:10], "pass": bool(rows) and not bad}


def k1(run_dir: str) -> Dict:
    meta = json.load(open(os.path.join(run_dir, "run_meta.json")))
    rec = os.path.join(run_dir, "v2rec")
    res = {"run": os.path.basename(run_dir), "exit": meta.get("train_exit"), "record_problems": meta.get("record_problems")}
    res["exit_ok"] = meta.get("train_exit") == 0 and not meta.get("record_problems") and "slim" in meta
    res["losses"] = finite_losses(run_dir)
    res["lr"] = lrlog(run_dir)
    fs = json.load(open(os.path.join(rec, "final_state.json")))
    res["train_camera_check"] = fs["train_camera_check"]["pass"]
    f = meta["resolved_flags"]
    good = res["exit_ok"] and res["losses"]["pass"] and res["lr"]["pass"] and res["train_camera_check"]
    if f.get("pose_split") and f.get("pose_dof") in ("rot", "trans"):
        last = np.load(os.path.join(rec, "cameras", "step-%06d.npz" % int(meta["max_iters"])))
        closed = last["pose_trans"] if f["pose_dof"] == "rot" else last["pose_rot"]
        groups = [g for g in fs["adam_steps"] if g.startswith("camera_opt")]
        res["dof"] = {"closed_max_abs": float(np.abs(closed).max()), "pose_groups": groups}
        good = good and res["dof"]["closed_max_abs"] == 0.0 and len(groups) == 1
    if f.get("epipolar"):
        st = fs.get("epipolar") or {}
        res["epipolar"] = {k: st.get(k) for k in ("calls", "steps_with_term", "no_partner", "skipped_pairs", "skipped_points")}
        good = good and (st.get("calls") or 0) >= 1 and os.path.exists(os.path.join(rec, "epi_log.tsv"))
    exports = sorted(glob.glob(os.path.join(rec, "cameras", "step-*.npz")))
    res["exports"] = [os.path.basename(x) for x in exports]
    good = good and res["exports"] == ["step-%06d.npz" % n for n in S.export_points(int(meta["max_iters"]))]
    if meta.get("curve"):
        snaps = sorted(glob.glob(os.path.join(rec, "snapshots", "step-*.ckpt")))
        res["snapshots"] = [os.path.basename(x) for x in snaps]
        good = good and res["snapshots"] == ["step-%06d.ckpt" % n for n in S.snapshot_points(int(meta["max_iters"]))]
    res["pass"] = bool(good)
    return res


# ------------------------------------------------------------------------ K2 / K3: code-path equivalence on smokes
TB_GLOB = os.path.join("ns", "*", "*", "run", "events.out.tfevents.*")            # read by tb_scalars
CKPT_GLOB = os.path.join("ns", "*", "*", "run", "nerfstudio_models", "step-*.ckpt")  # read by full_ckpt (last one)


def k23_input_files(run_dir: str) -> List[str]:
    """Every file K2/K3 read from one smoke run: run_meta.json (max_iters_of), the full checkpoints (full_ckpt) and the
    TensorBoard event files (tb_scalars).  Used to bind a hand-written K2/K3 acceptance to these exact inputs (plan §4.1
    revision V1); raises if one of the three kinds is missing."""
    meta = os.path.join(run_dir, "run_meta.json")
    cks = sorted(glob.glob(os.path.join(run_dir, CKPT_GLOB)))
    tbs = sorted(glob.glob(os.path.join(run_dir, TB_GLOB)))
    if not (os.path.isfile(meta) and cks and tbs):
        raise FileNotFoundError("%s: K2/K3 inputs incomplete (run_meta %s, ckpts %d, event files %d)"
                                % (run_dir, os.path.isfile(meta), len(cks), len(tbs)))
    return [meta] + cks + tbs


def tb_scalars(run_dir: str) -> Dict[str, Dict[int, float]]:
    """TensorBoard scalars of a run (Nerfstudio writes learning_rate/<group> and Train Loss)."""
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

    files = glob.glob(os.path.join(run_dir, TB_GLOB))
    out: Dict[str, Dict[int, float]] = {}
    for f in files:
        ea = EventAccumulator(f, size_guidance={"scalars": 0})
        ea.Reload()
        for tag in ea.Tags()["scalars"]:
            out.setdefault(tag, {}).update({e.step: float(e.value) for e in ea.Scalars(tag)})
    return out


def full_ckpt(run_dir: str):
    import torch

    cks = sorted(glob.glob(os.path.join(run_dir, CKPT_GLOB)))
    if not cks:
        raise SystemExit("%s: no full checkpoint (smokes need --keep-full)" % run_dir)
    try:
        return torch.load(cks[-1], map_location="cpu", weights_only=False)
    except TypeError:
        return torch.load(cks[-1], map_location="cpu")


def pose_tr(st) -> np.ndarray:
    """[N,6] = [t, r] pose parameters of a checkpoint, split (v2) or single-group (round 1) layout."""
    p = st["pipeline"]
    key = "_model.camera_optimizer."
    if key + "pose_adjustment" in p:
        return p[key + "pose_adjustment"].double().numpy()
    return np.concatenate([p[key + "pose_trans"].double().numpy(), p[key + "pose_rot"].double().numpy()], 1)


def pose_lr_trace(tb: Dict[str, Dict[int, float]]) -> Dict[int, List[float]]:
    """per step the lr values of the pose groups (one value per pose parameter column block [t, r])."""
    if "learning_rate/camera_opt" in tb:
        return {s: [v, v] for s, v in tb["learning_rate/camera_opt"].items()}
    tr, ro = tb.get("learning_rate/camera_opt_trans", {}), tb.get("learning_rate/camera_opt_rot", {})
    return {s: [tr[s], ro[s]] for s in tr if s in ro}


def lr_trace_complete(la: Dict[int, List[float]], lb: Dict[int, List[float]], n_iter: int) -> bool:
    """K2/K3: both pose-lr traces hold every step 0 … n_iter-1 (nerfstudio logs learning_rate/<group> at every
    scheduler step), each with a [t, r] pair -- a comparison on a partial intersection does not count."""
    full = set(range(n_iter))
    return n_iter > 0 and set(la) == full and set(lb) == full and all(len(la[x]) == len(lb[x]) == 2 for x in full)


def max_iters_of(run_dir: str) -> int:
    """run length of a smoke (v2 or round-1 run_meta.json)."""
    m = json.load(open(os.path.join(run_dir, "run_meta.json")))
    n = m.get("max_iters") or (m.get("slim") or {}).get("step", -1) + 1
    if not n or n <= 0:
        raise SystemExit("%s: run length unknown" % run_dir)
    return int(n)


def adam_steps(st) -> Dict[str, int]:
    out = {}
    for name, sd in (st.get("optimizers") or {}).items():
        steps = [int(float(v["step"])) for v in sd.get("state", {}).values() if "step" in v]
        out[name] = steps
    return out


def distance(sa, sb, tba, tbb) -> Dict:
    pa, pb = pose_tr(sa), pose_tr(sb)
    la, lb = tba.get("Train Loss", {}), tbb.get("Train Loss", {})
    common = sorted(set(la) & set(lb))
    last = common[-1] if common else None
    dl = abs(la[last] - lb[last]) if last is not None else float("nan")
    return {"pose_max_abs": float(np.abs(pa - pb).max()), "loss_step": last, "loss_abs": dl,
            "d": max(float(np.abs(pa - pb).max()), dl)}


def k2(a_dir: str, b_dir: str, rerun_dir: str, label: str) -> Dict:
    sa, sb, sr = full_ckpt(a_dir), full_ckpt(b_dir), full_ckpt(rerun_dir)
    ta, tb_, tr = tb_scalars(a_dir), tb_scalars(b_dir), tb_scalars(rerun_dir)
    d_ab = distance(sa, sb, ta, tb_)
    d_ar = distance(sa, sr, ta, tr)
    tol = max(3.0 * d_ar["d"], 1e-6)
    la, lb = pose_lr_trace(ta), pose_lr_trace(tb_)
    steps = sorted(set(la) & set(lb))
    n_iter = max_iters_of(a_dir)
    trace_complete = lr_trace_complete(la, lb, n_iter)
    rel = max((abs(x - y) / max(abs(y), 1e-300) for s in steps for x, y in zip(la[s], lb[s]) if y != 0 or x != 0), default=0.0)
    ea = {k: v for k, v in adam_steps(sa).items() if k.startswith("camera_opt") or k == "exposure"}
    eb = {k: v for k, v in adam_steps(sb).items() if k.startswith("camera_opt") or k == "exposure"}
    pose_steps_a = sorted({x for k, v in ea.items() if k.startswith("camera_opt") for x in v})
    pose_steps_b = sorted({x for k, v in eb.items() if k.startswith("camera_opt") for x in v})
    res = {"check": label, "a": a_dir, "b": b_dir, "rerun": rerun_dir, "d_ab": d_ab, "d_a_rerun": d_ar, "tolerance": tol,
           "lr_trace_steps": len(steps), "lr_trace_expected_steps": n_iter, "lr_trace_complete": trace_complete,
           "lr_trace_max_rel": rel, "adam_a": ea, "adam_b": eb,
           "adam_pose_equal": pose_steps_a == pose_steps_b and ea.get("exposure") == eb.get("exposure")}
    res["pass"] = d_ab["d"] <= tol and rel <= 1e-9 and trace_complete and res["adam_pose_equal"]
    return res


def r0(new_dir: str, ref_dir: str, tol_db: float) -> Dict:
    a = json.load(open(os.path.join(new_dir, "val_summary.json")))
    b = json.load(open(os.path.join(ref_dir, "val_summary.json")))
    d = {"P11_db": a["P11"]["psnr"] - b["P11"]["psnr"], "ATE_cm": a["trajectory"]["ate_cm"] - b["trajectory"]["ate_cm"],
         "coverage_pp": 100.0 * (a["coverage_P00"] - b["coverage_P00"])}
    return {"diff": d, "tolerance": {"P11_db": tol_db, "ATE_cm": 0.2, "coverage_pp": 1.0},
            "pass": abs(d["P11_db"]) <= tol_db and abs(d["ATE_cm"]) <= 0.2 and abs(d["coverage_pp"]) <= 1.0}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("lrlog", "k1"):
        p = sp.add_parser(name)
        p.add_argument("--run-dir", required=True)
        p.add_argument("--json")
    for name in ("k2", "k3"):
        p = sp.add_parser(name)
        p.add_argument("--a", required=True)
        p.add_argument("--b", required=True)
        p.add_argument("--rerun", required=True)
        p.add_argument("--json")
    p = sp.add_parser("r0")
    p.add_argument("--new", required=True)
    p.add_argument("--ref", required=True)
    p.add_argument("--tol-db", type=float, default=0.20)
    p.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd == "lrlog":
        res = lrlog(a.run_dir)
    elif a.cmd == "k1":
        res = k1(a.run_dir)
    elif a.cmd in ("k2", "k3"):
        res = k2(a.a, a.b, a.rerun, a.cmd.upper())
    else:
        res = r0(a.new, a.ref, a.tol_db)
    txt = json.dumps(res, indent=1, default=str)
    if a.json:
        with open(a.json, "w") as fh:
            fh.write(txt)
    print(txt)
    print("%s %s" % ("PASS" if res["pass"] else "FAIL", a.cmd))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

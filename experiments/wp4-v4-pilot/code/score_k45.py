#!/usr/bin/env python3
"""Interim scoring of the k4/k5 runs under FROZEN_RULES_v4_pose.md section 11 (frozen 2026-12-21 before any k4/k5 score
was seen).  Validation views only (test is never rendered here).  Run through code/score_k45.sh (bundle e's environment).

    python score_k45.py score     score every trained, not yet scored k4/k5 run (val, N + extra exposure scores), serial
    python score_k45.py table     interim tables (2 seeds, no verdicts) -> outputs/formal/interim_k45.{json,md}

Arms: X (plain), B3 (b3_plain where B3's Y differs from X; elsewhere B3 = X), Robust (robust_plain; on Clean per
section 12), Frozen (frozen),
E1 (e1_plain where trained), E1-dz (post-hoc variant: X's run where E1's |omega| < 0.5 deg, else E1's run; no training),
B3s (section 16, post-hoc: b3s_plain where B3s's Y differs from X; elsewhere B3s = X),
B3h (section 17, post-hoc: B3's run where B3s's jitter test found jitter in rotation only, else B3s's run; no training);
role dtrans = drift_trans (section 18.5, post-hoc): X, E1 / E1-dz (e1 solve) and E1t (e1t solve, C1g) where packaged.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

SCENES = ("fr1", "fr3")
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
KS = (4, 5)
JITTER = ("rot", "trans", "mixed")
OTHER = ("clean", "exposure", "scale", "yaw", "blur")
LEVEL = {"fr1": {"rot": "7p34deg", "trans": "7p46cm", "ex": "1p27ev", "sc": "1p62pct"},
         "fr3": {"rot": "4p44deg", "trans": "12p6cm", "ex": "1p19ev", "sc": "1p15pct"}}
DZ_DEG = 0.5                                   # E1-dz threshold (section 11.1)
DTRANS_LV = {"fr1": "1p98cm", "fr3": "3p25cm"}  # section 18.1 calibration

PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
FORMAL = OUT / "formal"
LOGS = FORMAL / "logs"


def cond(s: str, role: str, k: int) -> str:
    L = LEVEL[s]
    return {"rot": "%s_pose_rot_%s_k%d" % (s, L["rot"], k), "trans": "%s_pose_trans_%s_k%d" % (s, L["trans"], k),
            "mixed": "%s_pose_rot_2deg__pose_trans_3cm_k%d" % (s, k), "clean": "%s_clean" % s,
            "exposure": "%s_exposure_%s_k%d" % (s, L["ex"], k), "scale": "%s_drift_scale_%s" % (s, L["sc"]),
            "yaw": "fr1_drift_yaw_0p165degpm" if s == "fr1" else "fr3_drift_yaw_0p0981degpm",
            "blur": "fr1_blur_0p032s" if s == "fr1" else "fr3_blur_0p0321s",
            "dtrans": "%s_drift_trans_%s_k%d" % (s, DTRANS_LV[s], k)}[role]


def sd(s: str) -> Path:
    return WP2 / SCENE_DIR[s]


def rj(p: Path):
    return json.load(open(p))


def tv():
    from robust3dgs.v3 import train_v3 as TV
    return TV


def traj(s: str, role: str, k: int, mode: str) -> Path:
    TV = tv()
    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, cond(s, role, k)), k, mode)


def run_dir(s: str, pkg: str, k: int, method: str) -> Path:
    TV = tv()
    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), k, method)


def has_pkg(s: str, name: str) -> bool:
    return (PKG / s / name / "train" / "PKG_MANIFEST.json").exists()


def y_equals_x(d: Path) -> bool:
    return bool(rj(d / "solve_record.json").get("Y_equals_X", False))


def runs():
    """{(arm, scene, role, k): run dir}; B3 where it equals X maps to X's run."""
    out = {}
    for k in KS:
        for s in SCENES:
            for role in JITTER + OTHER:
                x = run_dir(s, cond(s, role, k), k, "plain")
                out[("X", s, role, k)] = x
                b3 = traj(s, role, k, "b3")
                out[("B3", s, role, k)] = x if y_equals_x(b3) else run_dir(s, b3.name, k, "b3_plain")
                b3s = traj(s, role, k, "b3s")                # section 16 (post-hoc); pending until solved / packaged
                if (b3s / "solve_record.json").exists():
                    if y_equals_x(b3s):
                        out[("B3s", s, role, k)] = x
                    elif has_pkg(s, b3s.name):
                        out[("B3s", s, role, k)] = run_dir(s, b3s.name, k, "b3s_plain")
                    if ("B3s", s, role, k) in out:           # section 17: rotation-only jitter -> B3, else B3s
                        pg = rj(b3s / "solve_record.json").get("pose_graph") or {}
                        rot_only = bool(pg.get("jit_r")) and not bool(pg.get("jit_c"))
                        out[("B3h", s, role, k)] = out[("B3", s, role, k)] if rot_only else out[("B3s", s, role, k)]
                        e1q = traj(s, role, k, "e1q")          # section 20 (post-hoc): drift check "input" -> B3h's run
                        if (e1q / "solve_record.json").exists():
                            dq = (rj(e1q / "solve_record.json").get("drift_t") or {}).get("branch")
                            if dq in (None, "input"):
                                out[("E1q", s, role, k)] = out[("B3h", s, role, k)]
                            elif has_pkg(s, e1q.name):
                                out[("E1q", s, role, k)] = run_dir(s, e1q.name, k, "e1q_plain")
                if role in JITTER or role == "clean":   # Robust on Clean: section 12 (post-hoc)
                    rname = traj(s, role, k, "robust").name
                    if has_pkg(s, rname):                # Y package not built yet -> pending
                        out[("Robust", s, role, k)] = run_dir(s, rname, k, "robust_plain")
                if role not in JITTER:
                    e1 = traj(s, role, k, "e1")
                    rec = rj(e1 / "solve_record.json") if (e1 / "solve_record.json").exists() else None
                    if rec is not None and (rec["Y_equals_X"] or has_pkg(s, e1.name)):   # else pending
                        e1_run = x if rec["Y_equals_X"] else run_dir(s, e1.name, k, "e1_plain")
                        out[("E1", s, role, k)] = e1_run
                        w = rec.get("omega_deg")
                        mag = 0.0 if w is None else math.sqrt(sum(float(v) ** 2 for v in w))
                        out[("E1-dz", s, role, k)] = x if mag < DZ_DEG else e1_run
                if role in ("clean", "exposure"):
                    out[("Frozen", s, role, k)] = run_dir(s, cond(s, role, k), k, "frozen")
            if has_pkg(s, cond(s, "dtrans", k)):                      # section 18.5 (post-hoc)
                x = run_dir(s, cond(s, "dtrans", k), k, "plain")
                out[("X", s, "dtrans", k)] = x
                for mode in ("e1", "e1t"):
                    d = traj(s, "dtrans", k, mode)
                    if not (d / "solve_record.json").exists():
                        continue
                    rec = rj(d / "solve_record.json")
                    if mode == "e1":                                   # E1-dz: |omega| < 0.5 deg -> X's run (no package)
                        w = rec.get("omega_deg")
                        mag = 0.0 if w is None else math.sqrt(sum(float(v) ** 2 for v in w))
                        if mag < DZ_DEG or rec["Y_equals_X"]:
                            out[("E1-dz", s, "dtrans", k)] = x
                        elif has_pkg(s, d.name):
                            out[("E1-dz", s, "dtrans", k)] = run_dir(s, d.name, k, "e1_plain")
                    elif rec["Y_equals_X"] or has_pkg(s, d.name):
                        out[("E1t", s, "dtrans", k)] = x if rec["Y_equals_X"] else run_dir(s, d.name, k, "e1t_plain")
    return out


def trained(rd: Path) -> bool:
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


def scored(rd: Path) -> bool:
    p = rd / "eval_v3" / "val_summary.json"
    return p.exists() and rj(p).get("checks_pass") is True


def scene_of(rd: Path) -> str:
    return rd.parent.parent.name


def cmd_score() -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    todo = sorted({rd for rd in runs().values() if trained(rd) and not scored(rd)}, key=str)
    print("runs to score: %d" % len(todo), flush=True)
    for rd in todo:
        s = scene_of(rd)
        t0 = time.time()
        with open(LOGS / ("score_%s.log" % rd.name), "a") as fh:
            rc = subprocess.run([PY, "-m", "robust3dgs.v3.score_v3", "run", "--run-dir", str(rd), "--pkg-root", str(PKG),
                                 "--wp2-scene-dir", str(sd(s)), "--split", "val", "--extra-exposure"],
                                stdout=fh, stderr=subprocess.STDOUT).returncode
        with open(FORMAL / "formal_score_log.tsv", "a") as fh:
            fh.write("%s\t%s\t%d\t%.1f\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), rd.name, rc, time.time() - t0))
        print("%-56s exit %d  (%.0f s)" % ("score_" + rd.name, rc, time.time() - t0), flush=True)
        if rc != 0 or not scored(rd):
            raise SystemExit("STOP: scoring %s failed; see %s" % (rd.name, LOGS / ("score_%s.log" % rd.name)))


def psnr(rd: Path):
    return float(rj(rd / "eval_v3" / "val_summary.json")["U"]["psnr"]) if scored(rd) else None


def extra(rd: Path) -> dict:
    p = rd / "eval_v3" / "val_summary_extra_exposure.json"
    if not (scored(rd) and p.exists()):
        return {}
    d = rj(p)
    return {m: float(d[m]["psnr"]) for m in ("I", "S", "I-inj") if m in d and "psnr" in d[m]}


COMPARISONS = [  # (name, arm, reference arm, roles); reference "X@clean" = X on Clean of the same scene and seed
    ("B3 - X", "B3", "X", JITTER),
    ("B3 - Robust", "B3", "Robust", JITTER),
    ("Robust - X", "Robust", "X", JITTER),
    ("Frozen - X", "Frozen", "X", ("clean", "exposure")),
    ("X - X@clean (degradation loss)", "X", "X@clean", ("rot", "trans", "mixed", "exposure", "scale", "yaw", "blur")),
    ("E1 - X", "E1", "X", OTHER),
    ("E1-dz - X", "E1-dz", "X", OTHER),
    ("Robust - X on Clean (section 12)", "Robust", "X", ("clean",)),
    ("B3 - Robust on Clean (section 12; B3 = X there)", "B3", "Robust", ("clean",)),
    ("B3s - B3 (section 16, post-hoc)", "B3s", "B3", JITTER),
    ("B3s - X (section 16, post-hoc)", "B3s", "X", JITTER),
    ("B3s - Robust (section 16, post-hoc)", "B3s", "Robust", JITTER),
    ("B3h - B3 (section 17, post-hoc)", "B3h", "B3", JITTER),
    ("B3h - X (section 17, post-hoc)", "B3h", "X", JITTER),
    ("E1q - B3h on pure jitter (section 20, post-hoc)", "E1q", "B3h", JITTER),
    ("E1q - X on pure jitter (section 20, post-hoc)", "E1q", "X", JITTER),
    ("X - X@clean on drift_trans (degradation loss, section 18.5)", "X", "X@clean", ("dtrans",)),
    ("E1-dz - X on drift_trans (current pipeline, section 18.5)", "E1-dz", "X", ("dtrans",)),
    ("E1t - X on drift_trans (C1g, section 18.5, post-hoc)", "E1t", "X", ("dtrans",)),
    ("E1t - E1-dz on drift_trans (section 18.5, post-hoc)", "E1t", "E1-dz", ("dtrans",)),
]


def cmd_table() -> None:
    R = runs()
    doc = {"rule": "FROZEN_RULES_v4_pose.md section 11 (interim, 2 seeds, no verdicts)", "scores": {}, "comparisons": {},
           "frozen_extra": {}}
    for key, rd in sorted(R.items(), key=str):
        doc["scores"]["|".join(map(str, key))] = {"run": rd.name, "psnr_N": psnr(rd)}
    lines = ["# Interim k4/k5 scores (FROZEN_RULES section 11; 2 seeds, interim, no verdicts)", "",
             "Validation views, N score (neutral exposure, given reference poses). Δ = arm − reference, per seed; "
             "mean per scene. Pending = not trained or not scored yet.", ""]
    for name, arm, ref, roles in COMPARISONS:
        lines += ["## " + name, "", "| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |",
                  "|---|---|---|---|---|---|---|"]
        comp = {}
        for role in roles:
            row, cells = [role], {}
            for s in SCENES:
                ds = []
                for k in KS:
                    a = R.get((arm, s, role, k))
                    b = R.get(("X", s, "clean", k)) if ref == "X@clean" else R.get((ref, s, role, k))
                    pa, pb = (psnr(a) if a else None), (psnr(b) if b else None)
                    d = None if pa is None or pb is None else pa - pb
                    ds.append(d)
                    row.append("pending" if d is None else "%+.2f" % d)
                m = None if any(d is None for d in ds) else sum(ds) / len(ds)
                row.append("pending" if m is None else "**%+.2f**" % m)
                cells[s] = {"per_seed": ds, "mean": m}
            comp[role] = cells
            lines.append("| " + " | ".join(row) + " |")
        doc["comparisons"][name] = comp
        lines.append("")
    lines += ["## Frozen: extra exposure scores (reported only; never decide)", "",
              "| run | N | I | S | I−inj |", "|---|---|---|---|---|"]
    for k in KS:
        for s in SCENES:
            for role in ("clean", "exposure"):
                rd = R[("Frozen", s, role, k)]
                ex = extra(rd)
                doc["frozen_extra"][rd.name] = dict(ex, N=psnr(rd))
                f = lambda v: "pending" if v is None else "%.2f" % v
                lines.append("| %s | %s | %s | %s | %s |" % (rd.name, f(psnr(rd)), f(ex.get("I")), f(ex.get("S")),
                                                             f(ex.get("I-inj"))))
    lines += ["", "## E1-dz choices (|omega| from the E1 solves; threshold %.1f deg)" % DZ_DEG, ""]
    for k in KS:
        for s in SCENES:
            for role in OTHER:
                e1 = traj(s, role, k, "e1")
                if (e1 / "solve_record.json").exists():
                    w = rj(e1 / "solve_record.json").get("omega_deg")
                    mag = 0.0 if w is None else math.sqrt(sum(float(v) ** 2 for v in w))
                    lines.append("- %s: |omega| = %.3f deg -> %s" % (e1.name, mag, "X (input kept)" if mag < DZ_DEG else "E1"))
    FORMAL.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(FORMAL / "interim_k45.json", "w"), indent=1)
    (FORMAL / "interim_k45.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main(argv) -> int:
    if len(argv) != 1 or argv[0] not in ("score", "table"):
        print(__doc__)
        return 2
    (cmd_score if argv[0] == "score" else cmd_table)()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

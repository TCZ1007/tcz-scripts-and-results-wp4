#!/usr/bin/env python3
"""Round-4 pilot driver (experiments/wp4-v4-pilot/FROZEN_RULES_v4_pose.md, section 9).  Inside WSL, after
`source formal_v4p/env.sh`.  Every step keeps an existing, checked output and stops at the first failure.

    python formal_v4p/pilot.py packages        frame pools + N packages of every pilot condition, package scans
    python formal_v4p/pilot.py probes          sandbox negative controls (P-solve, P-map) + GPU probe (no training)
    python formal_v4p/pilot.py caches          gap match caches + loop match caches (P-solve sandbox, CPU)
    python formal_v4p/pilot.py solves          B3 / E1 / Robust solves (P-solve sandbox, CPU)
    python formal_v4p/pilot.py cpucheck        section 9.7 -> outputs/pilot/cpu_check.json; GPU only if it passes
    python formal_v4p/pilot.py ypkgs           Y packages of the solves whose Y differs from X
    python formal_v4p/pilot.py run P1|P2|P3a|P3b    train (P-map sandbox, GPU, serial) + score (val, N + extras)
    python formal_v4p/pilot.py decide P1|P2|P3a|P3b sections 9.3-9.6 -> outputs/pilot/decision_<group>.json / .md
    python formal_v4p/pilot.py status

Decisions use only N (WP2's scoring: val, branch U, neutral exposure, mean PSNR over the views); the extra exposure
scores I, S, I-inj are reported beside them and never decide anything.  Test views are never rendered here.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SCENES = ("fr1", "fr3")
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
K = 3
COND = {"fr1": {"clean": ("v4p", "fr1_clean"), "mixed": ("v4p", "fr1_pose_rot_2deg__pose_trans_3cm_k3"),
                "yaw": ("conditions", "fr1_drift_yaw_0p165degpm"), "exposure": ("v4p", "fr1_exposure_1p27ev_k3"),
                "blur": ("conditions", "fr1_blur_0p032s")},
        "fr3": {"clean": ("v4p", "fr3_clean"), "mixed": ("v4p", "fr3_pose_rot_2deg__pose_trans_3cm_k3"),
                "yaw": ("v4p", "fr3_drift_yaw_0p0981degpm"), "exposure": ("v4p", "fr3_exposure_1p19ev_k3"),
                "blur": ("v4p", "fr3_blur_0p0321s")}}
# solves: (role, mode); the CPU check uses exposure / blur / clean, P2 mixed, P3 clean and yaw
SOLVES = [("exposure", "b3"), ("exposure", "e1"), ("blur", "b3"), ("blur", "e1"), ("clean", "b3"), ("clean", "e1"),
          ("yaw", "b3"), ("yaw", "e1"), ("mixed", "robust"), ("mixed", "b3")]
LOOP_ROLES = ("clean", "yaw", "exposure", "blur")
ADOPT, REJECT = 0.5, -0.3                    # section 9.3 (dB, single seed)
METHOD = {"plain": {"base": "plain", "robust": "robust_plain", "b3": "b3_plain", "e1": "e1_plain"},
          "frozen": {"base": "frozen", "robust": "robust", "b3": "b3", "e1": "e1"}}

PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
PILOT = OUT / "pilot"
LOGS = PILOT / "logs"


def sd(scene: str) -> Path:
    return WP2 / SCENE_DIR[scene]


def cell(scene: str, role: str) -> str:
    return COND[scene][role][1]


def cond_dir(scene: str, role: str) -> Path:
    g, n = COND[scene][role]
    return sd(scene) / g / n


def log_row(*cols) -> None:
    PILOT.mkdir(parents=True, exist_ok=True)
    with open(PILOT / "pilot_log.tsv", "a") as fh:
        fh.write("\t".join([time.strftime("%Y-%m-%dT%H:%M:%S")] + [str(c) for c in cols]) + "\n")


def sh(args, tag: str, check: bool = True) -> int:
    """run one command, its output into logs/<tag>.log; stop the pilot on failure."""
    LOGS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(LOGS / ("%s.log" % tag), "a") as fh:
        fh.write("\n### %s  %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
        fh.flush()
        rc = subprocess.run([str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT).returncode
    log_row(tag, rc, round(time.time() - t0, 1))
    print("%-60s exit %d  (%.0f s)" % (tag, rc, time.time() - t0), flush=True)
    if check and rc != 0:
        raise SystemExit("STOP: %s failed (exit %d); see %s" % (tag, rc, LOGS / ("%s.log" % tag)))
    return rc


def rj(p: Path):
    return json.load(open(p))


# ------------------------------------------------------------------------------------------------ data
def cmd_packages() -> None:
    (PILOT / "pkg_verify").mkdir(parents=True, exist_ok=True)
    for s in SCENES:
        if not (PKG / s / "frames_train").exists():
            sh([PY, "-m", "robust3dgs.v3.package", "pool", "--scene", s, "--wp2-scene-dir", sd(s), "--pkg-root", PKG],
               "pool_%s" % s)
        for role in COND[s]:
            if not (PKG / s / cell(s, role)).exists():
                sh([PY, "-m", "robust3dgs.v3.package", "cell", "--scene", s, "--cond-dir", cond_dir(s, role),
                    "--wp2-scene-dir", sd(s), "--pkg-root", PKG], "pkg_%s" % cell(s, role))
            sh([PY, "-m", "robust3dgs.v3.package", "verify", "--pkg", PKG / s / cell(s, role), "--wp2-scene-dir", sd(s),
                "--out", PILOT / "pkg_verify" / ("%s.json" % cell(s, role))], "verify_%s" % cell(s, role))


def cmd_probes() -> None:
    """negative controls: inside each sandbox profile the open of a forbidden file must fail AND the checker must FAIL;
    then the GPU probe (gsplat from the read-only cache, dataparser + model setup, one render)."""
    s = "fr1"
    pkg = PKG / s / cell(s, "clean")
    pool = PKG / s / "frames_train"
    split = rj(sd(s) / "split.json")
    val_rgb = sd(s) / "frames" / [f for f in split["frames"] if f["split"] == "val"][0]["rgb"]
    targets = {"split_json": sd(s) / "split.json", "val_rgb": val_rgb, "heldout": pkg / "score" / "heldout.npz",
               "pert": cond_dir(s, "exposure") / "pert.npz"}
    for prof in ("psolve", "pmap"):
        for name, path in targets.items():
            out = Path(os.environ["WP4V4P"]) / "probes" / ("%s_%s" % (prof, name))
            if (out / "probe_result.json").exists() and rj(out / "probe_result.json").get("negative_control_ok"):
                continue
            sh([PY, "-m", "robust3dgs.v3.sandbox_v3", "probe", "--profile", prof, "--pkg", pkg / "train", "--pool", pool,
                "--out-dir", out, "--deny-split-json", sd(s) / "split.json", "--path", path], "probe_%s_%s" % (prof, name))
    out = Path(os.environ["WP4V4P"]) / "probes" / "gpu_probe"
    if not ((out / "gpu_probe_result.json").exists() and rj(out / "gpu_probe_result.json").get("check_pass")):
        sh([PY, "-m", "robust3dgs.v3.sandbox_v3", "gpu-probe", "--pkg", pkg / "train", "--pool", pool, "--out-dir", out,
            "--deny-split-json", sd(s) / "split.json"], "gpu_probe")


def cmd_caches() -> None:
    for s in SCENES:
        for role in COND[s]:
            sh([PY, "-m", "robust3dgs.v3.psolve", "match", "--pkg-root", PKG, "--scene", s, "--pkg", cell(s, role),
                "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s)], "match_%s" % cell(s, role))
        for role in LOOP_ROLES:
            sh([PY, "-m", "robust3dgs.v3.psolve", "loopmatch", "--pkg-root", PKG, "--scene", s, "--pkg", cell(s, role),
                "--cache-root", OUT / "loop_cache_v4p", "--wp2-scene-dir", sd(s)], "loopmatch_%s" % cell(s, role))


def traj_dir(s: str, role: str, mode: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, cell(s, role)), K, mode)


def solve_ok(d: Path) -> bool:
    return (d / "psolve_meta.json").exists() and rj(d / "psolve_meta.json").get("exit") == 0 and \
        rj(d / "psolve_meta.json").get("access_check_pass") is True


def cmd_solves(only=None) -> None:
    for s in SCENES:
        for role, mode in SOLVES:
            if only and (role, mode) not in only:
                continue
            d = traj_dir(s, role, mode)
            if solve_ok(d):
                continue
            if d.exists():
                raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
            args = [PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg", cell(s, role),
                    "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s), "--k", K, "--mode", mode, "--out", OUT]
            if mode == "e1":
                args += ["--loop-cache-root", OUT / "loop_cache_v4p"]
            sh(args, "solve_%s_%s" % (cell(s, role), mode))


def centres(d: Path) -> np.ndarray:
    return np.asarray(np.load(str(d / "Y.npz"))["Y"], dtype=np.float64)[:, :3, 3]


def cmd_cpucheck() -> dict:
    """section 9.7 (method outputs only, no reference pose)."""
    doc = {"rule": "FROZEN_RULES_v4_pose.md 9.7", "scenes": {}, "gpu_allowed": True, "flags": []}
    for s in SCENES:
        e1c = traj_dir(s, "clean", "e1")
        row = {}
        for role in ("exposure", "blur", "clean"):
            b3 = rj(traj_dir(s, role, "b3") / "solve_record.json")
            e1 = rj(traj_dir(s, role, "e1") / "solve_record.json")
            r = {"b3_jitter": b3["jitter_test"]["jitter"], "b3_ratios": [b3["jitter_test"]["ratio_trans"], b3["jitter_test"]["ratio_rot"]],
                 "b3_Y_equals_X": b3["Y_equals_X"], "e1_jitter": e1["jitter_test"]["jitter"], "e1_branch": e1["branch"],
                 "e1_n_loops": e1["n_loops_accepted"], "e1_omega_deg": e1["omega_deg"]}
            if role != "clean":
                d = np.linalg.norm(centres(traj_dir(s, role, "e1")) - centres(e1c), axis=1)
                r["e1_centre_rms_diff_vs_clean_cm"] = float(np.sqrt((d ** 2).mean()) * 100.0)
                if r["b3_jitter"] or r["e1_jitter"]:
                    doc["gpu_allowed"] = False
                    doc["flags"].append("%s %s: jitter detected -> stop, report to the user (9.7)" % (s, role))
                if r["e1_centre_rms_diff_vs_clean_cm"] > 0.1:
                    doc["flags"].append("%s %s: E1 output differs from its Clean output by %.3f cm > 0.1 cm: E1's Clean run "
                                        "does not represent this condition (left to the formal 8(a) check)"
                                        % (s, role, r["e1_centre_rms_diff_vs_clean_cm"]))
            row[role] = r
        doc["scenes"][s] = row
    PILOT.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(PILOT / "cpu_check.json", "w"), indent=1)
    print(json.dumps(doc, indent=1))
    return doc


def y_differs(s: str, role: str, mode: str) -> bool:
    return not rj(traj_dir(s, role, mode) / "solve_record.json").get("Y_equals_X", False) if mode != "robust" else True


def cmd_ypkgs() -> None:
    for s in SCENES:
        for role, mode in (("mixed", "robust"), ("mixed", "b3"), ("clean", "e1"), ("yaw", "e1"), ("yaw", "b3")):
            d = traj_dir(s, role, mode)
            if not y_differs(s, role, mode) or (PKG / s / d.name).exists():
                continue
            sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG, "--n-cell", cell(s, role),
                "--solve-dir", d, "--name", d.name], "ypkg_%s" % d.name)


# ------------------------------------------------------------------------------------------------ runs
def e_star() -> str:
    return rj(PILOT / "decision_P1.json")["E_star"]


def plan(group: str):
    """[(scene, package, method, label)] of a group; B3 / E1 with Y = X train the N package (section 9.1)."""
    rows = []
    for s in SCENES:
        if group == "P1":
            for role in ("clean", "exposure"):
                for m in ("plain", "frozen"):
                    rows.append((s, cell(s, role), m, "%s %s" % (role, m)))
            continue
        E = METHOD[e_star()]
        if group == "P2":
            rows.append((s, traj_dir(s, "mixed", "robust").name, E["robust"], "mixed robust"))
            b3 = traj_dir(s, "mixed", "b3")
            rows.append((s, b3.name if y_differs(s, "mixed", "b3") else cell(s, "mixed"),
                         E["b3"] if y_differs(s, "mixed", "b3") else E["base"], "mixed b3"))
        elif group == "P3a":
            if y_differs(s, "clean", "e1"):
                rows.append((s, traj_dir(s, "clean", "e1").name, E["e1"], "clean e1"))
        elif group == "P3b":
            for mode in ("b3", "e1"):
                d = traj_dir(s, "yaw", mode)
                rows.append((s, d.name if y_differs(s, "yaw", mode) else cell(s, "yaw"),
                             E[mode] if y_differs(s, "yaw", mode) else E["base"], "yaw %s" % mode))
        else:
            raise SystemExit("unknown group %s" % group)
    return rows


def run_dir(s: str, pkg: str, method: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), K, method)


def trained(rd: Path) -> bool:
    """train_v3's own verdict: inner exit 0, access check PASS, caches unchanged and delivery.json written."""
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


def scored(rd: Path) -> bool:
    p = rd / "eval_v3" / "val_summary.json"
    return p.exists() and rj(p).get("checks_pass") is True


def cmd_run(group: str) -> None:
    if group != "P1" and not (PILOT / "decision_P1.json").exists():
        raise SystemExit("STOP: P1 is not decided yet")
    if not rj(PILOT / "cpu_check.json").get("gpu_allowed"):
        raise SystemExit("STOP: the CPU check (9.7) did not allow GPU runs")
    if group == "P3b" and not rj(PILOT / "decision_P3a.json").get("run_P3b"):
        raise SystemExit("STOP: P3a decided that P3b is not run (9.6)")
    for s, pkg, m, label in plan(group):
        rd = run_dir(s, pkg, m)
        if not trained(rd):
            if rd.exists():
                raise SystemExit("STOP: %s exists but is not a complete run; record the reason before a rerun (9.8)" % rd)
            sh([PY, "-m", "robust3dgs.v3.train_v3", "--pkg-root", PKG, "--scene", s, "--pkg", pkg, "--k", K, "--method", m,
                "--out", OUT, "--wp2-scene-dir", sd(s)], "train_%s" % rd.name)
            subprocess.run(["sync"])
        if not scored(rd):
            sh([PY, "-m", "robust3dgs.v3.score_v3", "run", "--run-dir", rd, "--pkg-root", PKG, "--wp2-scene-dir", sd(s),
                "--split", "val", "--extra-exposure"], "score_%s" % rd.name)
            subprocess.run(["sync"])


# ------------------------------------------------------------------------------------------------ decisions
def psnr(rd: Path) -> float:
    return float(rj(rd / "eval_v3" / "val_summary.json")["U"]["psnr"])


def extra(rd: Path) -> dict:
    p = rd / "eval_v3" / "val_summary_extra_exposure.json"
    return rj(p) if p.exists() else {}


def term(d: dict) -> str:
    """section 9.3 for one comparison: d = {scene: delta}."""
    if all(v >= ADOPT for v in d.values()):
        return "adopt"
    if any(v < REJECT for v in d.values()):
        return "reject"
    return "inconclusive"


def keeps(d: dict) -> bool:
    return all(v >= REJECT for v in d.values())


def cmd_decide(group: str) -> dict:
    doc = {"group": group, "rule": "FROZEN_RULES_v4_pose.md 9.3-9.6 (N only)", "k": K, "thresholds_db": [ADOPT, REJECT]}
    rd = {}
    if group == "P1":
        for s in SCENES:
            for role in ("clean", "exposure"):
                for m in ("plain", "frozen"):
                    rd[(s, role, m)] = run_dir(s, cell(s, role), m)
        dE = {s: psnr(rd[(s, "exposure", "frozen")]) - psnr(rd[(s, "exposure", "plain")]) for s in SCENES}
        dC = {s: psnr(rd[(s, "clean", "frozen")]) - psnr(rd[(s, "clean", "plain")]) for s in SCENES}
        if term(dE) == "adopt" and keeps(dC):
            v = "adopt"
        elif term(dE) == "reject" or not keeps(dC):
            v = "reject"
        else:
            v = "inconclusive"
        doc.update(delta_exposure=dE, delta_clean=dC, exposure_term=term(dE), clean_keeps=keeps(dC), verdict=v,
                   E_star="frozen" if v == "adopt" else "plain",
                   formal="Frozen enters the formal experiment (8.3)" if v in ("adopt", "inconclusive") else
                   "no exposure correction in the formal experiment; Frozen reported as a negative result")
    elif group == "P2":
        E = METHOD[e_star()]
        for s, pkg, m, label in plan("P2"):
            rd[(s, label)] = run_dir(s, pkg, m)
        dM = {s: psnr(rd[(s, "mixed b3")]) - psnr(rd[(s, "mixed robust")]) for s in SCENES}
        v = term(dM)
        doc.update(E_star=e_star(), methods=E, delta_mixed_b3_minus_robust=dM, verdict=v,
                   pose_method="Robust" if v == "reject" else "B3",
                   note="inconclusive -> B3 (9.5 default)" if v == "inconclusive" else "")
    elif group == "P3a":
        E = METHOD[e_star()]
        for s in SCENES:
            base = run_dir(s, cell(s, "clean"), E["base"])
            e1 = run_dir(s, traj_dir(s, "clean", "e1").name, E["e1"]) if y_differs(s, "clean", "e1") else base
            rd[(s, "clean b3")], rd[(s, "clean e1")] = base, e1
        dC = {s: psnr(rd[(s, "clean e1")]) - psnr(rd[(s, "clean b3")]) for s in SCENES}
        doc.update(E_star=e_star(), delta_clean_e1_minus_b3=dC, clean_keeps=keeps(dC), run_P3b=keeps(dC),
                   verdict="continue to P3b" if keeps(dC) else "E1 rejected (Clean not kept); P3b not run")
    elif group == "P3b":
        for s, pkg, m, label in plan("P3b"):
            rd[(s, label)] = run_dir(s, pkg, m)
        dY = {s: psnr(rd[(s, "yaw e1")]) - psnr(rd[(s, "yaw b3")]) for s in SCENES}
        v = term(dY)
        doc.update(E_star=e_star(), delta_yaw_e1_minus_b3=dY, verdict=v,
                   outcome={"adopt": "E1 enters the formal experiment as main-method candidate (8.2)",
                            "reject": "main method B3; E1 not in the formal experiment",
                            "inconclusive": "main method B3; E1 only as a supplementary result (8.2 'otherwise')"}[v])
    else:
        raise SystemExit("unknown group %s" % group)
    doc["runs"] = {"|".join(k): {"run": str(p), "psnr_N": psnr(p), "extra": extra(p)} for k, p in rd.items()}
    PILOT.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(PILOT / ("decision_%s.json" % group), "w"), indent=1)
    lines = ["# %s decision (FROZEN_RULES_v4_pose.md section 9, N only)" % group, "", "| run | PSNR N (dB) | I | S | I-inj |",
             "|---|---|---|---|---|"]
    for k, r in doc["runs"].items():
        ex = r["extra"]
        f = lambda md: ("%.2f" % ex[md]["psnr"]) if md in ex else "-"
        lines.append("| %s | %.2f | %s | %s | %s |" % (k, r["psnr_N"], f("I"), f("S"), f("I-inj")))
    lines += ["", "I, S, I-inj: extra scores (9.2), never used to decide.", "",
              "```", json.dumps({k: v for k, v in doc.items() if k != "runs"}, indent=1), "```"]
    (PILOT / ("decision_%s.md" % group)).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return doc


def cmd_status() -> None:
    for g in ("P1", "P2", "P3a", "P3b"):
        p = PILOT / ("decision_%s.json" % g)
        print(g, rj(p)["verdict"] if p.exists() else "-")


def main(argv) -> int:
    if not argv:
        print(__doc__)
        return 2
    c, rest = argv[0], argv[1:]
    simple = {"packages": cmd_packages, "probes": cmd_probes, "caches": cmd_caches, "solves": cmd_solves,
              "cpucheck": cmd_cpucheck, "ypkgs": cmd_ypkgs, "status": cmd_status}
    if c in simple and not rest:
        simple[c]()
    elif c in ("run", "decide") and len(rest) == 1 and rest[0] in ("P1", "P2", "P3a", "P3b"):
        (cmd_run if c == "run" else cmd_decide)(rest[0])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

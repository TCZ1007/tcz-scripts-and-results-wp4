#!/usr/bin/env python
"""WP2 v2 part B (s04): reading run results from the workspace (never from sealed/), rules.json, calibration.json + lock,
val_frozen.json, decisions.jsonl. CPU only. Written in s04 (2026-12-02) for EXPERIMENT_PLAN §6.5, §7, §11.
All functions take an optional ws (workspace root) so the offline tests can run on synthetic workspaces.
"""
import csv
import json
import os

import numpy as np

import v2_common as V
import v2_evlib as E
import v2_runs as R
import v2_score as SC

SCORE_TYPES = ("aligned", "unaligned")          # plan §5.1; aligned = primary
PRIMARY = "aligned"


def outp(ws, *parts):
    return os.path.join(ws or V.WS, "outputs", *parts)


# ----------------------------------------------------------------------------------------------- rules.json
def rules_dict():
    """machine-readable version of the frozen constants used by part B (plan §11 rules.json)"""
    return {"plan": SC.RULES_VERSION, "n_clean": SC.N_CLEAN, "vote_lead": SC.VOTE_LEAD, "psnr_tol_db": SC.PSNR_TOL_DB,
            "nonfinite": {"ssim": SC.SSIM_NONFINITE, "psnr": SC.PSNR_NONFINITE, "lpips": SC.LPIPS_NONFINITE},
            "depth_acc_min": E.DEPTH_ACC_MIN, "clean_check": {"shift_max_px": E.CLEAN_SHIFT_MAX_PX,
                                                               "depth_ratio": list(E.CLEAN_DEPTH_RATIO),
                                                               "psnr_min": E.CLEAN_PSNR_MIN, "cov_min": E.CLEAN_COV_MIN},
            "score_types": list(SCORE_TYPES), "primary": PRIMARY, "max_iters": R.MAX_ITERS, "arms": R.ARMS,
            "seeds": "machine.seed = train_cameras_sampling_seed = k", "slots": R.SLOTS, "slot_order": list(R.SLOT_ORDER),
            "export_tol_scene": E.EXPORT_TOL_SCENE, "roundtrip_tol_m": E.ROUNDTRIP_TOL_M,
            "densify_max_runs_per_kind": 6, "interaction": "same-seed quartets, |I_k| > m_range (fr1 fixed), same sign",
            "test": "global thresholds from val calibration / val_frozen, never recomputed on test"}


def write_rules(ws=None):
    p = outp(ws, "rules.json")
    d = rules_dict()
    if os.path.exists(p):
        if V.read_json(p) != json.loads(json.dumps(V._jsonable(d))):
            raise RuntimeError("outputs/rules.json exists with different content (plan revision needed)")
        return V.sha256_file(p)
    return V.write_json(p, d, readonly=True)


# ------------------------------------------------------------------------------------------------- runs
def all_run_ids(ws=None, scene=None):
    out = []
    for sc in ([scene] if scene else R.SCENE_SHORT):
        d = outp(ws, sc, "runs")
        if os.path.isdir(d):
            out += sorted(x for x in os.listdir(d) if not x.startswith("."))
    return out


def run_dir(spec, att, ws=None):
    return R.run_dir(spec, att, ws)


def attempts(spec, ws=None):
    return R.attempts(spec, ws)


EXCLUDED_MARKER = "excluded_attempt.json"        # S05-5: per-attempt exclusion record (travels with the attempt dir)


def excluded_set(spec, ws=None):
    """attempts of a run that never count: listed in outputs/excluded_attempts.json (pair re-runs, plan §8.5; S05-5
    retries) or carrying the per-attempt marker <attempt dir>/excluded_attempt.json (S05-5, also pushed from tool)"""
    excl = set()
    p = outp(ws, "excluded_attempts.json")
    if os.path.exists(p):
        excl = {int(x["attempt"]) for x in V.read_json(p) if x["run_id"] == spec["run_id"]}
    return excl | {a for a in attempts(spec, ws) if os.path.exists(os.path.join(run_dir(spec, a, ws), EXCLUDED_MARKER))}


def final_attempt(spec, ws=None):
    """highest attempt whose status.json is ok (None if none); excluded attempts (excluded_set) never count"""
    excl = excluded_set(spec, ws)
    for att in reversed(attempts(spec, ws)):
        if att in excl:
            continue
        st = os.path.join(run_dir(spec, att, ws), "status.json")
        if os.path.exists(st) and V.read_json(st).get("ok") is True:
            return att
    return None


def val_tables(spec, att, ws=None):
    """{score_type: {view: metrics}} from eval/val_metrics.json; identity runs share one table for both score types"""
    d = V.read_json(os.path.join(run_dir(spec, att, ws), "eval", "val_metrics.json"))
    st = d["score_types"]
    out = {"aligned": st["aligned"]}
    out["unaligned"] = st["aligned"] if d.get("aligned_is_unaligned") else st["unaligned"]
    return out, d


def opened_test_tables(spec, att, ws=None):
    """test tables from the copies open_test.py made after test_opened.json (never from sealed/)"""
    if not R.test_is_open(ws):
        raise PermissionError("test is not open (plan §6.8)")
    p = outp(ws, "test_opened", "%s__a%d.json" % (spec["run_id"], att))
    man = V.read_json(outp(ws, "manifest.lock.json"))
    want = [r for r in man["runs"] if r["run_id"] == spec["run_id"] and r.get("attempt") == att]
    if len(want) != 1 or (want[0].get("sealed_sha256") or {}).get(R.TEST_METRICS_KEY) != \
            V.sha256_file(p):
        raise RuntimeError("opened test copy %s does not match the manifest lock" % p)
    d = V.read_json(p)
    st = d["score_types"]
    out = {"aligned": st["aligned"]}
    out["unaligned"] = st["aligned"] if d.get("aligned_is_unaligned") else st["unaligned"]
    return out, d


def run_meta(spec, att, ws=None):
    return V.read_json(os.path.join(run_dir(spec, att, ws), "run_meta.json"))


def realized_of(meta, kind):
    r = (meta.get("levels_realized") or {}).get(kind) or {}
    return r.get("l_hat")


def collect(ws=None, scene=None, role="main"):
    """every run id (with spec) of a scene, its final ok attempt (or None), attempts list"""
    out = []
    for rid in all_run_ids(ws, scene):
        try:
            spec = R.parse_run_id(rid)
        except ValueError:
            continue
        if role is not None and spec["role"] != role:
            continue
        out.append({"spec": spec, "final": final_attempt(spec, ws), "attempts": attempts(spec, ws)})
    return out


# ------------------------------------------------------------------------------------------- calibration
def cal_paths(ws=None):
    return outp(ws, "calibration", "calibration.json"), outp(ws, "calibration", "calibration.lock.json")


def load_calibration(ws=None, path=None, lock=None):
    """calibration.json after verifying calibration.lock.json (sha256 of calibration.json and rules.json); any changed
    bit -> raises (plan §6.5)"""
    cp, lp = cal_paths(ws)
    cp, lp = path or cp, lock or lp
    lk = V.read_json(lp)
    sha = V.sha256_file(cp)
    if lk.get("calibration_sha256") != sha:
        raise RuntimeError("calibration.json sha256 %s != lock %s" % (sha, lk.get("calibration_sha256")))
    rp = outp(ws, "rules.json")
    if path is None and (not os.path.exists(rp) or lk.get("rules_sha256") != V.sha256_file(rp)):
        raise RuntimeError("rules.json missing or changed since the calibration lock")
    c = V.read_json(cp)
    c["_sha256"] = sha
    c["_lock_sha256"] = V.sha256_file(lp)
    return c


def thresholds(cal, scene, arm, score_type):
    return cal["scenes"][scene][arm][score_type]["calibration"]


def clean_tables_from_cal(cal, scene, arm, score_type):
    """the 5 clean refs' per-view val tables stored in calibration.json (index = seed)"""
    return cal["scenes"][scene][arm][score_type]["tables"]


def load_val_frozen(ws=None, require=False):
    """val_frozen.json; once manifest.lock.json exists its sha256 must equal the locked value (plan §6.5/§6.8)"""
    p = outp(ws, "val_frozen.json")
    if not os.path.exists(p):
        if require:
            raise RuntimeError("val_frozen.json missing")
        return None, None
    sha = V.sha256_file(p)
    ml = outp(ws, "manifest.lock.json")
    if os.path.exists(ml) and V.read_json(ml).get("val_frozen_sha256") != sha:
        raise RuntimeError("val_frozen.json changed since the manifest lock")
    return V.read_json(p), sha


# ----------------------------------------------------------------------------------------- decisions log
def append_decision(rec, ws=None):
    p = outp(ws, "decisions.jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    rec = dict(rec, time=V.now_iso(), host=V.host())
    with open(p, "a") as f:
        f.write(json.dumps(V._jsonable(rec), sort_keys=True) + "\n")


def write_csv(path, rows, cols=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cols = cols or (list(rows[0].keys()) if rows else [])
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: _cell(r.get(k)) for k in cols})


def _cell(x):
    if isinstance(x, float):
        return repr(x) if np.isfinite(x) else ("nan" if np.isnan(x) else ("inf" if x > 0 else "-inf"))
    if isinstance(x, (list, dict)):
        return json.dumps(V._jsonable(x), sort_keys=True)
    return "" if x is None else x

#!/usr/bin/env python
"""wp2-replica (s03, 2026-12-05; changed vs v2: main() copies fr3's levels and runs the v2 §4.4 probe as a record only,
EXPERIMENT_PLAN §4.2, §4.4, S02-14). Replica usage:
  python scripts/s03_50_levels.py room0|office0 [--rebuild-selftest]
Levels = fr3's levels.json (sha256 gate, element-wise equality gate) for the 4 kinds; record only: g_bar, 0.5/g_bar,
Replica's own l0 from the v2 §4.4 ladder probe, every level's effect on the probe frames, whether W/4 is crossed.
Gates (plan §4.2): source sha256; element-wise equality; every level <= native ceiling (30 deg, 100 cm, 4 EV; blur <=
median raw rgb.txt interval); 6 strictly increasing; k=0 input hashes pairwise different; every blur selftest condition has
n_time_clamped = 0 (plan §4.3). The k=0 conditions of every level are built into data/<scene>/selftest_levels_k0/.
Any gate failure: levels.json with ok=false, no lock, exit 3. Original v2 docstring:
Start probe, ceilings and coarse levels (EXPERIMENT_PLAN §4.4-§4.6; option A, orchestrator O1) -> data/<scene_dir>/levels.json
and, only if every gate passes, levels.lock.json (read-only; never changed afterwards).
  python scripts/s03_50_levels.py fr3|fr1 [--kinds pose_rot,...] [--rebuild-selftest]
Probe frames: training positions round(i (n-1)/7), i = 0..7. Ladder lambda_m = 2^(m/4) (unit 1 of the kind),
m_hi = floor(4 log2 ceil_native), m_lo = m_hi - 80, probed upward from m_lo until the threshold is first met (l0);
then every candidate {lambda_m : l0 <= lambda_m < ceil_native} U {ceil_native} is measured (whole table recorded).
Thresholds: image kinds RMS(I' - I) >= 0.5 DN over the 8 probe frames; geometric kinds d_bar >= 0.5 / g_bar px.
Ceiling: native (plan §4.5); geometric kinds: first candidate (from l0 up) with d_bar > W/4 -> l_ceil = previous candidate.
Levels: x_j = l0 (l_ceil/l0)^(j/5); l_0 = ceil3(l0), l_5 = floor3(l_ceil), others round3; stride {2,...,64}.
Re-check after rounding: l_0 effect >= threshold, every level <= native ceiling, geometric d_bar <= W/4, strictly increasing,
k=0 input hashes (fixed arm, seeds 0,0) pairwise different -> the 6 k=0 conditions per kind are built into
data/<scene_dir>/selftest_levels_k0/ (selftest, not production). Any failure: levels.json with ok=false, no lock, exit 3
(stop and report; the rule is never changed in place). Random kinds use the k = 0 stream (plan §4.4). CPU only.
"""
import argparse
import math
import multiprocessing as mp
import os
import shutil
import sys
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402
import v2_pert as VP  # noqa: E402

GROUP = "selftest_levels_k0"


class StopReport(Exception):
    pass


def probe_positions(n):
    return [int(math.floor(i * (n - 1) / 7.0 + 0.5)) for i in range(V.N_PROBE)]


def blur_ceiling(scene):
    ts = np.array([r[0] for r in tl.read_tum_list(os.path.join(V.raw_dir(scene), "rgb.txt"))])
    return float(np.median(np.diff(ts))), len(ts)


_P = {}


def _blur_one(args):
    i, tau = args
    fr, rgb, depth = _P["frames"][i], _P["rgb"][i], _P["depth"][i]
    rel, nc0 = VP.traj_rel_fn(_P["traj"], float(fr["rgb_ts"]))
    out, st = VP.blur_apply(rgb, depth, _P["intr"], rel, tau)
    d = out.astype(np.float64) - rgb.astype(np.float64)
    return float((d * d).sum()), int(d.size), st["M"], st["projection_coverage"]


class Prober:
    def __init__(self, scene):
        self.scene = scene
        self.ctx = VC.scene_context(scene)
        n = self.ctx["n_train"]
        self.pos = probe_positions(n)
        self.frames = [self.ctx["train"][p] for p in self.pos]
        self.rgb = [VC.clean_rgb(scene, f) for f in self.frames]
        self.depth = [VC.clean_depth_u16(scene, f).astype(np.float64) / V.DEPTH_PNG_PER_METRE for f in self.frames]
        self.gbar, self.g_per = VP.gbar(self.rgb)
        if not (math.isfinite(self.gbar) and self.gbar > 0):
            raise StopReport("g_bar not finite/positive: %r" % self.gbar)
        self.intr = self.ctx["intr"]
        self.W = int(self.intr["w"])
        self.geom_thr = V.GEOM_THRESHOLD_NUM / self.gbar
        self.z = {kd: V.draw_pose_z(scene, kd, 0, n) for kd in ("pose_rot", "pose_trans")}
        self.ez = [V.draw_exposure_z(scene, 0, p) for p in self.pos]
        self.nz = [V.draw_noise_z(scene, 0, p, im.shape[0], im.shape[1]) for p, im in zip(self.pos, self.rgb)]
        self.traj = VC.gt_trajectory(scene)
        _P.update(frames=self.frames, rgb=self.rgb, depth=self.depth, traj=self.traj, intr=self.intr)
        self.pool = mp.get_context("fork").Pool(V.N_PROBE)

    def effect(self, kind, lam, strict=True):
        """-> (effect, extras); geometric: d_bar on the probe frames (perturbation over the whole training list).
        strict=False only for record-only candidates ABOVE the first d_bar > W/4 crossing (DECISIONS S03-6): a probe frame
        without kept points is then counted (n_frames_nan) instead of stopping, because it cannot change l_ceil."""
        if kind in V.GEOM_KINDS:
            c2w_in, _ = VP.perturb_poses(kind, lam, self.ctx["c2w_train"], self.z.get(kind))
            db = VP.dbar_frames(self.depth, self.ctx["c2w_train"][self.pos], c2w_in[self.pos], self.intr, strict=strict)
            e = db["d_bar_px"]
            ex = {"n_dropped_proj_depth": db["n_dropped_proj_depth"], "n_frames_nan": db["n_frames_nan"],
                  "strict": bool(strict)}
            if not strict and db["n_frames_nan"] == V.N_PROBE:
                return float("nan"), dict(ex, all_frames_empty=True)
        elif kind == "blur":
            res = self.pool.map(_blur_one, [(i, lam) for i in range(V.N_PROBE)])
            e = math.sqrt(sum(r[0] for r in res) / sum(r[1] for r in res))
            ex = {"M": [r[2] for r in res], "coverage_mean": float(np.mean([r[3] for r in res]))}
        else:
            s2 = cnt = 0.0
            for i, im in enumerate(self.rgb):
                if kind == "exposure":
                    out, _, _ = VP.exposure_apply(im, lam * self.ez[i])
                else:
                    out, _ = VP.noise_apply(im, lam, self.nz[i])
                d = out.astype(np.float64) - im.astype(np.float64)
                s2 += float((d * d).sum())
                cnt += d.size
            e = math.sqrt(s2 / cnt)
            ex = {}
        if not math.isfinite(e):
            raise StopReport("%s effect not finite at %r" % (kind, lam))
        return e, ex

    def threshold(self, kind):
        return V.IMAGE_RMS_THRESHOLD_DN if kind in V.IMAGE_KINDS else self.geom_thr


def ladder(m):
    return 2.0 ** (m / 4.0)


def probe_kind(P, kind, log, rec):
    """fills rec IN PLACE (the caller has already stored it in levels.json's record), so every stop case keeps the
    complete attempted probe table (plan §4.4)"""
    native = P.blur_ceil if kind == "blur" else V.NATIVE_CEIL[kind]
    thr = P.threshold(kind)
    m_hi = int(math.floor(4.0 * math.log2(native)))
    m_lo = m_hi - 4 * V.LADDER_OCTAVES_BELOW
    rec.update({"unit": V.UNIT_LONG[kind], "native_ceiling": native, "threshold": thr,
                "threshold_rule": "RMS(I'-I) >= 0.5 DN" if kind in V.IMAGE_KINDS else "d_bar >= 0.5/g_bar px",
                "m_lo": m_lo, "m_hi": m_hi, "probe_table": [], "candidates_table": []})
    l0 = m0 = None
    for m in range(m_lo, m_hi + 1):
        lam = ladder(m)
        if lam >= native:
            break
        e, ex = P.effect(kind, lam)
        rec["probe_table"].append(dict(m=m, value=lam, effect=e, **ex))
        if e >= thr:
            if m == m_lo:
                raise StopReport("%s: threshold already met at m_lo (%r)" % (kind, lam))
            l0, m0 = lam, m
            break
    if l0 is None:
        e, ex = P.effect(kind, native)
        rec["probe_table"].append(dict(m=None, value=native, effect=e, native_ceiling=True, **ex))
        if e >= thr:
            raise StopReport("%s: only the native ceiling meets the threshold (l0 = ceiling, 6 levels would coincide)" % kind)
        raise StopReport("%s: not resolvable within the ceiling (effect %.4g < %.4g at the native ceiling)" % (kind, e, thr))
    rec.update(l0=l0, l0_m=m0)
    # candidates l0 <= lambda_m < native, then native itself
    cands = [(m0, l0, rec["probe_table"][-1]["effect"], rec["probe_table"][-1])]
    rec["candidates_table"] = [cands[0][3]]
    geom = kind in V.GEOM_KINDS
    crossed = geom and cands[0][2] > P.W / 4.0

    def cand(mm, val):
        nonlocal crossed
        e, ex = P.effect(kind, val, strict=not crossed)        # strict up to and including the first crossing
        row = dict(m=mm, value=val, effect=e, **ex)
        if mm is None:
            row["native_ceiling"] = True
        if crossed:
            row["record_only_above_first_crossing"] = True
        elif geom and e > P.W / 4.0:
            crossed = True
        cands.append((mm, val, e, row))
        rec["candidates_table"].append(row)
    m = m0 + 1
    while ladder(m) < native:
        cand(m, ladder(m))
        m += 1
    cand(None, native)
    l_ceil, src = native, "native ceiling (plan §4.5)"
    if kind in V.GEOM_KINDS:
        lim = P.W / 4.0
        for idx, c in enumerate(cands):
            if c[2] > lim:
                if idx == 0:
                    raise StopReport("%s: l0 already has d_bar > W/4 (l_ceil < l0)" % kind)
                l_ceil = cands[idx - 1][1]
                src = "d_bar > W/4 = %.1f px first at %r (d_bar %.4g px); l_ceil = previous candidate" % (lim, c[1], c[2])
                break
    rec.update(l_ceil=l_ceil, l_ceil_source=src)
    log("  %s: l0 = %.6g (m=%d), l_ceil = %.6g (%s), %d probe + %d candidate evaluations" % (
        kind, l0, m0, l_ceil, src, len(rec["probe_table"]), len(cands)))
    return rec


def probe_l0(P, kind, table):
    """record only (plan §4.4): the v2 §4.4 ladder probe, every rung below the native ceiling PLUS the native ceiling
    itself (as v2 evaluates it), appended to `table` row by row so a partial table survives an error.
    l0 = first rung whose effect meets the threshold. A rung that raises in the strict d_bar mode is re-evaluated with
    strict=False and marked; a rung that still raises is recorded with its error. -> (l0, note, thr, native)"""
    native = P.blur_ceil if kind == "blur" else V.NATIVE_CEIL[kind]
    thr = P.threshold(kind)
    m_hi = int(math.floor(4.0 * math.log2(native)))
    m_lo = m_hi - 4 * V.LADDER_OCTAVES_BELOW
    rungs = [(m, ladder(m)) for m in range(m_lo, m_hi + 1) if ladder(m) < native] + [(None, native)]
    l0, note = None, None
    for m, lam in rungs:
        row = dict(m=m, value=lam, native_ceiling_rung=m is None)
        try:
            try:
                e, ex = P.effect(kind, lam)
            except Exception:
                if kind not in V.GEOM_KINDS:              # strict only has a meaning for d_bar (geometric kinds)
                    raise
                e, ex = P.effect(kind, lam, strict=False)
                row["strict_failed"] = True
            row.update(effect=e, **ex)
            if l0 is None and e >= thr:
                l0 = lam
                note = "threshold already met at m_lo" if m == m_lo else None
        except Exception:
            row["error"] = traceback.format_exc()[-800:]
        table.append(row)
    if l0 is None:
        note = "threshold not met up to and including the native ceiling"
    return l0, note, thr, native


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=list(V.SCENES))
    ap.add_argument("--rebuild-selftest", action="store_true")
    a = ap.parse_args()
    scene = a.scene
    t0 = time.time()
    lock = V.P(scene, "levels.lock.json")
    import fcntl                                          # one instance per scene (C3 re1/re2): the guard is taken
    os.makedirs(os.path.join(V.WS, "logs", "env"), exist_ok=True)   # FIRST and held to exit; the lock check follows
    _guard = open(os.path.join(V.WS, "logs", "env", ".s03_50_levels_%s.instance" % scene), "w")
    try:
        fcntl.flock(_guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("REFUSED: another s03_50_levels.py instance runs for %s" % scene)
    if os.path.exists(lock):                              # under the guard: no other run can create it from here on
        sys.exit("REFUSED: %s exists (levels are frozen)" % lock)
    log = lambda s: print(s, flush=True)
    out = {"scene": scene, "rule": "EXPERIMENT_PLAN §4.2 (fr3 levels copied, F4, S02-14) + §4.4 record-only probe",
           "start": V.now_iso(), "host": V.host(), "kinds": {}, "failures": [], "ok": False}
    gdir = os.path.join(V.scene_dir(scene), GROUP)
    P = None
    try:
        src_sha = V.sha256_file(V.FR3_LEVELS_SRC)
        out["source"] = {"path": os.path.relpath(V.FR3_LEVELS_SRC, V.VAMR), "sha256": src_sha,
                         "expected_sha256": V.FR3_LEVELS_SHA256}
        if src_sha != V.FR3_LEVELS_SHA256:
            raise StopReport("fr3 levels.json sha256 %s != %s (plan §4.2)" % (src_sha, V.FR3_LEVELS_SHA256))
        SRC = V.read_json(V.FR3_LEVELS_SRC)
        if os.path.exists(gdir):
            if not a.rebuild_selftest:
                raise StopReport("%s exists (use --rebuild-selftest)" % gdir)
            V.make_writable_tree(gdir)
            shutil.rmtree(gdir)
        P = Prober(scene)
        P.blur_ceil, n_rgb = blur_ceiling(scene)
        out.update(g_bar=P.gbar, g_per_probe_frame=P.g_per, geom_threshold_px=P.geom_thr, W=P.W, W_over_4=P.W / 4.0,
                   n_train=P.ctx["n_train"], probe_positions=P.pos, probe_frames=[f["rgb"] for f in P.frames],
                   blur_native_ceiling_s=P.blur_ceil, blur_ceiling_source="median diff of raw_tum/rgb.txt (%d rows)" % n_rgb)
        log("%s: g_bar = %.4f DN/px, geometric threshold %.5f px, W/4 = %.1f, blur ceiling %r s, probe positions %s" % (
            scene, P.gbar, P.geom_thr, P.W / 4.0, P.blur_ceil, P.pos))
        for kind in V.REPLICA_KINDS:
            src_lv = SRC["kinds"][kind]["levels"]
            lv = list(src_lv)
            rec = {"unit": V.UNIT_LONG[kind], "levels": lv, "levels_source": "fr3 levels.json kinds.%s.levels" % kind,
                   "source_r": SRC["kinds"][kind].get("r")}
            out["kinds"][kind] = rec                       # partial record survives a stop
            eq = len(lv) == V.N_LEVELS and len(src_lv) == V.N_LEVELS and all(
                type(x) is float and x == y for x, y in zip(lv, src_lv))
            rec["equal_to_source_elementwise"] = eq
            native = P.blur_ceil if kind == "blur" else V.NATIVE_CEIL[kind]
            rec["native_ceiling"] = native
            fails = []
            if not eq:
                fails.append("levels differ from the fr3 source element by element")
            rec["equal_to_V_REPLICA_LEVELS"] = tuple(lv) == tuple(V.REPLICA_LEVELS[kind])
            if not rec["equal_to_V_REPLICA_LEVELS"]:
                fails.append("levels differ from v2_common.REPLICA_LEVELS (run-spec bound, C5)")
            if any(v > native for v in lv):
                fails.append("a level exceeds the native ceiling %r" % native)
            if any(b <= a_ for a_, b in zip(lv, lv[1:])) or len(set(lv)) != V.N_LEVELS:
                fails.append("levels not 6 strictly increasing distinct values")
            # ---- record only (plan §4.4): never changes the levels, never stops ----
            ro = rec["record_only"] = {"threshold_rule": "RMS(I'-I) >= 0.5 DN" if kind in V.IMAGE_KINDS
                                       else "d_bar >= 0.5/g_bar px", "probe_table": [], "level_effects": []}
            try:                                           # partial tables stay in `ro` if anything below raises
                l0, note, thr, _ = probe_l0(P, kind, ro["probe_table"])
                ro.update(threshold=thr, replica_l0=l0, probe_note=note)
                for v in lv:
                    e, ex = P.effect(kind, v, strict=False)
                    ro["level_effects"].append(dict(level=v, effect=e, **ex))
                chk = ro["level_effects"]
                ro["w_over_4_crossed"] = (any(c["effect"] > P.W / 4.0 for c in chk) if kind in V.GEOM_KINDS else None)
                ro["levels_below_threshold"] = [c["level"] for c in chk if not c["effect"] >= thr]
            except Exception:
                ro["error"] = traceback.format_exc()[-2000:]
            if fails:
                rec["failures"] = fails
                raise StopReport("%s: %s" % (kind, fails))
            hashes, dirs, clamped = [], [], []
            for v in lv:
                cdir, man = VC.build_condition(scene, [(kind, v)], 0, group=GROUP, log=log)
                rec.setdefault("k0_condition_dirs_built", []).append(os.path.relpath(cdir, V.WS))
                ih, _ = V.input_hash(cdir, "fixed", 0, 0)
                hashes.append(ih)
                dirs.append(os.path.relpath(cdir, V.WS))
                if kind == "blur":
                    with np.load(os.path.join(cdir, "pert.npz")) as z:
                        clamped.append(int(np.asarray(z["blur__n_time_clamped"]).sum()))
            rec.update(input_hash_k0_fixed=hashes, k0_condition_dirs=dirs)
            if len(set(hashes)) != len(hashes):
                raise StopReport("%s: two levels have the same k=0 input hash" % kind)
            if kind == "blur":
                rec["selftest_n_time_clamped"] = clamped
                if any(clamped):
                    raise StopReport("blur: n_time_clamped != 0 in a selftest condition %s (plan §4.3)" % clamped)
            log("  %s levels %s (= fr3, element-wise), Replica l0 (record) %s" % (
                kind, lv, rec.get("record_only", {}).get("replica_l0")))
        out["ok"] = set(out["kinds"]) == set(V.REPLICA_KINDS)
    except StopReport as e:
        out["failures"].append(str(e))
    except Exception:
        out["failures"].append(traceback.format_exc()[-4000:])
    finally:
        if P is not None:
            try:
                P.pool.close()
                P.pool.join()
            except Exception:
                out["ok"] = False
                out["failures"].append("pool shutdown: " + traceback.format_exc()[-1000:])
    try:
        out["end"] = V.now_iso()
        out["wall_s"] = round(time.time() - t0, 1)
        S = V.load_scene(scene)
        out["split_lock_sha256"] = S["split_lock_sha256"]
        out["norm_json_sha256"] = V.sha256_file(V.P(scene, "norm.json"))
        out["generator_sha256"] = V.script_hashes()
        if not out["ok"]:                                 # partial selftest dirs stay for inspection; a rerun needs
            out["selftest_dirs_left"] = sorted(               # --rebuild-selftest (removes them first); from the records
                d for r in out["kinds"].values() for d in r.get("k0_condition_dirs_built", []))   # (no traversal)
    except Exception:
        out["ok"] = False
        out["failures"].append("epilogue: " + traceback.format_exc()[-2000:])
    path = V.P(scene, "levels.json")
    ok = out["ok"]
    out["ok"] = False                                     # levels.json says ok=true only once the lock exists
    try:
        if os.path.exists(path):
            os.chmod(path, 0o644)
        V.write_json(path, out)
    except Exception:
        print("levels %s NOT OK: levels.json write failed:\n%s" % (scene, traceback.format_exc()[-2000:]))
        sys.exit(3)
    if ok:
        created = False
        try:
            if os.path.exists(lock):                      # defensive (cannot happen under the guard): never touch
                raise FileExistsError(lock)               # levels.json or a lock this run did not create
            out["ok"] = True
            V.write_json(path, out, readonly=True)
            created = True                                # lock absent under the guard: a lock file there is this run's
            V.write_lock(lock, [path], {"scene": scene, "split_lock_sha256": out["split_lock_sha256"],
                                        "norm_json_sha256": out["norm_json_sha256"]})
            print("levels %s OK -> levels.json + levels.lock.json (%.0f s)" % (scene, out["wall_s"]))
            sys.exit(0)
        except Exception:
            out["ok"] = False
            out["failures"].append("lock write: " + traceback.format_exc()[-2000:])
            try:
                if created:
                    if os.path.exists(lock):
                        os.chmod(lock, 0o644)
                        os.remove(lock)
                    os.chmod(path, 0o644)
                    V.write_json(path, out)
            except Exception:
                out["failures"].append("cleanup: " + traceback.format_exc()[-1000:])
    print("levels %s NOT OK: %s" % (scene, out["failures"]))
    sys.exit(3)

if __name__ == "__main__":
    main()

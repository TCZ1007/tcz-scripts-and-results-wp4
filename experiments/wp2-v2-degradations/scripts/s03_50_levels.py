#!/usr/bin/env python
"""Start probe, ceilings and coarse levels (EXPERIMENT_PLAN §4.4-§4.6; option A, orchestrator O1) -> data/<scene_dir>/levels.json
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


def make_levels(l0, lc):
    r = (lc / l0) ** (1.0 / 5.0)
    x = [l0] + [l0 * (lc / l0) ** (j / 5.0) for j in range(1, 5)] + [lc]
    lv = [V.ceil3(x[0])] + [V.round3(v) for v in x[1:5]] + [V.floor3(x[5])]
    return x, lv, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=["fr1", "fr3"])
    ap.add_argument("--kinds", default=",".join(V.KINDS))
    ap.add_argument("--rebuild-selftest", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="write logs/data/<scene>_levels_dryrun_<ts>.json only; no levels.json/lock")
    a = ap.parse_args()
    scene = a.scene
    t0 = time.time()
    lock = V.P(scene, "levels.lock.json")
    if os.path.exists(lock):
        sys.exit("REFUSED: %s exists (levels are frozen)" % lock)
    kinds = [k for k in a.kinds.split(",") if k]
    log = lambda s: print(s, flush=True)
    out = {"scene": scene, "rule": "EXPERIMENT_PLAN §4.4-§4.6, option A (O1)", "start": V.now_iso(), "host": V.host(),
           "kinds": {}, "failures": [], "ok": False}
    gdir = os.path.join(V.scene_dir(scene), GROUP)
    P = None
    try:
        if os.path.exists(gdir):
            if not a.rebuild_selftest:
                raise StopReport("%s exists (use --rebuild-selftest)" % gdir)
            V.make_writable_tree(gdir)
            shutil.rmtree(gdir)
        P = Prober(scene)
        P.blur_ceil, n_rgb = blur_ceiling(scene)
        out.update(g_bar=P.gbar, g_per_probe_frame=P.g_per, geom_threshold_px=P.geom_thr, W=P.W, W_over_4=P.W / 4.0,
                   n_train=P.ctx["n_train"], probe_positions=P.pos, probe_frames=[f["rgb"] for f in P.frames],
                   blur_native_ceiling_s=P.blur_ceil, blur_ceiling_source="median diff of raw rgb.txt (%d rows)" % n_rgb)
        log("%s: g_bar = %.4f DN/px, geometric threshold %.5f px, W/4 = %.1f, probe positions %s" % (
            scene, P.gbar, P.geom_thr, P.W / 4.0, P.pos))
        for kind in kinds:
            if kind == "stride":
                n = P.ctx["n_train"]
                kept = {str(s): [len(VP.stride_keep(n, s, k)) for k in range(V.STRIDE_MAX_K + 1)] for s in V.STRIDE_LEVELS}
                rec = {"unit": V.UNIT_LONG[kind], "l0": 2, "levels": list(V.STRIDE_LEVELS), "l_ceil": V.STRIDE_LEVELS[-1],
                       "n_kept_per_k0..3": kept}
                if any(min(v) < 2 for v in kept.values()):
                    raise StopReport("stride: some level keeps < 2 frames for k <= 3: %s" % kept)
            else:
                rec = {}
                out["kinds"][kind] = rec                   # partial record survives a stop (plan §4.4)
                probe_kind(P, kind, log, rec)
                x, lv, r = make_levels(rec["l0"], rec["l_ceil"])
                rec.update(r=r, x_unrounded=x, levels=lv, rounding=["ceil3", "round3", "round3", "round3", "round3", "floor3"])
                chk = []
                for v in lv:
                    e, ex = P.effect(kind, v)
                    chk.append(dict(level=v, effect=e, **ex))
                rec["recheck"] = chk
                fails = []
                if chk[0]["effect"] < rec["threshold"]:
                    fails.append("l_0 effect %.4g < threshold %.4g" % (chk[0]["effect"], rec["threshold"]))
                if any(v > rec["native_ceiling"] for v in lv):
                    fails.append("a level exceeds the native ceiling")
                if kind in V.GEOM_KINDS and any(c["effect"] > P.W / 4.0 for c in chk):
                    fails.append("a level has d_bar > W/4")
                if fails:
                    rec["failures"] = fails
                    out["kinds"][kind] = rec
                    raise StopReport("%s: re-check after rounding failed: %s" % (kind, fails))
            lv = rec["levels"]
            if len(lv) != V.N_LEVELS or any(b <= a_ for a_, b in zip(lv, lv[1:])) or len(set(lv)) != V.N_LEVELS:
                out["kinds"][kind] = rec
                raise StopReport("%s: levels not 6 strictly increasing distinct values: %s" % (kind, lv))
            hashes, dirs = [], []
            for v in lv:
                cdir, man = VC.build_condition(scene, [(kind, v)], 0, group=GROUP, log=log)
                ih, _ = V.input_hash(cdir, "fixed", 0, 0)
                hashes.append(ih)
                dirs.append(os.path.relpath(cdir, V.WS))
            rec.update(input_hash_k0_fixed=hashes, k0_condition_dirs=dirs)
            if len(set(hashes)) != len(hashes):
                out["kinds"][kind] = rec
                raise StopReport("%s: two levels have the same k=0 input hash" % kind)
            out["kinds"][kind] = rec
            log("  %s levels %s (r = %s)" % (kind, lv, rec.get("r")))
        out["ok"] = set(out["kinds"]) == set(V.KINDS)
        if not out["ok"]:
            out["failures"].append("not all 8 kinds done (partial run: %s)" % kinds)
    except StopReport as e:
        out["failures"].append(str(e))
    except Exception:
        out["failures"].append(traceback.format_exc()[-4000:])
    finally:
        if P is not None:
            P.pool.close()
            P.pool.join()
    out["end"] = V.now_iso()
    out["wall_s"] = round(time.time() - t0, 1)
    S = V.load_scene(scene)
    out["split_lock_sha256"] = S["split_lock_sha256"]
    out["norm_json_sha256"] = V.sha256_file(V.P(scene, "norm.json"))
    out["generator_sha256"] = V.script_hashes()
    if a.dry_run:
        out["dry_run"] = True
        path = os.path.join(V.LOGS_DATA, "%s_levels_dryrun_%s.json" % (scene, time.strftime("%Y%m%d_%H%M%S")))
        V.write_json(path, out)
        print("levels %s DRY RUN ok=%s failures=%s -> %s" % (scene, out["ok"], out["failures"], os.path.relpath(path, V.WS)))
        sys.exit(0 if out["ok"] else 3)
    path = V.P(scene, "levels.json")
    if os.path.exists(path):
        os.chmod(path, 0o644)
    V.write_json(path, out, readonly=out["ok"])
    if out["ok"]:
        V.write_lock(lock, [path], {"scene": scene, "split_lock_sha256": out["split_lock_sha256"],
                                    "norm_json_sha256": out["norm_json_sha256"]})
        print("levels %s OK -> levels.json + levels.lock.json (%.0f s)" % (scene, out["wall_s"]))
        sys.exit(0)
    print("levels %s NOT OK: %s" % (scene, out["failures"]))
    sys.exit(3)


if __name__ == "__main__":
    main()

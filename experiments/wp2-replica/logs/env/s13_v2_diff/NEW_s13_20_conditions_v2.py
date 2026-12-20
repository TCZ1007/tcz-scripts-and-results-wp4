#!/usr/bin/env python
"""wp2-replica s13 (2026-12-07): production conditions of the plan revision V2 fine runs + their selftest record. CPU only.
  python scripts/s13_20_conditions_v2.py build [--parallel N] [--workers W] [--dev]
        every condition of the V2 run list (v2_queue.runlist("s14"): 60 runs -> 50 condition directories, blur shares one
        directory for k 0/1) through the queue's own make stage v2_queue.make_condition (build with s03_60_make_condition.py
        if absent, check with s03_70_check_condition.py, record logs/data/cond_checks/<host>/<cond>.json); the ctl_v2
        controls reuse <scene>_clean (built in s05). N conditions at a time, each with W image workers (V2_WORKERS,
        v2_cond.n_workers; default 4 x 6). Refused outside the va workspace unless --dev (check records then go to
        cond_checks/dev/). -> logs/data/s13_conditions_v2_build.json
  python scripts/s13_20_conditions_v2.py check [--rebuild]
        V2 selftest (plan revision V2 §3.4, §3.2 C4) over the 50 production directories, read-only: manifest = this
        condition (scene, kind, level, k, group 'conditions'), passing check record for the current manifest, requested
        level == V2 level, realized l_hat recorded, blur n_time_clamped == 0, 150 training frames kept; record-only: image
        RMS DN (pert_stats), training RGB files identical to the clean frame (sha256 of the condition's rgb/<f>.png ==
        the sha256 of ../../frames/rgb/<f>.png recorded by the clean condition <scene>_clean, which lists all 200 frames);
        C4: the 60 fixed-arm input hashes (seeds k, k) are distinct and differ from every OTHER existing main run's recorded
        input hash. --rebuild: one condition per kind (room0, smallest V2 level, k 0) rebuilt into data/room0/selftest_v2_rebuild/
        must give the same files_sha256 and referenced clean files as production, by the same generator (determinism).
        -> logs/data/s13_selftest_v2.json; exit 0 iff every gate passes.
"""
import argparse
import concurrent.futures as cf
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_runs as R  # noqa: E402

REBUILD_GROUP = "selftest_v2_rebuild"


def v2_specs():
    specs = [R.parse_run_id(r) for r in Q.runlist("s14")]
    conds = {}
    for sp in specs:
        conds.setdefault(sp["cond_rel"], sp)
    return specs, conds


def host_tag(dev=False):
    """'va' in the production workspace; 'dev' in a development copy only with --dev (refused otherwise)"""
    try:
        return R.host_key()
    except RuntimeError:
        if dev:
            return "dev"
        raise SystemExit("REFUSED: not the va workspace (use --dev for a development copy)")


def cmd_build(a):
    specs, conds = v2_specs()
    if len(specs) != 60 or len(conds) != 50:
        raise SystemExit("REFUSED: V2 run list gives %d runs / %d conditions, plan revision V2 §4.1: 60 / 50" % (
            len(specs), len(conds)))
    ts = time.strftime("%Y%m%d_%H%M%S")
    os.makedirs(V.LOGS_DATA, exist_ok=True)
    log = os.path.join(V.LOGS_DATA, "s13_conditions_v2_build_%s.log" % ts)
    host = host_tag(a.dev)
    os.environ["V2_WORKERS"] = str(int(a.workers))          # inherited by every s03_60 build (v2_cond.n_workers)
    t0 = time.time()
    res = {}
    with cf.ThreadPoolExecutor(max_workers=a.parallel) as ex:
        fut = {ex.submit(Q.make_condition, sp, host, log): rel for rel, sp in sorted(conds.items())}
        for f in cf.as_completed(fut):
            rel = fut[f]
            try:
                ok, why = f.result()
            except Exception as e:                                  # reported, never hidden
                ok, why = False, "exception %r" % e
            res[rel] = {"ok": bool(ok), "why": why}
            print("%s %s %s" % ("OK  " if ok else "FAIL", rel, why), flush=True)
    out = {"n_conditions": len(conds), "n_ok": sum(1 for r in res.values() if r["ok"]), "results": res, "host": host,
           "log": os.path.relpath(log, V.WS), "wall_s": round(time.time() - t0, 1), "parallel": a.parallel,
           "workers_per_build": a.workers,
           "time": V.now_iso(), "levels_v2_lock_sha256": {sc: V.sha256_file(V.P(sc, V.LEVELS_V2_LOCK)) for sc in R.SCENE_SHORT}}
    V.write_json(os.path.join(V.LOGS_DATA, "s13_conditions_v2_build.json"), out)
    print("built/checked %d/%d V2 conditions in %.0f s" % (out["n_ok"], out["n_conditions"], out["wall_s"]))
    sys.exit(0 if out["n_ok"] == out["n_conditions"] else 1)


_CLEAN_RGB = {}


def clean_rgb_sha(scene):
    """{frame file name: sha256} of all 200 clean RGB frames, from the clean condition's manifest (it references them all)"""
    if scene not in _CLEAN_RGB:
        m = V.read_json(os.path.join(V.scene_dir(scene), "conditions", "%s_clean" % scene, "CONDITION_MANIFEST.json"))
        _CLEAN_RGB[scene] = {os.path.basename(p): s for p, s in m["referenced_clean_files_sha256"].items()
                             if "/frames/rgb/" in p}
    return _CLEAN_RGB[scene]


def identical_frames(man, scene):
    """number of the condition's own training RGB files whose sha256 equals the clean frame of the same name"""
    clean = clean_rgb_sha(scene)
    own = {os.path.basename(p): s for p, s in man["files_sha256"].items() if p.startswith("rgb/")}
    missing = [n for n in own if n not in clean]
    if missing:
        raise RuntimeError("clean frame sha256 missing for %s" % missing[:3])
    return sum(1 for n, s in own.items() if clean[n] == s), len(own)


def hash_with_seeds(rec, k):
    r = dict(rec, arm=V.V2_ARM, seeds=[int(k), int(k)])
    return V.sha256_bytes(V.canon_json(r).encode())


def cmd_check(a):
    specs, conds = v2_specs()
    host = host_tag()
    errs, rows = [], []
    recs = {}
    for rel, sp in sorted(conds.items()):
        d = os.path.join(V.WS, rel)
        (kind, lv), = sp["comps"]
        row = {"cond": rel, "scene": sp["scene"], "kind": kind, "level": lv}
        mp = os.path.join(d, "CONDITION_MANIFEST.json")
        if not os.path.exists(mp):
            errs.append("%s: no CONDITION_MANIFEST.json" % rel)
            rows.append(row)
            continue
        man = V.read_json(mp)
        sp_p = os.path.join(d, "pert_stats.json")
        if not os.path.exists(sp_p):
            errs.append("%s: no pert_stats.json" % rel)
            rows.append(row)
            continue
        st = V.read_json(sp_p)
        c = st["components"][kind]
        comp = man["components"][0]
        k_ok = (not man["k_matters"]) or man["k"] == sp["k"]
        ident = (man["name"] == sp["cond_name"] and man["scene"] == sp["scene"] and man["group"] == "conditions" and
                 not man["selftest"] and not man["negative_control"] and man["hooks"] is None and len(man["components"]) == 1
                 and comp["kind"] == kind and float(comp["level"]) == float(lv) and k_ok)
        chk_p = os.path.join(V.LOGS_DATA, "cond_checks", host, sp["cond_name"] + ".json")
        chk = V.read_json(chk_p) if os.path.exists(chk_p) else {}
        chk_ok = bool(chk.get("ok") and chk.get("manifest_sha256") == V.sha256_file(mp))
        n_same, n_rgb = identical_frames(man, sp["scene"]) if kind in V.IMAGE_KINDS else (None, None)
        row.update({"manifest_identity_ok": ident, "check_record_ok": chk_ok, "request": c["request"], "l_hat": c["l_hat"],
                    "request_equals_level": float(c["request"]) == float(lv), "n_train_kept": man["n_train_kept"],
                    "n_time_clamped": c.get("n_time_clamped"), "image_rms_dn_all_train": st.get("image_rms_dn_all_train"),
                    "stage_rms_dn_mean_over_frames": c.get("stage_rms_dn_mean_over_frames"),
                    "mean_blur_px": c.get("mean_blur_px_mean_over_frames"), "d_bar_px": c.get("d_bar_px_all_train"),
                    "n_rgb_identical_to_clean": n_same, "n_rgb_files": n_rgb, "manifest_sha256": V.sha256_file(mp),
                    "levels_lock_sha256_in_manifest": man.get("levels_lock_sha256")})
        for key, good in (("manifest_identity_ok", ident), ("check_record_ok", chk_ok),
                          ("request_equals_level", row["request_equals_level"]), ("n_train_kept", man["n_train_kept"] == 150),
                          ("l_hat finite", R.finite(c["l_hat"]) and c["l_hat"] > 0)):
            if not good:
                errs.append("%s: %s" % (rel, key))
        if kind == "blur" and c.get("n_time_clamped") != 0:
            errs.append("%s: blur n_time_clamped %r != 0 (plan §4.3)" % (rel, c.get("n_time_clamped")))
        recs[rel] = V.input_hash(d, V.V2_ARM, 0, 0)[1]
        rows.append(row)
    # C4: input hashes of the 60 runs (one file record per condition, seeds (k, k))
    hashes = {}
    for sp in specs:
        if sp["cond_rel"] in recs:
            hashes[sp["run_id"]] = hash_with_seeds(recs[sp["cond_rel"]], sp["k"])
    known = {}                                                  # every main run's recorded input hash -> all its run ids
    import v2_results as RS
    for it in RS.collect(None, None, role="main"):
        for att in it["attempts"]:
            mp_ = os.path.join(R.run_dir(it["spec"], att), "run_meta.json")
            if os.path.exists(mp_):
                h = V.read_json(mp_).get("input_hash")
                if h:
                    known.setdefault(h, set()).add(it["spec"]["run_id"])
    dup_internal = len(set(hashes.values())) != len(hashes)
    clash = sorted((rid, sorted(known[h] - {rid})) for rid, h in hashes.items() if known.get(h, set()) - {rid})
    if dup_internal:
        errs.append("C4: two V2 runs have the same input hash")
    if clash:
        errs.append("C4: V2 runs with the input of an existing run: %s" % clash[:5])
    if len(hashes) != 60:
        errs.append("C4: %d of 60 run input hashes computed" % len(hashes))
    rebuild = None
    if a.rebuild:
        rebuild = []
        for kind in V.REPLICA_KINDS:
            lv = V.REPLICA_LEVELS_V2[kind][0]
            sp = R.make_spec("room0", [(kind, lv)], 0, V.V2_ARM)
            prod = V.read_json(os.path.join(V.WS, sp["cond_rel"], "CONDITION_MANIFEST.json"))
            tgt = os.path.join(V.scene_dir("room0"), REBUILD_GROUP, sp["cond_name"])
            if not os.path.exists(os.path.join(tgt, "CONDITION_MANIFEST.json")):
                r = subprocess.run([sys.executable, os.path.join(HERE, "s03_60_make_condition.py"), "room0", "--comp",
                                    "%s=%r" % (kind, lv), "--k", "0", "--group", REBUILD_GROUP], cwd=V.WS,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   universal_newlines=True)
                if r.returncode != 0:
                    errs.append("rebuild %s failed: %s" % (sp["cond_name"], r.stdout[-500:]))
                    continue
            rb = V.read_json(os.path.join(tgt, "CONDITION_MANIFEST.json"))
            same = (rb["files_sha256"] == prod["files_sha256"] and
                    rb["referenced_clean_files_sha256"] == prod["referenced_clean_files_sha256"] and
                    rb["generator_sha256"] == prod["generator_sha256"])
            rebuild.append({"cond": sp["cond_name"], "files_equal": same, "n_files": len(rb["files_sha256"])})
            if not same:
                errs.append("rebuild %s differs from production (determinism)" % sp["cond_name"])
    out = {"ok": not errs, "errors": errs, "n_conditions": len(rows), "n_runs_hashed": len(hashes), "conditions": rows,
           "run_input_hashes": hashes, "c4_distinct": not dup_internal, "c4_clash_with_existing": clash,
           "n_existing_main_hashes": len(known), "rebuild": rebuild, "host": host, "time": V.now_iso(),
           "levels_v2_lock_sha256": {sc: V.sha256_file(V.P(sc, V.LEVELS_V2_LOCK)) for sc in R.SCENE_SHORT},
           "rule": "plan revision V2 §3.2 C4, §3.4 item 4; frozen plan §4.3 (blur n_time_clamped = 0)"}
    V.write_json(os.path.join(V.LOGS_DATA, "s13_selftest_v2.json"), out)
    print("V2 selftest: %d conditions, %d run hashes, errors %d -> logs/data/s13_selftest_v2.json" % (
        len(rows), len(hashes), len(errs)))
    for e in errs[:20]:
        print("  ERROR " + e)
    sys.exit(0 if not errs else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build")
    p.add_argument("--parallel", type=int, default=4)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--dev", action="store_true")
    p = sub.add_parser("check")
    p.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()
    {"build": cmd_build, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    main()

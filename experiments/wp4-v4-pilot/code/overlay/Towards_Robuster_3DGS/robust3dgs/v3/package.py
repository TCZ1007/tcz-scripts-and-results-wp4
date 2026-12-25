"""P-gen packager of the WP4 v3 new protocol (DECISIONS K4, N2, N3, N8, N13; P-gen may read GT, it is never part of a method).

    python -m robust3dgs.v3.package pool   --scene fr1 --wp2-scene-dir <WP2 data/fr1_desk> --pkg-root <wp4v3/data/pkg>
    python -m robust3dgs.v3.package cell   --scene fr1 --cond-dir <condition folder> --wp2-scene-dir D --pkg-root R
    python -m robust3dgs.v3.package cinput --scene fr1 --cond-dir <condition folder> --wp2-scene-dir D --pkg-root R --k K
    python -m robust3dgs.v3.package ypkg   --scene fr1 --n-cell <cell> --solve-dir <traj dir> --pkg-root R --name <pkg name>
                                           [--cloud y|x]
    python -m robust3dgs.v3.package verify --pkg <pkg-root>/<scene>/<name> --wp2-scene-dir D

Layout (N2): <pkg-root>/<scene>/frames_train/{rgb,depth}/<ts>.png (+ POOL_MANIFEST.json): byte copies of the scene's
training frames only.  <pkg-root>/<scene>/<name>/train/: transforms.json (training frames only, time order;
transform_matrix = T_cell . c2w_gl(pose) in float32 torch as WP2's apply_T_poses; file paths ../../frames_train/...;
val_filenames = test_filenames = [first training frame]; applied_transform = T_cell; ply_file_path sparse_pc.ply), X.npz
(X metric OpenCV float64, names, timestamps), norm_cell.json (K4), sparse_pc.ply (N8), PKG_MANIFEST.json (+ Y.npz for a Y
package).  No symlink.  <name>/score/ (N cells only, read by P-score only): heldout.npz (val/test names and metric G,
training G), score_pkg.json (paths and sha256 of the reference frames).
Round-4 pilot (FROZEN_RULES_v4_pose.md section 9): image kinds (exposure, blur) are packaged too.  Such a cell gets its
own pool <pkg-root>/<scene>/frames_train__<cell>/ (its degraded training RGB, checked against CONDITION_MANIFEST.json,
plus the clean registered depth), its transforms.json points there and its cloud is built from those colours (as WP2's
sparse_pc.ply); every package records the pool it reads (PKG_MANIFEST 'pool'); score/score_pkg.json also records the
condition folder for the scorer's extra exposure score I-inj.  Y packages may come from the P-solve modes b3 / e1.
Kinds: N = a condition folder (cell = folder name; Clean and drift folders once per scene); C = N13 first frame restored
(<cond base>_k<k>_C, norm copied from the N cell); Y = solved trajectory (<cond base>_k<k>_<robust|robust_ks>, cloud from Y;
--cloud x = robust_origpc: Y poses with the N cell's cloud from X).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from robust3dgs.v3 import proto as PR

CODE_ID = "robust3dgs.v3.package"
GL_FLIP4 = np.diag([1.0, -1.0, -1.0, 1.0])
FRAMES_REL = "../../" + PR.POOL_DIR + "/"


# ------------------------------------------------------------------------------------------------ K4 normalisation
def cell_norm(X_cv: np.ndarray) -> Tuple[np.ndarray, float]:
    """K4: WP2's s03_20_norm computation (v2_cond.compute_norm of the bundle copy: auto_orient_and_center_poses(
    poses_gl_float32, method='up', center_method='poses'), s = 1/max|t'|) applied to the cell's input X (time order)."""
    _, VC, _ = PR.wp2gen()
    T, s, _ = VC.compute_norm(np.asarray(X_cv, dtype=np.float64))
    return np.asarray(T, dtype=np.float32), float(s)


def norm_doc(T: np.ndarray, s: float, X: np.ndarray, src: Dict) -> Dict:
    T = np.asarray(T, dtype=np.float32)
    return {"T": [[float(x) for x in r] for r in T], "T_float32_hex": T.tobytes().hex(), "scale": float(s),
            "scale_repr": repr(float(s)), "X_sha256": PR.arr_sha(X), "source": src,
            "method": "v2_cond.compute_norm (bundle wp2gen copy) on the cell's input X, time order (DECISIONS K4)",
            "code_sha256": {"package.py": PR.sha256_file(__file__),
                            "wp2gen/v2_cond.py": PR.sha256_file(PR.bundle_root() / "wp2gen" / "v2_cond.py")}}


def load_norm_cell(path) -> Tuple[np.ndarray, float]:
    d = PR.read_json(path)
    T = np.array(d["T"], dtype=np.float32)
    if T.tobytes().hex() != d["T_float32_hex"] or float(d["scale_repr"]) != d["scale"]:
        raise RuntimeError("norm_cell.json %s: T or scale does not match its own hex / repr" % path)
    return T, float(d["scale"])


# ------------------------------------------------------------------------------------------------ transforms / cloud
def scene_matrices(T34: np.ndarray, c2w_cv: np.ndarray) -> np.ndarray:
    """float32 (n,4,4): T . c2w_gl, one torch float32 batch (WP2 v2_cond.apply_T_poses of the bundle copy)."""
    _, VC, _ = PR.wp2gen()
    return VC.apply_T_poses(T34, np.asarray(c2w_cv, dtype=np.float64) @ GL_FLIP4)


def intrinsics_of(tf: Dict) -> Dict:
    return {"fx": tf["fl_x"], "fy": tf["fl_y"], "cx": tf["cx"], "cy": tf["cy"], "w": int(tf["w"]), "h": int(tf["h"])}


def depth_names(pool: Path, names: List[str]) -> List[str]:
    """registered depth file of each training RGB (the depth timestamp differs from the RGB one): from POOL_MANIFEST.json."""
    m = {r["rgb"]: r["depth"] for r in PR.read_json(Path(pool) / "POOL_MANIFEST.json")["frames"]}
    return [m[n] for n in names]


def frames_rel(pool: Path) -> str:
    """round-4 pilot: file paths of a package point into its own pool (the scene's pool, or an image-kind cell's pool)."""
    return "../../" + Path(pool).name + "/"


def pool_of(pkg_root: Path, scene: str, man: Dict) -> Path:
    """round-4 pilot: the frame pool a package reads (manifest key 'pool'; round-3 packages: the scene's pool)."""
    return Path(pkg_root) / scene / safe_name(man.get("pool", PR.POOL_DIR))


def make_transforms(T34, poses_cv, names: List[str], intr: Dict, dnames: List[str], rel: str = FRAMES_REL) -> Dict:
    """training-only transforms.json (N2): names 'rgb/<ts>.png' in time order, their registered depth files of the pool."""
    M = scene_matrices(T34, poses_cv)
    frames, paths = [], []
    for n, dn, m in zip(names, dnames, M):
        fp = rel + n
        frames.append({"file_path": fp, "depth_file_path": rel + dn,
                       "transform_matrix": [[float(x) for x in row] for row in m]})
        paths.append(fp)
    return {"camera_model": "PINHOLE", "fl_x": intr["fx"], "fl_y": intr["fy"], "cx": intr["cx"], "cy": intr["cy"],
            "w": int(intr["w"]), "h": int(intr["h"]), "ply_file_path": "sparse_pc.ply",
            "applied_transform": [[float(x) for x in row] for row in np.asarray(T34, dtype=np.float32)],
            "train_filenames": paths, "val_filenames": [paths[0]], "test_filenames": [paths[0]], "frames": frames}


def cloud_bytes(T34, pool: Path, names: List[str], poses_cv: np.ndarray, intr: Dict) -> Tuple[bytes, Dict]:
    """N8: WP2's ply_bytes(T_cell, frames, intr) of the bundle copy on the pool's training frames (clean RGB, clean
    registered depth) with the branch's own poses; built twice, bytes must be equal."""
    V, VC, _ = PR.wp2gen()

    dn = depth_names(pool, names)

    def frames():
        for n, d, c2w in zip(names, dn, poses_cv):
            yield (V.read_rgb(str(pool / n)), V.read_depth_u16(str(pool / d)),
                   np.asarray(c2w, dtype=np.float64))
    t0 = time.time()
    b1, rec = VC.ply_bytes(np.asarray(T34, dtype=np.float32), frames, intr)
    b2, _ = VC.ply_bytes(np.asarray(T34, dtype=np.float32), frames, intr)
    if b1 != b2:
        raise RuntimeError("point cloud differs between two builds")
    rec = dict(rec, built_twice_identical=True, sha256=PR.sha256_bytes(b1), build_s=round(time.time() - t0, 2))
    return b1, rec


# ------------------------------------------------------------------------------------------------ writing helpers
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def safe_name(name: str) -> str:
    """a package / pool name is one path component (no '/', no '..', no absolute path)."""
    if not NAME_RE.match(name) or ".." in name:
        raise ValueError("refused package name %r" % name)
    return name


def _new_dir(d: Path) -> Path:
    if os.path.lexists(str(d)):
        raise FileExistsError("%s exists (packages are never overwritten)" % d)
    d.mkdir(parents=True)
    return d


def _stage(pkg_root: Path, scene: str, name: str) -> Tuple[Path, Path]:
    """(staging folder, final folder): a package is built in a fresh hidden sibling folder and renamed into place only
    when complete, so a failed build leaves no partial package under the final name (the stage stays for inspection)."""
    final = Path(pkg_root) / scene / safe_name(name)
    if os.path.lexists(str(final)):
        raise FileExistsError("%s exists (packages are never overwritten)" % final)
    final.parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=".stage_%s_" % name, dir=str(final.parent))), final


def _commit(stage: Path, final: Path) -> Path:
    if os.path.lexists(str(final)):
        raise FileExistsError("%s exists (packages are never overwritten)" % final)
    os.rename(str(stage), str(final))
    _readonly(final)
    return final


def _write_manifest(train: Path, extra: Dict) -> Dict:
    files = {}
    for f in sorted(os.listdir(str(train))):
        if f == "PKG_MANIFEST.json":
            continue
        files[f] = PR.sha256_file(train / f)
    doc = dict(extra, files_sha256=files, code=CODE_ID, code_sha256=PR.sha256_file(__file__), created=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    PR.write_json(train / "PKG_MANIFEST.json", doc)
    return doc


def _readonly(d: Path) -> None:
    for dp, dns, fns in os.walk(str(d)):
        for f in fns:
            os.chmod(os.path.join(dp, f), 0o444)
    for dp, dns, fns in os.walk(str(d), topdown=False):
        os.chmod(dp, 0o555)


def scene_split(wp2_scene_dir: Path) -> Dict:
    return PR.read_json(wp2_scene_dir / "split.json")


def train_frames(split: Dict) -> List[Dict]:
    return [f for f in split["frames"] if f["split"] == "train"]


# ------------------------------------------------------------------------------------------------ pool
def build_pool(scene: str, wp2_scene_dir: Path, pkg_root: Path) -> Path:
    split = scene_split(wp2_scene_dir)
    tr = train_frames(split)
    if len(tr) != PR.N_SPLIT[scene][0]:
        raise RuntimeError("%s: %d training frames, expected %d" % (scene, len(tr), PR.N_SPLIT[scene][0]))
    out, final = _stage(pkg_root, scene, PR.POOL_DIR)
    (out / "rgb").mkdir()
    (out / "depth").mkdir()
    rows = []
    for f in tr:
        for key in ("rgb", "depth"):
            src = wp2_scene_dir / "frames" / f[key]
            dst = out / f[key]
            shutil.copyfile(str(src), str(dst))
            sha = PR.sha256_file(dst)
            if sha != f["%s_sha256" % key]:
                raise RuntimeError("pool copy %s: sha256 %s != split.json %s" % (dst, sha, f["%s_sha256" % key]))
        rows.append({"rgb": f["rgb"], "depth": f["depth"], "rgb_sha256": f["rgb_sha256"], "depth_sha256": f["depth_sha256"]})
    PR.write_json(out / "POOL_MANIFEST.json", {"scene": scene, "n": len(rows), "frames": rows, "code": CODE_ID,
                                               "split_lock_sha256": PR.sha256_file(wp2_scene_dir / "split.lock.json")})
    return _commit(out, final)


def check_pool(pool: Path, split: Dict) -> Dict:
    """round-4 pilot: an image-kind cell's pool (POOL_MANIFEST image_kind true) holds the cell's degraded training RGB,
    checked against the sha256 its manifest recorded when the packager copied and verified them; depth as usual."""
    pm = PR.read_json(Path(pool) / "POOL_MANIFEST.json") if (Path(pool) / "POOL_MANIFEST.json").exists() else {}
    if pm.get("image_kind"):
        tr = [dict(f, rgb_sha256=r["rgb_sha256"]) for f, r in zip(train_frames(split), pm["frames"])
              if r["rgb"] == f["rgb"] and r["depth"] == f["depth"] and r["depth_sha256"] == f["depth_sha256"]]
        if len(tr) != len(train_frames(split)) or len(pm["frames"]) != len(tr):
            return {"pass": False, "n_files": 0, "n_expected": 2 * len(train_frames(split)), "extra": [], "missing": [],
                    "symlinks": [], "sha_mismatch": ["image-kind POOL_MANIFEST rows differ from split.json"]}
        split = dict(split, frames=[f for f in tr])
    tr = train_frames(split)
    want = {f["rgb"] for f in tr} | {f["depth"] for f in tr}
    found, links = set(), []
    if os.path.islink(str(pool)):
        links.append(str(pool))
    for dp, dns, fns in os.walk(str(pool)):
        for n in dns + fns:
            if os.path.islink(os.path.join(dp, n)):
                links.append(os.path.join(dp, n))
        for f in fns:
            rel = os.path.relpath(os.path.join(dp, f), str(pool))
            if rel != "POOL_MANIFEST.json":
                found.add(rel)
    bad_sha = [f["rgb"] for f in tr if PR.sha256_file(pool / f["rgb"]) != f["rgb_sha256"]] + \
              [f["depth"] for f in tr if PR.sha256_file(pool / f["depth"]) != f["depth_sha256"]]
    ok = found == want and not links and not bad_sha
    return {"pass": ok, "n_files": len(found), "n_expected": len(want), "extra": sorted(found - want)[:10],
            "missing": sorted(want - found)[:10], "symlinks": links, "sha_mismatch": bad_sha[:10]}


# ------------------------------------------------------------------------------------------------ cell (N)
def read_condition(cond_dir: Path, split: Dict) -> Dict:
    """X (time order), names, timestamps, clean training poses of a WP2-format condition folder (pose kinds, image kinds
    with their own RGB, and since the final experiment their combinations)."""
    tf = PR.read_json(cond_dir / "transforms.json")
    pert = np.load(str(cond_dir / "pert.npz"), allow_pickle=False)
    tr = train_frames(split)
    kept = [int(x) for x in pert["kept_positions"]]
    if kept != list(range(len(tr))):
        raise RuntimeError("%s: stride / kept subset not supported by the v3 packager" % cond_dir)
    names = [tr[p]["rgb"] for p in kept]
    if [str(x) for x in pert["train_rgb"]] != [f["rgb"] for f in tr]:
        raise RuntimeError("%s: pert.npz train_rgb differs from split.json" % cond_dir)
    want = ["../../frames/" + n for n in names]
    image_kind = tf["train_filenames"] != want
    if image_kind:
        # round-4 pilot: an image kind (exposure, blur) keeps its own training RGB inside the condition folder
        # (rgb/<ts>.png, hashed in CONDITION_MANIFEST.json); its poses must still be the clean ones
        if tf["train_filenames"] != names:
            raise RuntimeError("%s: training images are neither the clean frames nor the condition's own rgb/" % cond_dir)
        cm = PR.read_json(cond_dir / "CONDITION_MANIFEST.json")["files_sha256"]
        missing = [n for n in names if n not in cm]
        if missing:
            raise RuntimeError("%s: %d training images not in CONDITION_MANIFEST.json" % (cond_dir, len(missing)))
    X = np.asarray(pert["c2w_input"], dtype=np.float64)[kept]
    Gtr = np.asarray(pert["c2w_clean"], dtype=np.float64)[kept]
    if not np.array_equal(Gtr, np.array([f["c2w_cv"] for f in tr], dtype=np.float64)):
        raise RuntimeError("%s: c2w_clean differs from split.json" % cond_dir)
    ts = np.array([float(f["rgb_ts"]) for f in tr], dtype=np.float64)
    if not np.all(np.diff(ts) > 0) or names != sorted(names):
        raise RuntimeError("%s: training frames are not in time order" % cond_dir)
    # final experiment (FROZEN_RULES_v4_pose.md 23.3): pose x photometric combinations are image kinds with changed poses;
    # their package is the cell's own RGB pool (build_image_pool) with the condition's input poses X, like any pose cell
    return {"X": X, "names": names, "timestamps": ts, "G_train": Gtr, "intr": intrinsics_of(tf),
            "kinds": [str(x) for x in pert["kinds"]], "levels": [float(x) for x in pert["levels"]], "k": int(pert["k"]),
            "manifest_sha256": PR.sha256_file(cond_dir / "CONDITION_MANIFEST.json"), "cond_dir": str(cond_dir),
            "image_kind": bool(image_kind)}


def build_image_pool(scene: str, c: Dict, split: Dict, pkg_root: Path) -> Path:
    """round-4 pilot: frame pool of an image-kind cell, <pkg-root>/<scene>/frames_train__<cell>/: the cell's own training
    RGB (byte copies of <cond>/rgb/, each checked against CONDITION_MANIFEST.json) and the scene pool's clean registered
    depth (each checked against split.json; depth is never degraded)."""
    cond_dir = Path(c["cond_dir"])
    name = "%s__%s" % (PR.POOL_DIR, cond_dir.name)
    scene_pool = Path(pkg_root) / scene / PR.POOL_DIR
    cm = PR.read_json(cond_dir / "CONDITION_MANIFEST.json")["files_sha256"]
    out, final = _stage(pkg_root, scene, name)
    (out / "rgb").mkdir()
    (out / "depth").mkdir()
    rows = []
    for f in train_frames(split):
        shutil.copyfile(str(cond_dir / f["rgb"]), str(out / f["rgb"]))
        rs = PR.sha256_file(out / f["rgb"])
        if rs != cm[f["rgb"]]:
            raise RuntimeError("image pool copy %s: sha256 differs from CONDITION_MANIFEST.json" % f["rgb"])
        shutil.copyfile(str(scene_pool / f["depth"]), str(out / f["depth"]))
        if PR.sha256_file(out / f["depth"]) != f["depth_sha256"]:
            raise RuntimeError("image pool copy %s: depth sha256 differs from split.json" % f["depth"])
        rows.append({"rgb": f["rgb"], "depth": f["depth"], "rgb_sha256": rs, "depth_sha256": f["depth_sha256"]})
    PR.write_json(out / "POOL_MANIFEST.json", {"scene": scene, "n": len(rows), "frames": rows, "code": CODE_ID,
                                               "image_kind": True, "condition": cond_dir.name,
                                               "condition_manifest_sha256": c["manifest_sha256"]})
    return _commit(out, final)


def write_train_pkg(train: Path, kind: str, T34, s, poses_cv, names, ts, intr, pool: Path, norm_bytes: bytes,
                    cloud: Tuple[bytes, Dict], extra: Dict, X_for_npz=None, Y=None) -> Dict:
    tf = make_transforms(T34, poses_cv, names, intr, depth_names(pool, names), rel=frames_rel(pool))
    PR.write_json(train / "transforms.json", tf)
    extra = dict(extra, pool=Path(pool).name)
    Xn = np.asarray(poses_cv if X_for_npz is None else X_for_npz, dtype=np.float64)
    np.savez(str(train / "X.npz"), X=Xn, names=np.array(names), timestamps=np.asarray(ts, dtype=np.float64))
    if Y is not None:
        np.savez(str(train / "Y.npz"), Y=np.asarray(Y, dtype=np.float64), names=np.array(names))
    with open(str(train / "norm_cell.json"), "wb") as fh:
        fh.write(norm_bytes)
    with open(str(train / "sparse_pc.ply"), "wb") as fh:
        fh.write(cloud[0])
    man = _write_manifest(train, dict(extra, kind=kind, n_train=len(names), names_sha256=PR.names_sha(names),
                                      poses_sha256=PR.arr_sha(poses_cv), X_sha256=PR.arr_sha(Xn), cloud=cloud[1],
                                      pool_manifest_sha256=PR.sha256_file(pool / "POOL_MANIFEST.json")))
    return man


def build_cell(scene: str, cond_dir: Path, wp2_scene_dir: Path, pkg_root: Path) -> Path:
    split = scene_split(wp2_scene_dir)
    c = read_condition(cond_dir, split)
    pc = check_pool(pkg_root / scene / PR.POOL_DIR, split)
    if not pc["pass"]:
        raise RuntimeError("pool check failed: %s" % pc)
    pool = build_image_pool(scene, c, split, pkg_root) if c["image_kind"] else pkg_root / scene / PR.POOL_DIR
    if c["image_kind"]:
        pc = check_pool(pool, split)
        if not pc["pass"]:
            raise RuntimeError("image pool check failed: %s" % pc)
    name = cond_dir.name
    root, final = _stage(pkg_root, scene, name)
    train = _new_dir(root / "train")
    t0 = time.time()
    T, s = cell_norm(c["X"])
    nd = norm_doc(T, s, c["X"], {"condition_manifest_sha256": c["manifest_sha256"], "condition": name})
    nb = (json.dumps(nd, indent=1, allow_nan=False) + "\n").encode()
    cloud = cloud_bytes(T, pool, c["names"], c["X"], c["intr"])
    cond_ply = Path(c["cond_dir"]) / "sparse_pc.ply"
    man = write_train_pkg(train, "N", T, s, c["X"], c["names"], c["timestamps"], c["intr"], pool, nb, cloud,
                          {"scene": scene, "cell": name, "condition_manifest_sha256": c["manifest_sha256"],
                           "kinds": c["kinds"], "levels": c["levels"], "data_seed_k": c["k"], "cloud_poses": "X",
                           "image_kind": c["image_kind"],
                           "cloud_equals_condition_ply": cond_ply.exists() and PR.sha256_file(cond_ply) == cloud[1]["sha256"]})
    write_score_pkg(root, scene, name, split, wp2_scene_dir, c, T, s, PR.sha256_file(train / "norm_cell.json"))
    _commit(root, final)
    print("package N %s/%s: T_cell s=%r, cloud %d points, %.1f s" % (scene, name, s, man["cloud"]["n_final"], time.time() - t0))
    return final


def write_score_pkg(root: Path, scene, name, split, wp2_scene_dir: Path, c, T, s, norm_sha) -> None:
    """N3: everything the scorer needs about the cell's held-out views (P-score only)."""
    sc = _new_dir(root / "score")
    out = {"names_train": np.array(c["names"]), "G_train": c["G_train"]}
    doc = {"scene": scene, "cell": name, "norm_cell_sha256": norm_sha, "T_float32_hex": np.asarray(T, np.float32).tobytes().hex(),
           "scale_repr": repr(float(s)), "frames_dir": str(wp2_scene_dir / "frames"),
           "split_json_sha256": PR.sha256_file(wp2_scene_dir / "split.json"), "intrinsics": c["intr"], "splits": {},
           # round-4 pilot, scorer side only: the condition folder (pert.npz for the extra exposure score I-inj)
           "cond_dir": c["cond_dir"], "condition_manifest_sha256": c["manifest_sha256"],
           "train_timestamps": [float(x) for x in c["timestamps"]]}
    for sp in ("val", "test"):
        fr = [f for f in split["frames"] if f["split"] == sp]
        G = np.array([f["c2w_cv"] for f in fr], dtype=np.float64)
        out["names_%s" % sp] = np.array([f["rgb"] for f in fr])
        out["G_%s" % sp] = G
        doc["splits"][sp] = {"n": len(fr), "G_metric_sha256": PR.arr_sha(G), "names_sha256": PR.names_sha([f["rgb"] for f in fr]),
                             "frames": [{"rgb": f["rgb"], "depth": f["depth"], "rgb_sha256": f["rgb_sha256"],
                                         "depth_sha256": f["depth_sha256"]} for f in fr]}
    np.savez(str(sc / "heldout.npz"), **out)
    doc["heldout_npz_sha256"] = PR.sha256_file(sc / "heldout.npz")
    doc["G_train_sha256"] = PR.arr_sha(c["G_train"])
    PR.write_json(sc / "score_pkg.json", doc)


# ------------------------------------------------------------------------------------------------ C input (N13)
def cond_base(name: str) -> Tuple[str, int]:
    m = re.match(r"^(.*)_k(\d+)$", name)
    return (m.group(1), int(m.group(2))) if m else (name, -1)


def c_input(X: np.ndarray, G_train: np.ndarray) -> np.ndarray:
    """N13: X^C = X with row 0 replaced by the clean pose of the first training frame."""
    XC = np.array(X, dtype=np.float64, copy=True)
    XC[0] = np.asarray(G_train, dtype=np.float64)[0]
    return XC


def c_checks(X, XC, G_train) -> Dict:
    return {"rows_1_on_equal_X_bitwise": bool(np.array_equal(XC[1:], X[1:])),
            "row0_equals_clean_bitwise": bool(np.array_equal(XC[0], np.asarray(G_train)[0])),
            "row0_changed": bool(not np.array_equal(XC[0], X[0]))}


def build_cinput(scene: str, cond_dir: Path, wp2_scene_dir: Path, pkg_root: Path, k: int) -> Path:
    split = scene_split(wp2_scene_dir)
    c = read_condition(cond_dir, split)
    base, kd = cond_base(cond_dir.name)
    n_train = pkg_root / scene / cond_dir.name / "train"
    T, s = load_norm_cell(n_train / "norm_cell.json")
    nx = np.load(str(n_train / "X.npz"), allow_pickle=False)
    if not np.array_equal(nx["X"], c["X"]):
        raise RuntimeError("N package X differs from the condition's X")
    XC = c_input(c["X"], c["G_train"])
    chk = c_checks(c["X"], XC, c["G_train"])
    if not chk["row0_changed"]:
        raise RuntimeError("%s: X^C = X bitwise (Clean / drift): the N package is used (N13), no C package" % cond_dir.name)
    if not (chk["rows_1_on_equal_X_bitwise"] and chk["row0_equals_clean_bitwise"]):
        raise RuntimeError("C input checks failed: %s" % chk)
    if kd not in (-1, k):
        raise RuntimeError("condition %s has data seed %d, not k=%d" % (cond_dir.name, kd, k))
    name = "%s_k%d_C" % (base, k)
    root, final = _stage(pkg_root, scene, name)
    train = _new_dir(root / "train")
    nb = (n_train / "norm_cell.json").read_bytes()                     # N13: the N cell's file, not recomputed
    pool = pkg_root / scene / PR.POOL_DIR
    cloud = cloud_bytes(T, pool, c["names"], XC, c["intr"])
    write_train_pkg(train, "C", T, s, XC, c["names"], c["timestamps"], c["intr"], pool, nb, cloud,
                    {"scene": scene, "cell": name, "n_cell": cond_dir.name, "c_checks": chk, "cloud_poses": "X^C",
                     "n_norm_cell_sha256": PR.sha256_file(n_train / "norm_cell.json")})
    _commit(root, final)
    print("package C %s/%s: %s" % (scene, name, chk))
    return final


# ------------------------------------------------------------------------------------------------ Y packages
def build_ypkg(scene: str, n_cell: str, solve_dir: Path, pkg_root: Path, name: str, cloud: str = "y") -> Path:
    """Y package from a P-solve output (Y.npz, sparse_pc_Y.ply, solve_record.json); reads no GT."""
    n_train = pkg_root / scene / safe_name(n_cell) / "train"
    safe_name(name)
    rec = PR.read_json(solve_dir / "solve_record.json")
    pm = PR.read_json(solve_dir / "psolve_meta.json")
    if not (pm.get("exit") == 0 and pm.get("access_check_pass") is True):
        raise RuntimeError("solve %s: P-solve exit %s / access check %s" % (solve_dir, pm.get("exit"), pm.get("access_check_pass")))
    if rec.get("mode") not in ("robust", "robust_ks", "b3", "e1", "b3s", "b3h", "e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs", "b6", "ext"):
        raise RuntimeError("Y packages come from robust / robust_ks / b3 / e1 / b3s / b3h / e1t / e1q / e1s / e1qs / e1h / e1hqs / b6 / ext solves, not %r" % rec.get("mode"))
    if rec.get("n_package_sha256") != PR.sha256_file(n_train / "PKG_MANIFEST.json"):
        raise RuntimeError("solve %s was not made from the package %s" % (solve_dir, n_train))
    T, s = load_norm_cell(n_train / "norm_cell.json")
    nx = np.load(str(n_train / "X.npz"), allow_pickle=False)
    y = np.load(str(solve_dir / "Y.npz"), allow_pickle=False)
    names = [str(x) for x in nx["names"]]
    if [str(x) for x in y["names"]] != names:
        raise RuntimeError("Y names differ from the package")
    if PR.arr_sha(nx["X"]) != rec["X_sha256"] or PR.arr_sha(y["Y"]) != rec["Y_sha256"]:
        raise RuntimeError("X.npz / Y.npz differ from the solve record (X_sha256 / Y_sha256)")
    tf = PR.read_json(n_train / "transforms.json")
    pool = pool_of(pkg_root, scene, PR.read_json(n_train / "PKG_MANIFEST.json"))
    if cloud == "y":
        b = (solve_dir / "sparse_pc_Y.ply").read_bytes()
        if PR.sha256_bytes(b) != rec["cloud"]["sha256"]:
            raise RuntimeError("Y cloud sha256 differs from the solve record")
        cl = (b, dict(rec["cloud"], source="P-solve (Y)"))
    elif cloud == "x":
        b = (n_train / "sparse_pc.ply").read_bytes()
        cl = (b, {"sha256": PR.sha256_bytes(b), "source": "N package (X), robust_origpc"})
    else:
        raise ValueError(cloud)
    root, final = _stage(pkg_root, scene, name)
    train = _new_dir(root / "train")
    write_train_pkg(train, "Y", T, s, y["Y"], names, nx["timestamps"], intrinsics_of(tf), pool,
                    (n_train / "norm_cell.json").read_bytes(), cl,
                    {"scene": scene, "cell": name, "n_cell": n_cell, "solve_dir": str(solve_dir),
                     "solve_record_sha256": PR.sha256_file(solve_dir / "solve_record.json"), "cloud_poses": "Y" if cloud == "y" else "X",
                     "solve_mode": rec["mode"], "solve_package_kind": rec["package_kind"],
                     "solve_package_cell": rec["package_cell"], "Y_sha256": rec["Y_sha256"],
                     "end_state": rec.get("end_state")}, X_for_npz=nx["X"], Y=y["Y"])
    _commit(root, final)
    print("package Y %s/%s (cloud from %s)" % (scene, name, "Y" if cloud == "y" else "X"))
    return final


# ------------------------------------------------------------------------------------------------ verify (N2 scan)
def verify_pkg(pkg: Path, wp2_scene_dir: Path) -> Dict:
    """N2 package scan: allowed files only, no symlink, manifest hashes, training names only, no val/test name in any byte,
    no held-out pose among the training matrices."""
    split = scene_split(wp2_scene_dir)
    train = pkg / "train"
    res = {"pkg": str(pkg), "problems": []}
    pr = res["problems"]
    if os.path.islink(str(pkg)) or os.path.islink(str(train)):
        pr.append("the package folder or its train/ folder is a symlink")
    man = PR.read_json(train / "PKG_MANIFEST.json")
    pool = pkg.parent / safe_name(man.get("pool", PR.POOL_DIR))
    rel = frames_rel(pool)
    pc = check_pool(pool, split)
    if not pc["pass"]:
        pr.append("frame pool check failed: %s" % {k: pc[k] for k in ("extra", "missing", "symlinks", "sha_mismatch")})
    allowed = set(PR.TRAIN_PKG_FILES) | (set(PR.Y_PKG_EXTRA) if man.get("kind") == "Y" else set())
    found = set()
    for dp, dns, fns in os.walk(str(train)):
        for n in dns + fns:
            p = os.path.join(dp, n)
            if os.path.islink(p):
                pr.append("symlink %s" % p)
        for d in dns:
            pr.append("subdirectory %s" % os.path.join(dp, d))
        for f in fns:
            found.add(os.path.relpath(os.path.join(dp, f), str(train)))
    if found != allowed:
        pr.append("files %s != allowed %s" % (sorted(found), sorted(allowed)))
    for f, sha in man["files_sha256"].items():
        if not (train / f).exists() or PR.sha256_file(train / f) != sha:
            pr.append("manifest sha256 mismatch %s" % f)
    if set(man["files_sha256"]) != found - {"PKG_MANIFEST.json"}:
        pr.append("manifest file list differs from the folder")
    tf = PR.read_json(train / "transforms.json")
    nx = np.load(str(train / "X.npz"), allow_pickle=False)
    if sorted(nx.files) != ["X", "names", "timestamps"]:
        pr.append("X.npz keys %s" % nx.files)
    names = [str(x) for x in nx["names"]]
    tr = [f["rgb"] for f in train_frames(split)]
    if names != tr:
        pr.append("X.npz names != the scene's training names (time order)")
    paths = [rel + n for n in names]
    if tf["train_filenames"] != paths or [f["file_path"] for f in tf["frames"]] != paths:
        pr.append("transforms.json frames / train_filenames != training names")
    if [f.get("depth_file_path") for f in tf["frames"]] != [rel + f["depth"] for f in train_frames(split)]:
        pr.append("transforms.json depth files != the training frames' registered depth files")
    if tf["val_filenames"] != [paths[0]] or tf["test_filenames"] != [paths[0]]:
        pr.append("val/test lists are not [first training frame]")
    held = [f for f in split["frames"] if f["split"] in ("val", "test")]
    stems = sorted({os.path.basename(f[k]).rsplit(".", 1)[0] for f in held for k in ("rgb", "depth")})
    for f in sorted(found):
        b = (train / f).read_bytes()
        hits = [st for st in stems if st.encode() in b]
        if hits:
            pr.append("val/test frame name %s found in %s" % (hits[:3], f))
    T, s = load_norm_cell(train / "norm_cell.json")
    Gh = np.array([f["c2w_cv"] for f in held], dtype=np.float64)
    Mh = scene_matrices(T, Gh)[:, :3, :4].astype(np.float64)
    Mt = np.array([f["transform_matrix"] for f in tf["frames"]], dtype=np.float64)[:, :3, :4]
    dmin = float(np.abs(Mt[:, None] - Mh[None]).max(axis=(2, 3)).min()) if len(Mt) and len(Mh) else float("inf")
    if dmin <= 1e-6:
        pr.append("a training matrix equals a held-out pose (min max-abs %.3g)" % dmin)
    X = np.asarray(nx["X"], dtype=np.float64)
    arrays = {"X": X}
    poses = X
    if man.get("kind") == "Y":
        ny = np.load(str(train / "Y.npz"), allow_pickle=False)
        if sorted(ny.files) != ["Y", "names"] or [str(x) for x in ny["names"]] != names:
            pr.append("Y.npz keys or names")
        poses = np.asarray(ny["Y"], dtype=np.float64)
        arrays["Y"] = poses
        if man.get("Y_sha256") != PR.arr_sha(poses):
            pr.append("Y.npz differs from the manifest's Y_sha256")
    if man.get("X_sha256") != PR.arr_sha(X) or man.get("poses_sha256") != PR.arr_sha(poses):
        pr.append("X.npz / training poses differ from the manifest (X_sha256 / poses_sha256)")
    # the training matrices must be T_cell . pose of the package's own pose array (no other pose can hide in them)
    if len(poses) == len(tf["frames"]):
        Mrec = scene_matrices(T, poses).astype(np.float64)
        if not np.array_equal(Mrec, np.array([f["transform_matrix"] for f in tf["frames"]], dtype=np.float64)):
            pr.append("transforms.json matrices != T_cell . c2w_gl(package poses)")
    else:
        pr.append("pose array length differs from transforms.json")
    if tf.get("applied_transform") != [[float(x) for x in r] for r in np.asarray(T, dtype=np.float32)]:
        pr.append("applied_transform != T_cell")
    # the cloud is bound to its recorded origin, not only to the (rewritable) file list
    cloud_sha = PR.sha256_file(train / "sparse_pc.ply") if (train / "sparse_pc.ply").exists() else None
    if cloud_sha != (man.get("cloud") or {}).get("sha256"):
        pr.append("sparse_pc.ply differs from the manifest's cloud record")
    if man.get("kind") == "Y":
        try:
            sdir = Path(man["solve_dir"])
            if PR.sha256_file(sdir / "solve_record.json") != man["solve_record_sha256"]:
                pr.append("solve_record.json changed since the Y package was written")
            srec = PR.read_json(sdir / "solve_record.json")
            if srec.get("Y_sha256") != man.get("Y_sha256"):
                pr.append("Y_sha256 differs from the solve record")
            if man.get("cloud_poses") not in ("Y", "X"):
                pr.append("Y package cloud_poses %r is neither Y nor X" % (man.get("cloud_poses"),))
            elif man.get("cloud_poses") == "Y":
                if cloud_sha != (srec.get("cloud") or {}).get("sha256"):
                    pr.append("Y cloud differs from the solve record's cloud")
            else:
                nm = PR.read_json(pkg.parent / man["n_cell"] / "train" / "PKG_MANIFEST.json")
                if cloud_sha != (nm.get("cloud") or {}).get("sha256"):
                    pr.append("robust_origpc cloud differs from the N package's cloud")
        except (KeyError, OSError, ValueError) as e:
            pr.append("Y provenance unreadable: %r" % (e,))
    dmin_metric = float("inf")
    for key, A in arrays.items():
        if len(A) and len(Gh):
            d = float(np.abs(A[:, None, :3, :4] - Gh[None, :, :3, :4]).max(axis=(2, 3)).min())
            dmin_metric = min(dmin_metric, d)
            if d <= 1e-6:
                pr.append("a pose of %s.npz equals a held-out pose (min max-abs %.3g)" % (key, d))
    res.update(pass_=not pr, n_files=len(found), min_heldout_matrix_distance=dmin,
               min_heldout_metric_pose_distance=dmin_metric, kind=man.get("kind"), pool_check=pc["pass"])
    res["pass"] = res.pop("pass_")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("pool", "cell", "cinput", "ypkg", "verify"):
        p = sub.add_parser(c)
        p.add_argument("--wp2-scene-dir", type=Path, required=c != "ypkg")
        if c != "verify":
            p.add_argument("--scene", required=True, choices=sorted(PR.SCENE_DIR))
            p.add_argument("--pkg-root", type=Path, required=True)
        if c in ("cell", "cinput"):
            p.add_argument("--cond-dir", type=Path, required=True)
        if c == "cinput":
            p.add_argument("--k", type=int, required=True)
        if c == "ypkg":
            p.add_argument("--n-cell", required=True)
            p.add_argument("--solve-dir", type=Path, required=True)
            p.add_argument("--name", required=True)
            p.add_argument("--cloud", default="y", choices=["y", "x"])
        if c == "verify":
            p.add_argument("--pkg", type=Path, required=True)
            p.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "pool":
        build_pool(a.scene, a.wp2_scene_dir, a.pkg_root)
    elif a.cmd == "cell":
        build_cell(a.scene, a.cond_dir, a.wp2_scene_dir, a.pkg_root)
    elif a.cmd == "cinput":
        build_cinput(a.scene, a.cond_dir, a.wp2_scene_dir, a.pkg_root, a.k)
    elif a.cmd == "ypkg":
        build_ypkg(a.scene, a.n_cell, a.solve_dir, a.pkg_root, a.name, a.cloud)
    else:
        r = verify_pkg(a.pkg, a.wp2_scene_dir)
        if a.out:
            PR.write_json(a.out, r)
        print("package %s: %s %s" % (a.pkg, "PASS" if r["pass"] else "FAIL", r["problems"][:5]))
        return 0 if r["pass"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

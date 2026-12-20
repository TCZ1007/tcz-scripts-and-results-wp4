#!/usr/bin/env python
"""k2 condition folders for the confirmation (DECISIONS C3, D21).  CPU only, standard library.

    python make_k2.py --scene fr1|fr3          (env: WP2, WP2_ARCHIVE, WS, OUT from env.sh)

1. Validation: rebuild the scene's existing ``<rot L5>_k0`` folder with WP2's own ``scripts/s03_60_make_condition.py``
   (called as round 1 did: ``--comp <kind>=<value> --k <k>``, cwd = a workspace) in a scratch workspace and require the
   printed ``input_hash`` = the one WP2 recorded for its ``_k0_fixed`` run (C3 names fr1's rot k0; fr3 is checked on its own
   rot k0 as well).
2. Each k2 folder (rot, trans, exposure at L5) is built twice -- once in a scratch workspace, once in $WS -- and the two
   printed input hashes must be equal.  A difference only in ``sparse_pc.ply`` is accepted (round-1 rule); anything else
   stops.  ``CONDITION_MANIFEST.json`` is compared without its two top-level build-time keys ``created`` and ``wall_s``
   (they can never be equal between two builds; s06 fix, bundle 20261214e): the two values are masked and the rest of
   the file must be byte-identical.  Nothing is
   written in WP2 or the va archive.  Result: $OUT/prep/k2_<scene>.json.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

SCENES = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
L5 = {"fr1": {"pose_rot": ("7.34", "fr1_pose_rot_7p34deg"), "pose_trans": ("7.46", "fr1_pose_trans_7p46cm"),
              "exposure": ("1.27", "fr1_exposure_1p27ev")},
      "fr3": {"pose_rot": ("4.44", "fr3_pose_rot_4p44deg"), "pose_trans": ("12.6", "fr3_pose_trans_12p6cm"),
              "exposure": ("1.19", "fr3_exposure_1p19ev")}}
HASH_RE = re.compile(r"input_hash\(fixed, seeds \d+,\d+\) = ([0-9a-f]{64})")
MANIFEST = "CONDITION_MANIFEST.json"
MANIFEST_BUILD_KEYS = ("created", "wall_s")          # top-level keys written by WP2's build_condition at build time only


def env_path(name):
    v = os.environ.get(name)
    if not v:
        sys.exit("set %s (see env.sh)" % name)
    return os.path.realpath(os.path.expanduser(v))


def make_ws(wp2, ws):
    """workspace with WP2's scene data linked in (conditions empty) and WP2's scripts (as round 1's make_ws)."""
    for long in SCENES.values():
        src, dst = os.path.join(wp2, "data", long), os.path.join(ws, "data", long)
        os.makedirs(os.path.join(dst, "conditions"), exist_ok=True)
        for x in os.listdir(src):
            if x != "conditions" and not x.startswith("selftest") and x != "sealed" and not os.path.lexists(os.path.join(dst, x)):
                os.symlink(os.path.join(src, x), os.path.join(dst, x))
    if not os.path.lexists(os.path.join(ws, "scripts")):
        os.symlink(os.path.join(wp2, "scripts"), os.path.join(ws, "scripts"))
    wp1, link = os.path.join(os.path.dirname(wp2), "wp1"), os.path.join(os.path.dirname(ws), "wp1")
    if os.path.isdir(wp1) and not os.path.lexists(link):
        os.symlink(wp1, link)


def build(ws, scene, kind, value, k):
    cmd = [sys.executable, "scripts/s03_60_make_condition.py", scene, "--comp", "%s=%s" % (kind, value), "--k", str(k)]
    p = subprocess.run(cmd, cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    m = HASH_RE.search(p.stdout)
    if p.returncode != 0 or not m:
        raise SystemExit("FAIL: %s in %s: exit %d, %s" % (" ".join(cmd), ws, p.returncode, p.stdout.strip()[-800:]))
    return m.group(1), p.stdout


def files_sha(d):
    out = {}
    for root, _, files in os.walk(d):
        for f in files:
            p = os.path.join(root, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, d)] = hashlib.sha256(fh.read()).hexdigest()
    return out


def wp2_hash(roots, scene, rid):
    for root in roots:
        for f in sorted(glob.glob(os.path.join(root, "outputs", scene, "runs", rid, "run_meta.json")) +
                        glob.glob(os.path.join(root, "outputs", scene, "runs", rid, "a*", "run_meta.json"))):
            with open(f) as fh:
                h = json.load(fh).get("input_hash")
            h = h.get("sha256") if isinstance(h, dict) else h
            if h:
                return h, f
    return None, None


_WS = re.compile(r"[ \t\n\r]*")


def _reject_constant(text):
    raise ValueError("non-JSON constant %s" % text)


def manifest_without_build_keys(path):
    """the manifest's exact text with the VALUES of its top-level members ``created`` and ``wall_s`` replaced by
    ``null`` (keys, commas, whitespace and every other byte kept), so two manifests compare equal iff they are
    byte-identical outside those two values.  Nested members of the same name are not touched.  None if the file is
    missing, is not strict JSON (NaN/Infinity rejected) or is not an object."""
    try:
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8")                                # bytes as they are (no newline mapping)
        json.loads(text, parse_constant=_reject_constant)                   # strict JSON as a whole
        dec, spans = json.JSONDecoder(), []
        i = _WS.match(text, 0).end()
        if text[i:i + 1] != "{":
            return None
        i = _WS.match(text, i + 1).end()
        if text[i:i + 1] == "}":
            i += 1
        else:
            while True:                                                     # one top-level member per round
                if text[i:i + 1] != '"':
                    return None
                key, i = json.decoder.scanstring(text, i + 1, True)
                i = _WS.match(text, i).end()
                if text[i:i + 1] != ":":
                    return None
                i = _WS.match(text, i + 1).end()
                _, end = dec.raw_decode(text, i)
                if key in MANIFEST_BUILD_KEYS:
                    spans.append((i, end))
                i = _WS.match(text, end).end()
                if text[i:i + 1] == ",":
                    i = _WS.match(text, i + 1).end()
                    continue
                if text[i:i + 1] == "}":
                    i += 1
                    break
                return None
        if text[_WS.match(text, i).end():]:
            return None
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    for a, b in reversed(spans):
        text = text[:a] + "null" + text[b:]
    return text


def read_json(path):
    with open(path) as fh:
        return json.load(fh)


def different_files(dir_a, dir_b):
    """(sorted list of files whose bytes differ or that exist in one folder only, build-key values that differed in
    CONDITION_MANIFEST.json).  The manifest counts as equal when it is equal after removing ``created`` and ``wall_s``."""
    fa, fb = files_sha(dir_a), files_sha(dir_b)
    diff = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
    ignored = {}
    if MANIFEST in diff and MANIFEST in fa and MANIFEST in fb:
        ma = manifest_without_build_keys(os.path.join(dir_a, MANIFEST))
        mb = manifest_without_build_keys(os.path.join(dir_b, MANIFEST))
        if ma is not None and ma == mb:
            diff.remove(MANIFEST)
            oa, ob = [read_json(os.path.join(d, MANIFEST)) for d in (dir_a, dir_b)]
            ignored = {k: [oa.get(k), ob.get(k)] for k in MANIFEST_BUILD_KEYS if oa.get(k) != ob.get(k)}
    return diff, ignored


def k2_ok(h1, h2, diff):
    """DECISIONS C3: the two builds must be file-identical with equal input hashes; the one accepted exception is a
    difference only in sparse_pc.ply (round-1 rule; WP2's input_hash covers the ply, so the hashes then differ)."""
    return (not diff and h1 == h2) or diff == ["sparse_pc.ply"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scene", required=True, choices=sorted(SCENES))
    a = ap.parse_args()
    wp2, arch, ws, out = env_path("WP2"), env_path("WP2_ARCHIVE"), env_path("WS"), env_path("OUT")
    sc = a.scene
    scratch = os.path.join(out, "prep", "k2_scratch_%s_%d" % (sc, int(time.time())))
    os.makedirs(scratch)
    rep = {"scene": sc, "script": os.path.join(wp2, "scripts", "s03_60_make_condition.py"), "scratch": scratch}
    # 1. validation on the existing rot L5 k0 folder
    val, base = L5[sc]["pose_rot"]
    ws_v = os.path.join(scratch, "validate", "ws")
    make_ws(wp2, ws_v)
    got, _ = build(ws_v, sc, "pose_rot", val, 0)
    want, src = wp2_hash([wp2, arch], sc, "%s_k0_fixed" % base)
    rep["validation"] = {"cond": base + "_k0", "input_hash": got, "wp2_input_hash": want, "wp2_run_meta": src}
    if not want or got != want:
        print(json.dumps(rep, indent=1))
        raise SystemExit("FAIL: WP2's script does not reproduce %s_k0 on tool (%s vs %s)" % (base, got, want))
    # 2. k2 folders, twice each
    make_ws(wp2, ws)
    rep["k2"] = {}
    for kind, (value, base) in L5[sc].items():
        name = base + "_k2"
        dst = os.path.join(ws, "data", SCENES[sc], "conditions", name)
        if os.path.lexists(dst):
            raise SystemExit("FAIL: %s exists already (remove it first)" % dst)
        ws_a = os.path.join(scratch, "build_a", "ws")
        make_ws(wp2, ws_a)
        h1, _ = build(ws_a, sc, kind, value, 2)
        h2, _ = build(ws, sc, kind, value, 2)
        diff, ignored = different_files(os.path.join(ws_a, "data", SCENES[sc], "conditions", name), dst)
        ok = k2_ok(h1, h2, diff)
        rep["k2"][name] = {"input_hash_a": h1, "input_hash_b": h2, "different_files": diff,
                           "manifest_build_keys_ignored": ignored, "ok": ok}
        if not ok:
            os.rename(dst, "%s.differs_%d" % (dst, time.time()))
            print(json.dumps(rep, indent=1))
            raise SystemExit("FAIL: two builds of %s differ (%s)" % (name, ", ".join(diff[:6])))
    with open(os.path.join(out, "prep", "k2_%s.json" % sc), "w") as fh:
        json.dump(rep, fh, indent=1)
    print("k2 %s: validated on %s_k0 (input hash = WP2), built %s" % (sc, L5[sc]["pose_rot"][1], ", ".join(rep["k2"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())

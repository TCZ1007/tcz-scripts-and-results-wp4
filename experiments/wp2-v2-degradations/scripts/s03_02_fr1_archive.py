#!/usr/bin/env python
"""s03 step 2 (plan §2.2, D01 part 1): fr1/desk archive -> data/fr1_desk/{_dl/<tgz>, raw/rgbd_dataset_freiburg1_desk/}.
  --copy-from-attempt1   (tool only) copy the old attempt's download (read-only source) into _dl/ first
Then on any host: tgz size + sha256 = frozen; `tar -tzf` exit 0 (list saved); extract into a temp dir, rename to raw/;
whole-tree digest (tum_lib.tree_digest) = frozen 62714a80...; raw tree made read-only. Writes data/fr1_desk/RAW_CHECK.json.
Refuses to overwrite an existing raw/ (re-verifies it instead: --verify-only). Exit 0 iff every check passes.
"""
import argparse
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402

SRC_ATTEMPT1 = os.path.join(V.ATTEMPT1, "data", "fr1_desk", "_dl", V.FR1_TGZ["name"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--copy-from-attempt1", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    a = ap.parse_args()
    sd = V.scene_dir("fr1")
    dl = os.path.join(sd, "_dl")
    tgz = os.path.join(dl, V.FR1_TGZ["name"])
    raw_root = os.path.join(sd, "raw")
    rec = {"host": V.host(), "start": V.now_iso(), "checks": {}}
    os.makedirs(dl, exist_ok=True)
    if a.copy_from_attempt1:
        if os.path.exists(tgz):
            sys.exit("REFUSED: %s exists" % tgz)
        rec["copied_from"] = SRC_ATTEMPT1
        rec["source_sha256"] = V.sha256_file(SRC_ATTEMPT1)
        shutil.copyfile(SRC_ATTEMPT1, tgz + ".part")
        os.rename(tgz + ".part", tgz)
        os.chmod(tgz, 0o444)
    size = os.path.getsize(tgz)
    sha = V.sha256_file(tgz)
    rec["tgz"] = {"path": os.path.relpath(tgz, V.WS), "bytes": size, "sha256": sha}
    rec["checks"]["tgz_bytes"] = size == V.FR1_TGZ["bytes"]
    rec["checks"]["tgz_sha256"] = sha == V.FR1_TGZ["sha256"]
    lst = subprocess.run(["tar", "-tzf", tgz], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    rec["checks"]["tar_list_exit0"] = lst.returncode == 0
    names = [x for x in lst.stdout.splitlines() if x]
    with open(os.path.join(dl, "tar_list.txt"), "w") as f:
        f.write(lst.stdout)
    rec["tar_list"] = {"n_entries": len(names), "sha256": V.sha256_bytes(lst.stdout.encode()),
                       "all_under_sequence_dir": all(n.split("/")[0] == V.SCENES["fr1"]["seq"] for n in names),
                       "no_absolute_or_dotdot": all(not n.startswith("/") and ".." not in n.split("/") for n in names)}
    rec["checks"]["tar_list_safe"] = rec["tar_list"]["all_under_sequence_dir"] and rec["tar_list"]["no_absolute_or_dotdot"]
    if not all(rec["checks"].values()):
        V.write_json(os.path.join(sd, "RAW_CHECK.json"), rec)
        sys.exit("archive checks failed: %s" % rec["checks"])
    seq_dir = os.path.join(raw_root, V.SCENES["fr1"]["seq"])
    if os.path.exists(raw_root):
        if not a.verify_only:
            sys.exit("REFUSED: %s exists (use --verify-only)" % raw_root)
    else:
        tmp = raw_root + ".tmp_%d" % os.getpid()
        os.makedirs(tmp)
        ex = subprocess.run(["tar", "-xzf", tgz, "-C", tmp, "--no-same-owner"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            universal_newlines=True)
        if ex.returncode != 0:
            sys.exit("tar -xzf failed: %s" % ex.stdout[-2000:])
        os.rename(tmp, raw_root)
    digest, files = tl.tree_digest(seq_dir)
    rec["tree"] = {"path": os.path.relpath(seq_dir, V.WS), "files_digest_sha256": digest, "n_files": len(files),
                   "n_rgb": sum(1 for r in files if r.startswith("rgb/")), "n_depth": sum(1 for r in files if r.startswith("depth/"))}
    rec["checks"]["tree_digest"] = digest == V.FR1_TGZ["tree_digest"]
    V.make_readonly_tree(raw_root)
    rec["end"] = V.now_iso()
    rec["ok"] = all(rec["checks"].values())
    rec["scripts_sha256"] = V.script_hashes(["s03_02_fr1_archive.py", "v2_common.py", "tum_lib.py"])
    out = os.path.join(sd, "RAW_CHECK.json")
    if os.path.exists(out):
        os.chmod(out, 0o644)
    V.write_json(out, rec)
    print("fr1 archive: %s" % rec["checks"])
    sys.exit(0 if rec["ok"] else 1)


if __name__ == "__main__":
    main()

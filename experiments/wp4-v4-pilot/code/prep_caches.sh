#!/bin/bash
# Round-4 pilot: the two read-only caches the P-map sandbox binds (round 3's O6 pattern, robust3dgs.v3.sandbox_v3):
#   ~/wp4v4p/.torch_extensions/gsplat_cuda   copy of r3dgs-sfw's gsplat JIT build (+ ~/wp4v4p/TORCH_EXT_MANIFEST.json)
#   ~/wp4v4p/.torch_hub/hub/checkpoints/     the torchvision AlexNet checkpoint for LPIPS (+ ~/wp4v4p/TORCH_HUB_MANIFEST.json)
# Both are made once, read-only, and verified by the sandbox before and after every training.  Run inside WSL.
set -euo pipefail
R="$HOME/wp4v4p"
SRC_EXT="$HOME/miniforge3/envs/r3dgs-sfw/torch_extensions/gsplat_cuda"
SRC_HUB="$HOME/.cache/torch/hub/checkpoints/alexnet-owt-7be5be79.pth"
PY="$HOME/miniforge3/envs/r3dgs-sfw/bin/python"
mkdir -p "$R"
if [ -e "$R/.torch_extensions" ] || [ -e "$R/.torch_hub" ]; then echo "refused: caches exist (made once)" >&2; exit 1; fi
if [ -e "$SRC_EXT/lock" ]; then echo "refused: $SRC_EXT/lock exists (a stale JIT lock would block every load)" >&2; exit 1; fi
[ -f "$SRC_EXT/gsplat_cuda.so" ] || { echo "no gsplat_cuda.so in $SRC_EXT" >&2; exit 1; }
mkdir -p "$R/.torch_extensions" "$R/.torch_hub/hub/checkpoints"
cp -a "$SRC_EXT" "$R/.torch_extensions/"
cp -a "$SRC_HUB" "$R/.torch_hub/hub/checkpoints/"
"$PY" - "$R" <<'EOF'
import hashlib, json, os, sys, time
R = sys.argv[1]
def files(root):
    out = {}
    for dp, dns, fns in os.walk(root):
        for f in sorted(fns):
            p = os.path.join(dp, f)
            assert not os.path.islink(p), p
            out[os.path.relpath(p, root)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out
for root, man in ((".torch_extensions", "TORCH_EXT_MANIFEST.json"), (".torch_hub", "TORCH_HUB_MANIFEST.json")):
    doc = {"root": os.path.join(R, root), "files_sha256": files(os.path.join(R, root)),
           "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": "r3dgs-sfw gsplat JIT build / torch hub AlexNet"}
    json.dump(doc, open(os.path.join(R, man), "w"), indent=1)
    print(man, len(doc["files_sha256"]), "files")
EOF
chmod -R a-w "$R/.torch_extensions" "$R/.torch_hub" "$R/TORCH_EXT_MANIFEST.json" "$R/TORCH_HUB_MANIFEST.json"
du -sh "$R/.torch_extensions" "$R/.torch_hub"

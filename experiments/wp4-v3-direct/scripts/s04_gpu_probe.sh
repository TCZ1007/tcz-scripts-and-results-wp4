#!/usr/bin/env bash
# s04: GPU probe of the P-map sandbox (gsplat from the read-only O6 cache copy, pipeline setup on a package, one render;
# no training), limited to 5 minutes. Run inside tmux: tmux new -d -s s04gpu "bash s04_gpu_probe.sh"
# Env: BUNDLE_DIR, PKG (<pkg>/train), POOL, OUT (new dir), TAG -> logs/env/s04_gpu_probe[_TAG].log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=${BUNDLE_DIR:-$WS/code/wp4v3_bundle_20261216c}
LOG=$WS/logs/env/s04_gpu_probe${TAG:+_$TAG}.log
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
{
  echo "# s04 GPU probe  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle $B  pkg $PKG"
  echo "## GPU before"; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv; nvidia-smi --query-compute-apps=pid,process_name --format=csv
  t0=$(date +%s)
  timeout 300 python -m robust3dgs.v3.sandbox_v3 gpu-probe --pkg "$PKG" --pool "$POOL" --out-dir "$OUT" \
    --deny-split-json /home/ryan/ws/vamr/wp2v2/data/fr1_desk/split.json
  rc=$?
  echo "exit $rc  wall $(( $(date +%s) - t0 )) s"
  [ -f "$OUT/probe_gpu.json" ] && cat "$OUT/probe_gpu.json"
  [ -f "$OUT/gpu_probe_result.json" ] && python -c "import json;d=json.load(open('$OUT/gpu_probe_result.json'));print({k:d[k] for k in ('probe_exit','check_pass','n_violations','torch_ext_unchanged')});print(d['violations'][:10]);print(d['stderr_tail'][-2500:])"
  echo "## GPU after"; nvidia-smi --query-compute-apps=pid,process_name --format=csv
} 2>&1 | tee "$LOG"

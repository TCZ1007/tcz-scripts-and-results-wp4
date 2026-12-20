# Defaults for tool (one RTX 4060 Ti); every script here sources this file.  Override any of them by exporting it first.
export WP2=${WP2:-/home/ryan/ws/vamr/wp2v2}                         # WP2 v2 workspace on tool: only ever read
export WP2_ARCHIVE=${WP2_ARCHIVE:-/data/vamr-va/vamr/wp2v2}         # archive of va's WP2 v2 workspace (runs trained on va): only ever read
export OUT=${OUT:-/home/ryan/ws/vamr/wp4/outputs}                  # WP4 output root (link to /data/vamr/wp4/outputs), >= 60 GB free
export REPO=${REPO:-/home/ryan/ws/vamr/wp4/code/wp4_bundle/Towards_Robuster_3DGS}   # WP4 code (from the bundle), on PYTHONPATH
export CONDA_ENV=${CONDA_ENV:-nerfstudio_wp2}                      # used read-only, nothing is installed into it
export GPUS=${GPUS:-0}                                             # the only GPU these scripts may use
export THREADS=${THREADS:-8}                                       # CPU threads per run (WP2 used 8)
export LOCAL=${LOCAL-}                                             # off: /data is the machine's own NVMe already

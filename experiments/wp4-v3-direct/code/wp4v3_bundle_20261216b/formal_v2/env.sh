# WP4 v2 defaults for tool (one RTX 4060 Ti); every script here sources this file.  Override any of them by exporting it first.
export WP2=${WP2:-/home/ryan/ws/vamr/wp2v2}                          # WP2 v2 workspace on tool: only ever read
export WP2_ARCHIVE=${WP2_ARCHIVE:-/data/vamr-va/vamr/wp2v2}          # va archive of WP2 v2: only ever read
export OUT=${OUT:-/home/ryan/ws/vamr/wp4v2/outputs}                 # WP4 v2 output root (link to /data/vamr/wp4v2/outputs)
export WS=${WS:-$OUT/vamr/wp2v2}                                    # workspace: links to WP2's data and conditions, k2 folders
export REPO=${REPO:-/home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214d/Towards_Robuster_3DGS}   # v2 code, on PYTHONPATH
export REPO_R1=${REPO_R1:-/home/ryan/ws/vamr/wp4v2/code/wp4_bundle_r1/Towards_Robuster_3DGS}     # byte copy of round 1 (smoke T002)
export INVENTORY=${INVENTORY:-/home/ryan/ws/vamr/wp4v2/data/reuse_inventory.tsv}                 # s00 reuse inventory
export CONDA_ENV=${CONDA_ENV:-nerfstudio_wp2}                       # used read-only, nothing is installed into it
export GPUS=${GPUS:-0}                                              # the only GPU these scripts may use
export THREADS=${THREADS:-8}                                        # CPU threads per run (WP2 and round 1 used 8)

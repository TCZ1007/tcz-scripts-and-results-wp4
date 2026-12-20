#!/usr/bin/env bash
# Pull the WP4 round-3 inputs of the diagnosis (PLAN.md §3) from the GPU host, read-only on the host.
# Keeps the host's relative paths under data/tool/ (host root /data/vamr/wp4v3/ = /home/ryan/ws/vamr/wp4v3/{data,outputs}).
# Then hashes every pulled file on the host and locally and writes data/MANIFEST.sha256 (host hashes) if they agree.
#   bash scripts/fetch_from_tool.sh            (from experiments/wp4-v4-pilot/)
set -euo pipefail
cd "$(dirname "$0")/.."
HOST=${HOST:-tool}; ROOT=${ROOT:-/data/vamr/wp4v3}
mkdir -p data/tool
rsync -a -m --filter="merge scripts/fetch_filter.txt" "$HOST:$ROOT/" data/tool/
(cd data/tool && find . -type f | LC_ALL=C sort | sed 's|^\./||') > data/FILES.txt
ssh "$HOST" "cd $ROOT && xargs -d '\n' sha256sum" < data/FILES.txt > data/.host.sha256
(cd data/tool && sha256sum -c --quiet ../.host.sha256) && mv data/.host.sha256 data/MANIFEST.sha256
echo "pulled $(wc -l < data/FILES.txt) files, $(du -sh data/tool | cut -f1); sha256 host = local"

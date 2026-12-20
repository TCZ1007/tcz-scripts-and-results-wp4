cd /home/ryan/ws/vamr/wp4v3
echo "== gpu"; nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | head; echo "== tmux"; tmux ls 2>&1 | head
echo "== figure sha"; sha256sum docs/figures/*.png | awk '{print substr($1,1,16), $2}'
echo "== doc sha"; sha256sum docs/results.md | cut -c1-16
echo "== files written since s12 start (2026-12-17 22:00) outside docs/scripts/logs"
find -H . data outputs -xdev -newermt "2026-12-17 22:00" -type f 2>/dev/null | grep -v -E '^\./(docs|scripts|logs)/' | head -20
echo "== written in docs/scripts/logs"; find . -newermt "2026-12-17 22:00" -type f \( -path './docs/*' -o -path './scripts/*' -o -path './logs/*' \) | head -30

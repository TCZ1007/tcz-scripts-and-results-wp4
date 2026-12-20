#!/usr/bin/env bash
# B1-pre (EXPERIMENT_PLAN §7, §9 R008): install the WP1 plugin into nerfstudio_wp1 ONLY, then test T8.
#   pip install -e scripts/ns_wp1_plugin --no-deps --no-build-isolation
# Records before/after: pip freeze, conda explicit list, `ns-train --help`, `ns-train splatfacto --help` (logs/env/16_*).
# T8 (logs/env/16_T8.json): splatfacto-depth-wp1 is listed after (not before); `ns-train splatfacto --help` byte-identical;
# pip freeze only gained plugin lines (nothing removed); conda list unchanged; a splatfacto config generated now with B0's
# arguments equals B0's config.yml; the B1 config with the same arguments differs from it only in the T1 whitelist.
# Then the offline tests run again with the plugin installed. Exit 0 iff everything passes. Never uninstalls by itself.
# Run: tmux new-session -d -s plugin "cd /home/ryan/ws/vamr/wp1 && scripts/16_install_plugin_t8.sh"
set -uo pipefail
WS=/home/ryan/ws/vamr/wp1
cd "$WS" || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp1 || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 COLUMNS=200 CUDA_VISIBLE_DEVICES=""
L=logs/env
LOG="$L/16_install_plugin_t8_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee "$LOG") 2>&1
die() { echo "ERROR: $*"; exit 2; }
exec 9>"$WS/.gpu.lock"; flock -n 9 || die "a WP1 run holds .gpu.lock; refusing to change the env during a run"
python -m pip show ns-wp1-plugin >/dev/null 2>&1 && die "ns-wp1-plugin already installed"
for f in 16_pip_freeze_before.txt 16_pip_freeze_after.txt 16_T8.json; do [[ ! -e "$L/$f" ]] || die "$L/$f exists; refusing to overwrite"; done
snap() {   # snap before|after
  python -m pip freeze > "$L/16_pip_freeze_$1.txt"
  "$CONDA_EXE" list --explicit --md5 -p "$CONDA_PREFIX" > "$L/16_conda_explicit_$1.txt"
  ns-train --help </dev/null > "$L/16_ns-train_help_$1.txt" 2>&1
  ns-train splatfacto --help </dev/null > "$L/16_ns-train_splatfacto_help_$1.txt" 2>&1
}
echo "=== $(date -Is) before"; snap before
echo "=== $(date -Is) install"
python -m pip install -e scripts/ns_wp1_plugin --no-deps --no-build-isolation </dev/null || die "pip install failed"
echo "=== $(date -Is) after"; snap after
echo "=== $(date -Is) T8 checks"
python - <<'PY'
import json, sys
sys.path.insert(0, "scripts")
import collect_run as cr
L = "logs/env/"
rd = lambda f: open(L + f).read()
chk, info = {}, {}
hb, ha = rd("16_ns-train_help_before.txt"), rd("16_ns-train_help_after.txt")
chk["method_listed_after_not_before"] = "splatfacto-depth-wp1" in ha and "splatfacto-depth-wp1" not in hb
chk["splatfacto_help_byte_identical"] = rd("16_ns-train_splatfacto_help_before.txt") == rd("16_ns-train_splatfacto_help_after.txt")
b, a = set(rd("16_pip_freeze_before.txt").splitlines()), set(rd("16_pip_freeze_after.txt").splitlines())
info["pip_added"], info["pip_removed"] = sorted(a - b), sorted(b - a)
chk["pip_only_plugin_lines_added"] = not info["pip_removed"] and bool(info["pip_added"]) and \
    all("ns_wp1_plugin" in l or "ns-wp1-plugin" in l for l in info["pip_added"])
chk["pip_before_equals_env_lock"] = rd("16_pip_freeze_before.txt") == open(cr.LOCK_PIP).read()
chk["conda_unchanged"] = rd("16_conda_explicit_before.txt") == rd("16_conda_explicit_after.txt")
chk["plugin_installed_now"] = cr.plugin_installed()
import tyro
from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion
common = ["--vis", "tensorboard", "--output-dir", "outputs", "--experiment-name", "B0_A", "--timestamp", "run"]
b0 = cr.load_config_yml("logs/train/B0_A/config.yml")
c_sf = tyro.cli(AnnotatedBaseConfigUnion, args=["splatfacto"] + common + cr.DP_ARGS)
c_b1 = tyro.cli(AnnotatedBaseConfigUnion, args=["splatfacto-depth-wp1"] + common + cr.DP_ARGS)
info["diff_new_splatfacto_vs_B0_config_yml"] = d0 = cr.config_diff_keys(b0, c_sf)
info["diff_new_b1_vs_B0_config_yml"] = d1 = cr.config_diff_keys(b0, c_b1)
chk["new_splatfacto_config_equals_B0"] = d0 == []
chk["b1_config_differs_only_in_T1_whitelist"] = set(d1) == cr.B1_T1_ALLOWED_DIFF
info["b1_depth_lambda"] = c_b1.pipeline.model.depth_lambda
info["b1_datamanager_target"] = repr(c_b1.pipeline.datamanager._target)
chk["b1_depth_lambda_0.2"] = c_b1.pipeline.model.depth_lambda == 0.2
out = {"checks": chk, "info": info, "all_pass": all(chk.values())}
json.dump(out, open(L + "16_T8.json", "w"), indent=1)
for k, v in chk.items(): print(("PASS " if v else "FAIL ") + "T8 " + k)
print(json.dumps(info, indent=1))
sys.exit(0 if out["all_pass"] else 1)
PY
t8=$?
echo "=== $(date -Is) offline tests with the plugin installed"
python scripts/tests/test_offline.py </dev/null > "$L/16_test_offline_after_install.txt" 2>&1; tr=$?
grep -c "^PASS" "$L/16_test_offline_after_install.txt"; grep -v "^PASS" "$L/16_test_offline_after_install.txt" | tail -5
echo "=== $(date -Is) DONE T8 exit=$t8 offline_tests exit=$tr"
[[ $t8 -eq 0 && $tr -eq 0 ]]

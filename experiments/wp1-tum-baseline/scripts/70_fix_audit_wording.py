"""Apply the wording fixes from refine-logs/EXPERIMENT_AUDIT.md (items 3, 4.1, 4.2, 7.3) to the English docs.
Each replacement must match exactly once, otherwise nothing is written."""
import sys, pathlib

D = pathlib.Path('/home/ryan/ws/vamr/wp1/docs')

EDITS = {
'results.md': [
(
"**Every number in this document comes from the three files `logs/train/{B0_A,B0b_A,B1_A}/summary.json`**\n"
"(differences are computed from the unrounded values).",
"**Every number in the result tables comes from the three files `logs/train/{B0_A,B0b_A,B1_A}/summary.json`**\n"
"(differences are computed from the unrounded values). Other facts come from other files: the date, the image size\n"
"and the protocol constants from `depth_metrics.json` and `render_export.json` of each run, the software versions\n"
"and the configuration from `run_meta.json` and `config.yml`, and the gates and thresholds from `collect_run.py`\n"
"and `tum_lib.py`."),
(
"on valid pixels (GT > 0, 0.1–5.0 m, alpha ≥ 0.5). The median GT depth,",
"on valid pixels (GT > 0, 0.1–5.0 m, alpha ≥ 0.5, finite prediction; the valid fraction is relative to all image\n"
"pixels). The median GT depth,"),
(
"- Every depth difference B1 − B0 is larger in magnitude than one rerun's difference (L1: −0.0817 m vs\n"
"  −0.0028 m; RMSE: −0.1454 m vs −0.0162 m).",
"- For L1, AbsRel, RMSE, δ < 1.25 and the median rendered depth, the B1 − B0 difference is larger in magnitude than\n"
"  one rerun's difference (L1: −0.0817 m vs −0.0028 m; RMSE: −0.1454 m vs −0.0162 m). The median GT depth and the\n"
"  valid pixel fraction do not change in either comparison."),
(
"   B1 − B0 use only \"larger / smaller than one rerun's difference\".\n",
"   B1 − B0 use only \"larger / smaller than one rerun's difference\". ε is not a noise floor, a variance, a\n"
"   confidence interval or a threshold for significance.\n"
"   The test views were also monitored during training: `val_filenames` equals `test_filenames`, and all 32 test\n"
"   views were evaluated every 1000 training steps. These numbers were not used to select a checkpoint, a model or a\n"
"   hyper-parameter (only the last checkpoint is kept), but the test split was monitored, not untouched.\n"),
],
'evaluation.md': [
(
"- One seed, one rerun (§8); 32 test views from one sequence and one split.\n",
"- One seed, one rerun (§8); 32 test views from one sequence and one split.\n"
"- The test views were monitored during training: `val_filenames` equals `test_filenames` and all 32 views were\n"
"  evaluated every 1000 steps (one view every 100 steps). The numbers were not used to select a checkpoint, a model\n"
"  or a hyper-parameter, but the test split was monitored, not untouched.\n"),
],
'data.md': [
(
"`outputs/<run>/splatfacto/run/dataparser_transforms.json`,",
"`outputs/<run>/<method>/run/dataparser_transforms.json` (`<method>` is `splatfacto` for M0, B0, B0b and\n"
"  `splatfacto-depth-wp1` for B1),"),
],
}

new = {}
for fn, edits in EDITS.items():
    t = (D / fn).read_text()
    for old, rep in edits:
        n = t.count(old)
        if n != 1:
            sys.exit(f'{fn}: expected 1 match, got {n} for: {old[:60]!r}')
        t = t.replace(old, rep)
    new[fn] = t
for fn, t in new.items():
    (D / fn).write_text(t)
    print('patched', fn)

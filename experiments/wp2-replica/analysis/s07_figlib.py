"""wp2-replica s07: shared readers for the figure script (stdlib only). Adapted copy of WP2 v2 scripts/s12_figlib.py
(s07, 2026-12-06): wp2-replica paths and scenes (room0, office0), 4 kinds, va only, no interaction. Original docstring:
WP2 v2 s12: shared readers for the figure script (stdlib only).

Reads only s11-locked products in the mirror of the scoring hub (remote-mirror/va/outputs/):
  <scene>/report_val_frozen/ (validation = the frozen tables; report_val is byte-identical, s11 cmp) and
  <scene>/report_test/: levels.csv, onset_collapse.csv, per_view.csv, scores_<split>.json, trajectory.csv, interaction.csv;
  manifest.lock.json (run list), excluded_attempts.json, data/<scene_dir>/{views.json,split.json}.
The figure script plots these values; scripts/figure_asserts.py checks them against an independent recomputation
(scripts/s11_results_lib.py, which reads the per-view metrics and run records) and against the run files.
"""
import csv
import hashlib
import json
import os

H = os.environ.get('S07_H') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # wp2-replica/ (S07_H: test copy)
MIR = H  # pub-vamr: the experiment folder is the mirrored va workspace
OUT = os.path.join(MIR, 'outputs')
CACHE = os.environ.get('S07_CACHE') or os.path.join(H, '.fig_cache')  # fetched render sources (wp2-replica/.gitignore, big)
FIGDIR = os.environ.get('S07_FIGDIR') or os.path.join(H, 'figures')  # local build of the figures (pushed to va docs/figures)
SCENES = ('room0', 'office0')
SCENE_DIR = {'room0': 'room0', 'office0': 'office0'}
SCENE_NAME = {'room0': 'Replica room0', 'office0': 'Replica office0'}
KINDS = ('pose_rot', 'pose_trans', 'blur', 'exposure')
GEOM = ('pose_rot', 'pose_trans')
ARM_KINDS = {'fixed': KINDS, 'so3': GEOM}
UNIT = {'pose_rot': '°', 'pose_trans': 'cm', 'blur': 's', 'exposure': 'EV'}
VIEWS = ('V-near', 'V-mid', 'V-far')
PRIMARY = 'aligned'          # primary score: aligned for pose kinds; identical to unaligned (identity) for the others
READ = {}


def _track(p):
    with open(p, 'rb') as f:
        READ[os.path.relpath(p, H)] = hashlib.sha256(f.read()).hexdigest()
    return p


def sha256(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def jload(p):
    with open(_track(p)) as f:
        return json.load(f)


def rows(p):
    with open(_track(p), newline='') as f:
        return list(csv.DictReader(f))


def rdir(scene, split):
    return os.path.join(OUT, scene, 'report_val_frozen' if split == 'val' else 'report_test')


def levels(scene, split, st=PRIMARY):
    """{(arm, kind): [row, ...] sorted by level} with lists decoded"""
    out = {}
    for r in rows(os.path.join(rdir(scene, split), 'levels.csv')):
        if r['score_type'] != st:
            continue
        d = dict(r)
        for k in ('k_ok', 'realized', 'q', 'classes', 'poor_flags', 'm_ssim', 'psnr', 'qd', 'depth_classes'):
            d[k] = json.loads(r[k])
        for k in ('coarse', 'poor', 'poor_decidable'):
            if r[k] not in ('True', 'False'):
                raise ValueError('bad bool %s=%r' % (k, r[k]))
            d[k] = r[k] == 'True'
        for k in ('level', 'n', 'nS', 'nD', 'nP', 'delta_psnr', 'delta_ssim'):
            d[k] = float(r[k]) if k in ('level', 'delta_psnr', 'delta_ssim') else int(r[k])
        out.setdefault((r['arm'], r['kind']), []).append(d)
    for v in out.values():
        v.sort(key=lambda x: x['level'])
    return out


def onset(scene, split, st=PRIMARY):
    out = {}
    for r in rows(os.path.join(rdir(scene, split), 'onset_collapse.csv')):
        if r['score_type'] != st:
            continue
        d = dict(r)
        d['psnr_b'] = json.loads(r['psnr_b'])
        d['votes'] = json.loads(r['votes'])
        for k in ('l_S', 'l_D', 'l_P', 'ceiling'):
            d[k] = float(r[k]) if r[k] != '' else None
        out[(r['arm'], r['kind'])] = d
    return out


def scores(scene, split):
    return jload(os.path.join(rdir(scene, split), 'scores_%s.json' % split))


def per_view(scene, split, st=PRIMARY):
    """{run_id: {view: {metric: value}}} for the primary score type"""
    out = {}
    for r in rows(os.path.join(rdir(scene, split), 'per_view.csv')):
        if r['score_type'] != st:
            continue
        out.setdefault(r['run_id'], {})[r['view']] = {k: float(r[k]) for k in ('ssim', 'psnr', 'lpips', 'mae', 'cov')}
    return out


def trajectory(scene, split='val'):
    return rows(os.path.join(rdir(scene, split), 'trajectory.csv'))


def views_json(scene):
    return jload(os.path.join(MIR, 'data', SCENE_DIR[scene], 'views.json'))


def split_json(scene):
    return jload(os.path.join(MIR, 'data', SCENE_DIR[scene], 'split.json'))


def excluded():
    return {(x['run_id'], int(x['attempt'])) for x in jload(os.path.join(OUT, 'excluded_attempts.json'))}


def fmt_level_id(kind, lv):
    """run-id spelling of a level (v2_runs.make_run_id: '.3g' with p for the point, unit suffix)"""
    suf = {'pose_rot': 'deg', 'pose_trans': 'cm', 'blur': 's', 'exposure': 'ev'}[kind]
    s = format(float(lv), '.3g')
    return s.replace('.', 'p') + suf


def run_id(scene, kind, lv, k, arm):
    if kind == 'clean':
        return '%s_clean_k%d_%s' % (scene, k, arm)
    return '%s_%s_%s_k%d_%s' % (scene, kind, fmt_level_id(kind, lv), k, arm)


def render_selection(scene, arm, kind):
    """v2 s12 rule (v2 DECISIONS S12-2), unchanged: columns of fig_renders_<scene>_val_<arm>_<kind> from the validation primary-score
    verdicts: clean (k0) | last stable ℓ_S | first degraded ℓ_D | collapse ℓ_P, or the strongest tested level if there is
    no collapse; a level already shown is not repeated. wp2-replica S07-1: the strongest tested level is added as the
    last column when it is not already shown (many Replica cells degrade at the smallest level). Each level uses its smallest successful repeat k.
    -> [(role, level or None, k, run_id)]"""
    lv = levels(scene, 'val')[(arm, kind)]
    oc = onset(scene, 'val')[(arm, kind)]
    by = {r['level']: r for r in lv}
    cols = [('clean', None, 0, run_id(scene, 'clean', None, 0, arm))]
    want = []
    if oc['l_S'] is not None:
        want.append(('last stable', oc['l_S']))
    if oc['l_D'] is not None:
        want.append(('first degraded', oc['l_D']))
    if oc['l_P'] is not None:
        want.append(('collapse', oc['l_P']))
    else:
        want.append(('strongest', lv[-1]['level']))
    if all(l != lv[-1]['level'] for _, l in want):        # wp2-replica S07-1: the strongest level is always shown
        want.append(('strongest', lv[-1]['level']))
    for role, l in want:
        prev = [i for i, c in enumerate(cols) if c[1] == l]
        if prev:                                            # same level twice (e.g. ℓ_D = ℓ_P): one column, both roles
            i = prev[0]
            cols[i] = (cols[i][0] + ' = ' + role,) + cols[i][1:]
            continue
        k = min(by[l]['k_ok'])
        cols.append((role, l, k, run_id(scene, kind, l, k, arm)))
    return cols

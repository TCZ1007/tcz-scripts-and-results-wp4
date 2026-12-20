#!/usr/bin/env python
"""WP2 v2 part B (s04) scoring library — EXPERIMENT_PLAN §6 (frozen), §7.4 interaction. Pure numpy; no torch.
Written in s04 (2026-12-02). Every rule cites its plan section; changing one is a plan revision (§15).

Inputs are per-view tables: {view_name: {"ssim", "psnr", "lpips", "mae", "rmse", "absrel", "cov"}} (one per run, split and
score type); `views` = the frozen view list of the split (order from split.json / calibration).
  (a) §6.2  pass_c(v) = SSIM_x(v) >= min_{r in C_c} SSIM_r(v); q_c = mean_v pass_c; q = mean_c q_c (5 four-reference sets);
            clean ref c: q_LOO(c) = q_c(c). Calibration: q_min, q_range, w = max(q_range, 1/|V|), m_c, m_bar, m_min,
            m_range, c_poor = m_min - m_range, delta_poor = c_poor - m_bar. stable <=> q >= q_min; poor <=> degraded and
            m_x <= c_poor and q <= q_low + w (q_low from val_frozen.json; None -> poor not decidable).
            Non-finite: SSIM -> view fails (a) and counts -1 in m_x; PSNR -> 0 dB in means; LPIPS -> 1 in means.
  §6.3      votes (lead by two), n = 0 -> missing.     §6.4 onset (l_S, l_D], collapse = two adjacent reproducibly poor.
  (b) §6.6  delta PSNR vs mean clean PSNR, largest prefix <= 1 dB, log-severity interpolation.
  (c) §6.7  MAE <= max ref MAE and cov >= min ref cov, views excluded where any clean ref MAE is NaN or cov undefined.
  §7.4      interaction on same-seed quartets.
"""
import math

import numpy as np

N_CLEAN = 5                       # plan §6.1: seeds 0..4
PSNR_TOL_DB = 1.0                 # plan §6.6
SSIM_NONFINITE = -1.0             # plan §6.2 (SSIM lower bound)
PSNR_NONFINITE = 0.0              # plan §6.2
LPIPS_NONFINITE = 1.0             # plan §6.2
VOTE_LEAD = 2                     # plan §6.3 "lead by two"
RULES_VERSION = "EXPERIMENT_PLAN 2026-12-02 frozen (s02), §6/§7"


class ScoringError(RuntimeError):
    pass


def _f(x):
    """float or NaN (None / missing / non-numeric -> NaN)"""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return x


def isfin(x):
    return math.isfinite(_f(x))


# ============================================================================== per-run summaries (§6.2, §6.6)
def run_means(table, views):
    """mean SSIM (non-finite -> -1), PSNR (-> 0), LPIPS (-> 1) over the view list; counts of non-finite values.
    A view missing from the table raises (plan §6.2: missing view = failed run check)."""
    if not views:
        raise ScoringError("|V| = 0 (plan §6.2: impossible, stop)")
    miss = [v for v in views if v not in table]
    if miss:
        raise ScoringError("views missing from metric table: %s" % miss[:5])
    s, p, l = [], [], []
    nf = {"ssim": 0, "psnr": 0, "lpips": 0}
    for v in views:
        r = table[v]
        a, b, c = _f(r.get("ssim")), _f(r.get("psnr")), _f(r.get("lpips"))
        if not math.isfinite(a):
            nf["ssim"] += 1
            a = SSIM_NONFINITE
        if not math.isfinite(b):
            nf["psnr"] += 1
            b = PSNR_NONFINITE
        if not math.isfinite(c):
            nf["lpips"] += 1
            c = LPIPS_NONFINITE
        s.append(a)
        p.append(b)
        l.append(c)
    return {"m_ssim": float(np.mean(s)), "psnr": float(np.mean(p)), "lpips": float(np.mean(l)), "nonfinite": nf}


def ref_sets(n=N_CLEAN):
    """C_c = all clean refs except c (plan §0)"""
    return [[r for r in range(n) if r != c] for c in range(n)]


def q_against(table_x, ref_tables, views):
    """q_c for one reference set: mean_v [SSIM_x(v) >= min_r SSIM_r(v)]; non-finite SSIM_x fails the view.
    A view missing from the run's table raises (plan §6.2: missing view = failed run check)."""
    if not views:
        raise ScoringError("|V| = 0 (plan §6.2: impossible, stop)")
    miss = [v for v in views if v not in table_x or any(v not in t for t in ref_tables)]
    if miss:
        raise ScoringError("views missing from metric table: %s" % miss[:5])
    passed = []
    for v in views:
        x = _f(table_x[v].get("ssim"))
        ref = [_f(t[v].get("ssim")) for t in ref_tables]
        if not all(math.isfinite(r) for r in ref):
            raise ScoringError("clean reference SSIM non-finite at view %s (clean check must have failed)" % v)
        passed.append(math.isfinite(x) and x >= min(ref))
    return float(np.mean(passed)), passed


def q_run(table_x, clean_tables, views):
    """plan §6.2: q(x) = (1/5) sum_c q_c(x) over the five 4-reference sets"""
    if len(clean_tables) != N_CLEAN:
        raise ScoringError("need %d clean reference tables, got %d" % (N_CLEAN, len(clean_tables)))
    qs = [q_against(table_x, [clean_tables[r] for r in rs], views)[0] for rs in ref_sets()]
    return float(np.mean(qs)), qs


# ================================================================================= (c) depth (§6.7)
def depth_excluded_views(clean_tables, views):
    """views where any clean ref has MAE NaN or coverage undefined (NaN) -> excluded from (c) for every run"""
    out = []
    for v in views:
        if any(not isfin(t[v].get("mae")) or not isfin(t[v].get("cov")) for t in clean_tables):
            out.append(v)
    return out


def qd_against(table_x, ref_tables, views_d, mae_only=False):
    passed = []
    for v in views_d:
        mae = _f(table_x[v].get("mae"))
        cov = _f(table_x[v].get("cov"))
        mx = max(_f(t[v].get("mae")) for t in ref_tables)
        cm = min(_f(t[v].get("cov")) for t in ref_tables)
        ok = math.isfinite(mae) and mae <= mx
        if not mae_only:
            ok = ok and math.isfinite(cov) and cov >= cm
        passed.append(ok)
    return float(np.mean(passed)) if passed else float("nan")


def qd_run(table_x, clean_tables, views, mae_only=False):
    vd = [v for v in views if v not in set(depth_excluded_views(clean_tables, views))]
    if not vd:
        return float("nan"), []
    qs = [qd_against(table_x, [clean_tables[r] for r in rs], vd, mae_only) for rs in ref_sets()]
    return float(np.mean(qs)), qs


# =============================================================================== calibration (§6.5)
def calibrate(clean_tables, views):
    """plan §6.2/§6.5 from the 5 clean refs (index = seed) on one split + score type. Raises on non-finite clean
    SSIM/PSNR/LPIPS (plan §6.2: clean check failure)."""
    if len(clean_tables) != N_CLEAN:
        raise ScoringError("calibration needs exactly %d clean refs" % N_CLEAN)
    if not views:
        raise ScoringError("|V| = 0 (plan §6.2: impossible, stop)")
    for c, t in enumerate(clean_tables):
        for v in views:
            if v not in t:
                raise ScoringError("clean ref %d misses view %s" % (c, v))
            for key in ("ssim", "psnr", "lpips"):
                if not isfin(t[v].get(key)):
                    raise ScoringError("clean ref %d view %s %s non-finite (plan §6.2: clean check fails)" % (c, v, key))
    q_loo = []
    for c in range(N_CLEAN):
        q_loo.append(q_against(clean_tables[c], [clean_tables[r] for r in range(N_CLEAN) if r != c], views)[0])
    q_min, q_max = min(q_loo), max(q_loo)
    q_range = q_max - q_min
    w = max(q_range, 1.0 / len(views))
    means = [run_means(t, views) for t in clean_tables]
    m = [x["m_ssim"] for x in means]
    psnr = [x["psnr"] for x in means]
    m_bar = float(np.mean(m))
    m_min, m_range = min(m), max(m) - min(m)
    c_poor = m_min - m_range
    excl = depth_excluded_views(clean_tables, views)
    vd = [v for v in views if v not in set(excl)]
    qd_loo, qd_mae_loo = [], []
    for c in range(N_CLEAN):
        others = [clean_tables[r] for r in range(N_CLEAN) if r != c]
        qd_loo.append(qd_against(clean_tables[c], others, vd) if vd else float("nan"))
        qd_mae_loo.append(qd_against(clean_tables[c], others, vd, mae_only=True) if vd else float("nan"))
    return {"views": list(views), "n_views": len(views),
            "q_loo": q_loo, "q_min": q_min, "q_range": q_range, "w": w,
            "m": m, "m_bar": m_bar, "m_min": m_min, "m_range": m_range, "c_poor": c_poor, "delta_poor": c_poor - m_bar,
            "psnr_per_run": psnr, "psnr_mean": float(np.mean(psnr)), "psnr_min": min(psnr), "psnr_max": max(psnr),
            "psnr_range": max(psnr) - min(psnr), "lpips_per_run": [x["lpips"] for x in means],
            "depth_excluded_views": excl, "qd_loo": qd_loo,
            "qd_min": (min(qd_loo) if vd else float("nan")), "qd_mae_only_loo": qd_mae_loo,
            "qd_mae_only_min": (min(qd_mae_loo) if vd else float("nan"))}


GLOBAL_THRESHOLDS = ("q_min", "w", "c_poor", "qd_min", "qd_mae_only_min", "m_range")


# ================================================================================ verdicts (§6.2, §6.3)
def run_verdict(table_x, clean_tables, views, thr, q_low=None):
    """one run: q, m_x, (a) class; poor only if q_low is given (val_frozen). thr = global thresholds (from val calibration,
    never recomputed on test, plan §6.5 / §4.7 #4). Also depth (c) and the MAE-only column."""
    q, qs = q_run(table_x, clean_tables, views)
    mm = run_means(table_x, views)
    stable = q >= thr["q_min"]
    poor = None
    if not stable and q_low is not None and isfin(q_low):
        poor = bool(mm["m_ssim"] <= thr["c_poor"] and q <= float(q_low) + thr["w"])
    elif stable:
        poor = False
    qd, _ = qd_run(table_x, clean_tables, views)
    qdm, _ = qd_run(table_x, clean_tables, views, mae_only=True)
    dv = None
    if isfin(qd) and isfin(thr.get("qd_min")):
        dv = "stable" if qd >= thr["qd_min"] else "degraded"
    return {"q": q, "q_c": qs, "m_ssim": mm["m_ssim"], "psnr": mm["psnr"], "lpips": mm["lpips"],
            "nonfinite": mm["nonfinite"], "class": "stable" if stable else "degraded", "poor": poor,
            "qd": qd, "qd_mae_only": qdm, "depth_class": dv,
            "thresholds_used": {k: thr.get(k) for k in GLOBAL_THRESHOLDS}, "q_low_used": q_low}


def clean_loo_verdict(table_c, clean_tables, c, views, thr):
    """plan §6.2 / §6.5: a clean reference c is scored leave-one-out against the other 4 refs (q_LOO(c) = q_c(c)); it is
    drawn as 'leave-one-out, 4 references' and never enters a level vote"""
    if len(clean_tables) != N_CLEAN or not isinstance(c, int) or not 0 <= c < N_CLEAN:
        raise ScoringError("clean LOO needs %d clean tables and 0 <= c < %d (got %d, %r)" % (N_CLEAN, N_CLEAN,
                                                                                            len(clean_tables), c))
    for v in views:
        for key in ("ssim", "psnr", "lpips"):
            if v not in table_c or not isfin(table_c[v].get(key)):
                raise ScoringError("clean ref %d view %s %s missing/non-finite (plan §6.2: clean check fails)" % (c, v, key))
    others = [clean_tables[r] for r in range(N_CLEAN) if r != c]
    q, _ = q_against(table_c, others, views)
    mm = run_means(table_c, views)
    return {"q": q, "q_c": [q], "m_ssim": mm["m_ssim"], "psnr": mm["psnr"], "lpips": mm["lpips"],
            "nonfinite": mm["nonfinite"], "class": "stable" if q >= thr["q_min"] else "degraded", "poor": None,
            "qd": None, "qd_mae_only": None, "depth_class": None, "loo": True,
            "thresholds_used": {k: thr.get(k) for k in GLOBAL_THRESHOLDS}, "q_low_used": None}


def vote(classes, poor_flags=None):
    """plan §6.3 vote table: classes = list of 'stable'/'degraded' of the successful repeats.
    -> {'n', 'nS', 'nD', 'nP', 'verdict' in stable/degraded/mixed/missing, 'poor' bool}"""
    n = len(classes)
    nS = sum(1 for c in classes if c == "stable")
    nD = sum(1 for c in classes if c == "degraded")
    if nS + nD != n:
        raise ScoringError("unknown class in %s" % classes)
    pf = list(poor_flags) if poor_flags is not None else []
    nP = sum(1 for p in pf if p is True)
    if n == 0:
        verdict = "missing"
    elif nS - nD >= VOTE_LEAD:
        verdict = "stable"
    elif nD - nS >= VOTE_LEAD:
        verdict = "degraded"
    else:
        verdict = "mixed"
    poor_decidable = n > 0 and len(pf) == n and all(p is not None for p in pf)
    poor = bool(poor_decidable and nP - (n - nP) >= VOTE_LEAD)
    return {"n": n, "nS": nS, "nD": nD, "nP": nP, "verdict": verdict, "poor": poor, "poor_decidable": poor_decidable}


# ============================================================================== onset / collapse (§6.4)
def _rng(vals):
    v = [float(x) for x in vals if isfin(x)]
    return [min(v), max(v)] if v else [None, None]


def onset_collapse(levels, ceiling=None):
    """levels: list of {'level': requested, 'realized': [l_hat per successful repeat], 'verdict', 'poor', 'poor_decidable'}
    for one (scene, arm, kind, score type), any order. ceiling = l_ceil (configured ceiling, levels.json)."""
    L = sorted(levels, key=lambda d: float(d["level"]))
    missing = [d["level"] for d in L if d["verdict"] == "missing"]
    E = [d for d in L if d["verdict"] != "missing"]
    out = {"missing_levels": missing, "levels_evaluated": [d["level"] for d in E]}
    if not E:
        out.update(onset_case="insufficient", onset="insufficient evidence (all levels missing)", l_S=None, l_D=None,
                   collapse_case="insufficient", collapse="insufficient evidence (all levels missing)", l_P=None,
                   recovered_after_onset=[], recovered_after_collapse=[], mixed_in_interval=[])
        return out
    deg = [i for i, d in enumerate(E) if d["verdict"] == "degraded"]
    if not deg:
        top = E[-1]
        txt = "onset not observed within the evaluable tested range; strongest evaluable level %r" % top["level"]
        if ceiling is not None and float(top["level"]) == float(ceiling):
            txt += " (configured ceiling reached)"
        if any(float(m) > float(top["level"]) for m in missing):
            txt += "; stronger levels insufficient evidence (missing)"
        out.update(onset_case="not_observed", onset=txt, l_S=None, l_D=None, strongest_evaluable=top["level"],
                   recovered_after_onset=[], mixed_in_interval=[])
    else:
        iD = deg[0]
        lD = E[iD]
        st = [i for i in range(iD) if E[i]["verdict"] == "stable"]
        if not st:
            out.update(onset_case="at_or_below_smallest", onset="onset not above the smallest tested level %r (interval (0, %r])"
                       % (lD["level"], lD["level"]), l_S=None, l_D=lD["level"], realized_D=_rng(lD["realized"]),
                       mixed_in_interval=[E[i]["level"] for i in range(iD) if E[i]["verdict"] == "mixed"])
        else:
            iS = st[-1]
            lS = E[iS]
            out.update(onset_case="interval", onset="onset in (%r, %r]" % (lS["level"], lD["level"]), l_S=lS["level"],
                       l_D=lD["level"], realized_S=_rng(lS["realized"]), realized_D=_rng(lD["realized"]),
                       mixed_in_interval=[E[i]["level"] for i in range(iS + 1, iD) if E[i]["verdict"] == "mixed"])
        out["recovered_after_onset"] = [E[i]["level"] for i in range(iD + 1, len(E)) if E[i]["verdict"] == "stable"]
    # collapse: smallest l_P with l_P and the next evaluated level both reproducibly poor
    if not all(d.get("poor_decidable") for d in E):
        out.update(collapse_case="pending", collapse="poor not decidable (q_low not frozen or a repeat lacks it)", l_P=None,
                   recovered_after_collapse=[])
        return out
    iP = None
    for i in range(len(E) - 1):
        if E[i]["poor"] and E[i + 1]["poor"]:
            iP = i
            break
    if iP is not None:
        out.update(collapse_case="collapse", collapse="collapse at %r (two adjacent reproducibly poor levels %r, %r)"
                   % (E[iP]["level"], E[iP]["level"], E[iP + 1]["level"]), l_P=E[iP]["level"],
                   recovered_after_collapse=[E[i]["level"] for i in range(iP + 1, len(E)) if not E[i]["poor"]])
    elif E[-1]["poor"] and not any(d["poor"] for d in E[:-1]) and not any(float(m) > float(E[-1]["level"]) for m in missing):
        out.update(collapse_case="strongest_poor_only", collapse="strongest level %r reproducibly poor, but no second level "
                   "within the ceiling to test (stop reason: input bound)" % E[-1]["level"], l_P=None,
                   recovered_after_collapse=[])
    elif E[-1]["poor"] and any(float(m) > float(E[-1]["level"]) for m in missing):
        out.update(collapse_case="strongest_evaluable_poor_missing_above",
                   collapse="strongest evaluable level %r reproducibly poor; stronger levels missing (insufficient evidence)"
                   % E[-1]["level"], l_P=None, recovered_after_collapse=[])
    else:
        poor_lv = [d["level"] for d in E if d["poor"]]
        out.update(collapse_case="not_observed", collapse="collapse not observed within the tested range" +
                   ("" if not poor_lv else " (reproducibly poor but not adjacent: %s)" % poor_lv), l_P=None,
                   recovered_after_collapse=[])
    return out


# ================================================================================== (b) PSNR (§6.6)
def psnr_threshold(levels, clean_psnr_mean, tol=PSNR_TOL_DB):
    """levels: [{'level', 'realized': [...], 'psnr': [run mean PSNR per successful repeat]}] (missing levels have
    psnr == [] and are skipped). -> dict with delta per level, l_tol, crossing."""
    L = sorted([d for d in levels if d["psnr"]], key=lambda d: float(d["level"]))
    skipped = sorted(float(d["level"]) for d in levels if not d["psnr"])
    rows = []
    for d in L:
        rows.append({"level": d["level"], "delta_psnr": float(clean_psnr_mean - np.mean([_f(p) if isfin(p) else PSNR_NONFINITE
                                                                                          for p in d["psnr"]])),
                     "realized_mean": float(np.mean([float(x) for x in d["realized"]])) if d["realized"] else float("nan")})
    out = {"rows": rows, "skipped_missing": skipped}
    if not rows:
        out.update(case="insufficient", l_tol=None, crossing=None, text="insufficient evidence / not available")
        return out
    j = -1
    for i, r in enumerate(rows):
        if r["delta_psnr"] <= tol:
            j = i
        else:
            break
    if j < 0:
        out.update(case="first_exceeds", l_tol=None, crossing=None, text="smallest tested level already exceeds %g dB" % tol)
        return out
    out["l_tol"] = rows[j]["level"]
    if j == len(rows) - 1:
        out.update(case="no_crossing", crossing=None, text="no crossing (not exceeded within the tested range)")
        return out
    a, b = rows[j], rows[j + 1]
    xa, xb = a["realized_mean"], b["realized_mean"]
    if not (isfin(xa) and isfin(xb)) or xa <= 0 or xb <= 0 or xa == xb:
        out.update(case="degenerate", crossing=None, text="no crossing (severity degenerate)")
        return out
    t = (tol - a["delta_psnr"]) / (b["delta_psnr"] - a["delta_psnr"])
    out.update(case="interpolated", crossing=float(math.exp(math.log(xa) + t * (math.log(xb) - math.log(xa)))),
               text="interpolated")
    return out


# ================================================================================ interaction (§7.4)
def interaction(cells, m_range):
    """cells: {cell_name: {k: {'clean': (seed, m), 'A': m|None, 'B': m|None, 'AB': m|None}}} with k in {0, 1}.
    A quartet whose clean run seed != k is REJECTED (raises, plan §4.7 #4 (iii)). A missing single/joint run -> incomplete.
    -> {cell: {'I': {k: value|None}, 'complete': {k: bool}, 'interaction': bool, 'sign', 'text'}}"""
    out = {}
    for name, per_k in cells.items():
        I, comp = {}, {}
        for k in (0, 1):
            q = per_k.get(k) or per_k.get(str(k))
            if q is None:
                I[k], comp[k] = None, False
                continue
            seed, mc = q["clean"]
            if int(seed) != int(k):
                raise ScoringError("quartet %s k=%d uses a clean run with seed %s (must equal k; plan §7.4)" % (name, k, seed))
            if any(q.get(x) is None or not isfin(q.get(x)) for x in ("A", "B", "AB")) or not isfin(mc):
                I[k], comp[k] = None, False
                continue
            dA, dB, dAB = mc - q["A"], mc - q["B"], mc - q["AB"]
            I[k], comp[k] = float(dAB - (dA + dB)), True
        has = (comp[0] and comp[1] and abs(I[0]) > m_range and abs(I[1]) > m_range and np.sign(I[0]) == np.sign(I[1])
               and I[0] != 0)
        sign = None
        text = "no interaction detected"
        if not (comp[0] and comp[1]):
            text = "incomplete quartet(s); no interaction detected"
        if has:
            sign = "+" if I[0] > 0 else "-"
            text = ("joint loss larger than the sum of the single losses" if sign == "+"
                    else "joint loss smaller than the sum of the single losses")
        out[name] = {"I": I, "complete": comp, "interaction": bool(has), "sign": sign, "text": text, "m_range": m_range}
    return out


# ============================================================================== densify / joint (§7.2, §7.4)
def round3(x):
    return float(format(float(x), ".3g"))


def midpoint(kind, a, b, real_a, real_b, l0):
    """plan §7.2 geometric midpoint. Continuous kinds: round3(sqrt(ab)) if min(real_b) - max(real_a) >= 2 l0 and the ranges
    do not overlap; stride: nearest integer strictly between a and b to sqrt(ab) (ties -> smaller). None -> 'resolution'."""
    g = math.sqrt(float(a) * float(b))
    if kind == "stride":
        cands = [i for i in range(int(a) + 1, int(b))]
        if not cands:
            return None, "resolution (no integer strictly between %s and %s)" % (a, b)
        best = min(cands, key=lambda i: (abs(i - g), i))
        return best, "stride integer nearest sqrt(ab) = %.4f" % g
    ra = [float(x) for x in real_a if isfin(x)]
    rb = [float(x) for x in real_b if isfin(x)]
    if not ra or not rb:
        return None, "resolution (no realized severities at an end)"
    gap = min(rb) - max(ra)
    if gap >= 2.0 * float(l0) and min(rb) > max(ra):
        m = round3(g)
        if not (float(a) < m < float(b)):
            return None, "resolution (round3(sqrt(ab)) = %r not strictly between ends)" % m
        return m, "gap %.6g >= 2 l0 = %.6g, ranges do not overlap" % (gap, 2 * float(l0))
    return None, "resolution (gap %.6g < 2 l0 = %.6g or realized ranges overlap)" % (gap, 2 * float(l0))


def densify_kind(kind, levels, verdicts, realized, l0, done=(), input_hash=None):
    """plan §7.2 pseudocode for one kind (fixed arm, primary score).
    levels: the 6 coarse levels (ascending); verdicts[j] in stable/degraded/mixed/missing; realized[j] = list of l_hat of
    the successful coarse repeats; done = set of (level, k) already run; input_hash(level, k) -> hash or None (dedupe).
    -> {'V', 'jS', 'jD', 'mid', 'mid_reason', 'runs', 'stop', 'dropped'}"""
    V = list(verdicts)
    assert len(V) == len(levels) == 6
    jD = next((j for j in range(6) if V[j] == "degraded"), None)
    jS = max([j for j in range(jD) if V[j] == "stable"], default=None) if jD is not None else None

    def M(js):
        return [j for j in js if V[j] == "mixed"]

    runs, mid, mid_reason = [], None, None
    if jD is not None and jS is not None:
        if jD - jS == 1:
            mid, mid_reason = midpoint(kind, levels[jS], levels[jD], realized[jS], realized[jD], l0)
            if mid is not None:
                runs += [(mid, 0), (mid, 1), (mid, 2)]
                stop = "A1: onset bracketed; midpoint + third repeats"
            else:
                stop = "A2: onset bracketed; no midpoint (resolution)"
            runs += [(levels[jS], 2), (levels[jD], 2)]
        else:
            runs += [(levels[jS], 2), (levels[jD], 2)]
            for j in M(range(jS + 1, jD))[:2]:
                runs += [(levels[j], 2), (levels[j], 3)]
            stop = "A3: onset bracketed with non-reproducible levels between; repeats added"
    elif jD is not None:
        runs += [(levels[jD], 2)]
        for j in M(range(0, jD))[:2]:
            runs += [(levels[j], 2), (levels[j], 3)]
        stop = ("B0: onset at or below the smallest tested level" if jD == 0
                else "B1: onset at or below l[jD]; no reproducibly stable level below")
    elif all(v == "missing" for v in V):
        stop = "D: insufficient evidence (no successful coarse runs); no densify runs"
    else:
        jstar = max(j for j in range(6) if V[j] != "missing")
        for j in sorted(M(range(0, 6)), reverse=True)[:3]:
            runs += [(levels[j], 2), (levels[j], 3)]
        base = "onset not observed up to l[%d]" % jstar + (" = configured ceiling" if jstar == 5
                                                           else "; levels above l[%d] missing (insufficient evidence)" % jstar)
        stop = ("C1: " + base + "; repeats added to mixed levels") if runs else ("C2: " + base + "; no densify runs")
    kept, dropped, seen_lk, seen_h = [], [], set(done), set()
    if input_hash is not None:
        for (lv, kk) in done:
            h = input_hash(lv, kk)
            if h:
                seen_h.add(h)
    for lv, kk in runs:
        key = (float(lv), int(kk))
        if key in {(float(a), int(b)) for a, b in seen_lk}:
            dropped.append({"level": lv, "k": kk, "reason": "already ran or listed earlier"})
            continue
        h = input_hash(lv, kk) if input_hash is not None else None
        if h is not None and h in seen_h:
            dropped.append({"level": lv, "k": kk, "reason": "identical input"})
            continue
        kept.append((lv, kk))
        seen_lk.add(key)
        if h is not None:
            seen_h.add(h)
    if len(kept) > 6:
        raise ScoringError("densify plan for %s has %d runs > 6" % (kind, len(kept)))
    return {"V": V, "jS": jS, "jD": jD, "mid": mid, "mid_reason": mid_reason, "runs": kept, "stop": stop,
            "dropped": dropped}


def joint_axis(levels, verdicts):
    """plan §7.4 axis rule for one kind from the coarse verdicts -> (low, high, flag)"""
    V = list(verdicts)
    jD = next((j for j in range(6) if V[j] == "degraded"), None)
    jS = max([j for j in range(jD) if V[j] == "stable"], default=None) if jD is not None else None
    if jD is not None and jS is not None:
        return levels[jS], levels[jD], "last tolerated / first degraded"
    if jD is not None:
        if jD == 0:
            return levels[0], levels[1], "no tolerated level (jD = 0 -> l[0], l[1])"
        return levels[jD - 1], levels[jD], "no tolerated level"
    return levels[4], levels[5], "no degraded level"

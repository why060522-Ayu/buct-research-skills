"""Statistics with an explicit decision trail.

Every number written into the report comes from the dict this module returns,
so the report, the figure caption and result.json share one source of truth.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

try:
    from scipy import stats as sps
except Exception:  # pragma: no cover
    sps = None


def describe(x: pd.Series) -> dict:
    s = pd.to_numeric(x, errors="coerce").dropna()
    n = int(len(s))
    out = {"n": n, "missing": int(len(x) - n)}
    if n == 0:
        out.update({"mean": None, "sd": None, "median": None, "iqr": None, "min": None, "max": None})
        return out
    q1, q3 = (float(s.quantile(0.25)), float(s.quantile(0.75)))
    out.update({
        "mean": round(float(s.mean()), 4),
        "sd": round(float(s.std(ddof=1)), 4) if n > 1 else None,
        "median": round(float(s.median()), 4),
        "q1": round(q1, 4), "q3": round(q3, 4), "iqr": round(q3 - q1, 4),
        "min": round(float(s.min()), 4), "max": round(float(s.max()), 4),
        "skew": round(float(s.skew()), 3) if n > 2 else None,
    })
    return out


def normality(x: pd.Series) -> dict:
    s = pd.to_numeric(x, errors="coerce").dropna()
    if sps is None or len(s) < 3:
        return {"test": "none", "p": None, "normal": None, "reason": "insufficient n or scipy missing"}
    if len(set(np.round(s.values, 10))) < 3:
        return {"test": "constant", "p": None, "normal": True, "reason": "constant column"}
    if len(s) <= 50:
        stat, p = sps.shapiro(s)
        name = "Shapiro-Wilk"
    else:
        stat, p = sps.normaltest(s)
        name = "D'Agostino K^2"
    return {"test": name, "stat": round(float(stat), 4), "p": round(float(p), 6),
            "normal": bool(p > 0.05), "reason": "p>0.05 treated as normal"}


def _cohen_d(a, b) -> float:
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return float("nan")
    va, vb = a.var(ddof=1), b.var(ddof=1)
    pooled = math.sqrt(((na - 1) * va + (nb - 1) * vb) / max(1, na + nb - 2))
    if pooled == 0:
        return float("nan")
    return float((a.mean() - b.mean()) / pooled)


def _eta_sq(groups) -> float:
    allv = np.concatenate([g.values for g in groups])
    grand = allv.mean()
    ss_between = sum(len(g) * (g.mean() - grand) ** 2 for g in groups)
    ss_total = ((allv - grand) ** 2).sum()
    return float(ss_between / ss_total) if ss_total else float("nan")


def compare_groups(df: pd.DataFrame, value_col: str, group_col: str) -> dict:
    """Pick a test from the design and pre-checks; return a full decision record."""
    sub = df[[value_col, group_col]].copy()
    sub[value_col] = pd.to_numeric(sub[value_col], errors="coerce")
    sub = sub.dropna()
    groups = [g[value_col] for _, g in sub.groupby(group_col)]
    labels = [str(k) for k, _ in sub.groupby(group_col)]
    res = {"value_col": value_col, "group_col": group_col, "groups": labels,
           "n_per_group": [int(len(g)) for g in groups]}
    if len(groups) < 2:
        res.update({"test": "none", "reason": "fewer than two groups"})
        return res

    norm = [normality(g) for g in groups]
    res["normality"] = norm
    all_normal = all(n.get("normal") for n in norm)
    if len(groups) == 2:
        if sps is not None and all_normal:
            lev_w, lev_p = sps.levene(*groups, center="median")
            equal_var = bool(lev_p > 0.05)
            stat, p = sps.ttest_ind(groups[0], groups[1], equal_var=equal_var)
            res.update({"test": "Welch t-test" if not equal_var else "Student t-test",
                        "levene_p": round(float(lev_p), 6), "stat": round(float(stat), 4),
                        "p": round(float(p), 6), "effect": "cohen_d",
                        "effect_value": round(_cohen_d(groups[0], groups[1]), 4)})
            res["ci"] = mean_diff_ci(groups[0], groups[1], equal_var)
        else:
            if sps is None:
                res.update({"test": "none", "reason": "scipy missing"})
                return res
            stat, p = sps.mannwhitneyu(groups[0], groups[1], alternative="two-sided")
            n1, n2 = len(groups[0]), len(groups[1])
            rb = 1 - (2 * float(stat)) / (n1 * n2) if n1 * n2 else float("nan")
            res.update({"test": "Mann-Whitney U", "stat": round(float(stat), 4),
                        "p": round(float(p), 6), "effect": "rank_biserial",
                        "effect_value": round(rb, 4),
                        "reason": "non-normal group(s)"})
            res["ci"] = median_diff_ci(groups[0], groups[1])
    else:
        if sps is not None and all_normal:
            stat, p = sps.f_oneway(*groups)
            res.update({"test": "one-way ANOVA", "stat": round(float(stat), 4),
                        "p": round(float(p), 6), "effect": "eta_squared",
                        "effect_value": round(_eta_sq(groups), 4)})
        elif sps is not None:
            stat, p = sps.kruskal(*groups)
            res.update({"test": "Kruskal-Wallis", "stat": round(float(stat), 4),
                        "p": round(float(p), 6), "effect": "epsilon_squared",
                        "effect_value": round(float(stat) / (len(sub) - 1), 4) if len(sub) > 1 else None,
                        "reason": "non-normal group(s)"})
        else:
            res.update({"test": "none", "reason": "scipy missing"})
            return res
        res["posthoc"] = posthoc(sub, value_col, group_col)
    res["interpretation"] = interpret(res)
    return res


def mean_diff_ci(a, b, equal_var=True, alpha=0.05):
    if sps is None or len(a) < 2 or len(b) < 2:
        return None
    diff = float(np.mean(a) - np.mean(b))
    if equal_var:
        na, nb = len(a), len(b)
        sp = math.sqrt(((na - 1) * a.var(ddof=1) + (nb - 1) * b.var(ddof=1)) / (na + nb - 2))
        se = sp * math.sqrt(1 / na + 1 / nb)
        dof = na + nb - 2
    else:
        va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
        se = math.sqrt(va + vb)
        dof = (va + vb) ** 2 / ((va ** 2) / (len(a) - 1) + (vb ** 2) / (len(b) - 1))
    if se == 0:
        return {"diff": round(diff, 4), "lo": round(diff, 4), "hi": round(diff, 4), "level": 0.95}
    t = sps.t.ppf(1 - alpha / 2, dof)
    return {"diff": round(diff, 4), "lo": round(diff - t * se, 4), "hi": round(diff + t * se, 4), "level": 0.95}


def median_diff_ci(a, b, n_boot=2000, alpha=0.05, seed=20261214):
    rng = np.random.default_rng(seed)
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        diffs[i] = np.median(rng.choice(a, len(a), replace=True)) - np.median(rng.choice(b, len(b), replace=True))
    lo, hi = np.percentile(diffs, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"diff": round(float(np.median(a) - np.median(b)), 4), "lo": round(float(lo), 4),
            "hi": round(float(hi), 4), "level": 0.95, "method": "bootstrap", "n_boot": n_boot}


def posthoc(sub: pd.DataFrame, value_col: str, group_col: str) -> list:
    if sps is None:
        return []
    labels = sorted(sub[group_col].astype(str).unique())
    out = []
    for i in range(len(labels)):
        for j in range(i + 1, len(labels)):
            a = pd.to_numeric(sub.loc[sub[group_col].astype(str) == labels[i], value_col], errors="coerce").dropna()
            b = pd.to_numeric(sub.loc[sub[group_col].astype(str) == labels[j], value_col], errors="coerce").dropna()
            if len(a) < 2 or len(b) < 2:
                continue
            stat, p = sps.mannwhitneyu(a, b, alternative="two-sided")
            out.append({"pair": [labels[i], labels[j]], "p_raw": round(float(p), 6),
                        "effect": round(1 - 2 * float(stat) / (len(a) * len(b)), 4)})
    if out:
        ps = np.array([o["p_raw"] for o in out])
        order = ps.argsort()
        m = len(ps)
        adj = np.empty(m)
        prev = 1.0
        for rank, idx in enumerate(order[::-1]):
            val = min(prev, ps[idx] * m / (m - rank))
            adj[idx] = val
            prev = val
        for o, q in zip(out, adj):
            o["p_bh"] = round(float(q), 6)
            o["significant_bh"] = bool(q < 0.05)
    return out


def interpret(res: dict) -> str:
    test = res.get("test", "")
    p = res.get("p")
    eff = res.get("effect_value")
    if p is None:
        return "未能完成检验（{}）。".format(res.get("reason", "数据不足"))
    sig = p < 0.05
    head = "{} 显示{}{}（p={:.4g}）".format(test,
        "组间差异" if len(res.get("groups") or []) > 2 else "两组差异",
         "具有统计学意义" if sig else "无统计学意义", p)
    if eff is not None and not (isinstance(eff, float) and math.isnan(eff)):
        size = abs(eff)
        label = "小" if size < 0.2 else ("中" if size < 0.5 else "大")
        head += "，效应量 {}={:.3f}（{}）".format(res.get("effect", "effect"), eff, label)
    ci = res.get("ci")
    if ci:
        head += "，均值差 95%CI [{}, {}]".format(ci["lo"], ci["hi"])
    head += "。统计显著不等同于实际意义，结论需结合样本量与测量误差判断。"
    return head


def numeric_columns(df: pd.DataFrame) -> list:
    cols = []
    key = (df.attrs or {}).get("key")
    for c in df.columns:
        if str(c).startswith("__") or c == key:
            continue
        s = pd.to_numeric(df[c], errors="coerce")
        if s.notna().mean() >= 0.8 and s.nunique(dropna=True) > 2:
            cols.append(c)
    return cols


def categorical_columns(df: pd.DataFrame, max_unique=12) -> list:
    cols = []
    for c in df.columns:
        if str(c).startswith("__"):
            continue
        s = pd.to_numeric(df[c], errors="coerce")
        # A numeric-looking column with only a few distinct levels is a grouping
        # factor (e.g. temperature 37.0/37.5), not a continuous measure.
        if s.notna().mean() >= 0.8 and s.nunique(dropna=True) > max_unique:
            continue
        if 2 <= df[c].nunique(dropna=True) <= max_unique:
            cols.append(c)
    return cols


def analyze(df: pd.DataFrame) -> dict:
    """Descriptive stats plus the first sensible group comparison."""
    out = {"descriptive": {}, "comparisons": [], "assumptions": {}}
    nums = numeric_columns(df)
    cats = categorical_columns(df)
    for c in nums:
        out["descriptive"][c] = describe(df[c])
        out["assumptions"][c] = normality(df[c])
    if nums and cats:
        for c in nums[:2]:
            out["comparisons"].append(compare_groups(df, c, cats[0]))
    return out

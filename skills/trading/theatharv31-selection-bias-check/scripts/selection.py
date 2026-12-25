#!/usr/bin/env python3
"""Multiple-testing corrections and selection-adjusted Sharpe ratios.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Sections (all optional, at least one required):

"pvalues": {"alpha": 0.05, "values": {"rule_a": 0.001, "rule_b": 0.02, ...}}
    Holm (1979) step-down, Benjamini-Hochberg (1995) step-up and Bonferroni.
    The family is exactly the supplied set. Include every tested variant,
    not only the ones that looked good.

"sharpe": {"returns": [...]}                      or
"sharpe": {"sr": 0.08, "n_obs": 500, "skew": -0.4, "kurtosis": 5.0}
    plus optional "sr_benchmark" (default 0) and, for the deflated ratio,
    "n_trials" (>= 2) and "sr_variance" (variance of the per-period Sharpe
    ratios across all trials). All Sharpe ratios are per period, NOT annualised,
    and must use the same sampling frequency as n_obs. Kurtosis is the
    non-excess fourth standardised moment (3.0 for a normal distribution).

    Probabilistic Sharpe Ratio (Bailey and Lopez de Prado, 2012):
        PSR(SR*) = Phi((SR - SR*) * sqrt(T - 1) / sqrt(1 - g3*SR + (g4 - 1)/4 * SR^2))
    Deflated Sharpe Ratio (Bailey and Lopez de Prado, 2014): PSR evaluated at
        SR0 = sqrt(V) * ((1 - gamma) * Phi^-1(1 - 1/N) + gamma * Phi^-1(1 - 1/(N e)))
    Minimum Track Record Length (Bailey and Lopez de Prado, 2012): the number of
    observations at which PSR(SR*) reaches the confidence level c,
        MinTRL = 1 + (1 - g3*SR + (g4 - 1)/4 * SR^2) * (Phi^-1(c) / (SR - SR*))^2
    Undefined (null) when SR <= SR*. Optional "min_trl_confidence" (default 0.95).

"pbo": {"returns": {"cfg_a": [...], "cfg_b": [...], ...}, "n_blocks": 16}
    Probability of Backtest Overfitting by combinatorially symmetric cross-
    validation (Bailey, Borwein, Lopez de Prado and Zhu, 2017). Every
    configuration that was tried, each with the same T per-period returns in
    time order. Rows are cut into n_blocks contiguous blocks of equal size
    (T must be divisible by n_blocks). For each of the C(S, S/2) ways to pick
    half the blocks as in-sample, the configuration with the best in-sample
    Sharpe ratio is ranked by out-of-sample Sharpe among all N (average rank
    for ties, 1 = worst): w = rank / (N + 1), lambda = ln(w / (1 - w)).
    PBO = share of splits with lambda <= 0, i.e. the in-sample winner is at or
    below the out-of-sample median. In-sample ties go to the first name in
    sorted order. No randomness is involved.

"reality_check": {"strategies": {"s1": [...], ...}, "benchmark": [...],
                  "n_boot": 2000, "mean_block": 10, "seed": 1, "alpha": 0.05}
    White's (2000) Reality Check and the Romano-Wolf (2005) step-down, both on
    the excess returns f_k,t = r_k,t - b_t (benchmark defaults to 0) and the
    statistics T_k = sqrt(T) * mean(f_k). Resampling is the stationary bootstrap
    of Politis and Romano (1994): blocks start at a uniform random index, have
    geometric length with mean "mean_block", and wrap around. Every strategy is
    resampled with the same indices, which keeps their correlation.
        Reality Check p = share of resamples with max_k sqrt(T)(mean*(f_k) - mean(f_k)) >= max_k T_k
    Romano-Wolf adjusted p-values (Romano and Wolf, 2016): order strategies by
    T_k descending; p_j = share of resamples whose maximum centred statistic
    over strategies j..K is >= T_(j); p_adj_j = max(p_adj_(j-1), p_j). A
    strategy beats the benchmark at level alpha if p_adj <= alpha, controlling
    the family-wise error rate. Statistics are not studentized. Results depend on
    the seed through Monte Carlo error, which is reported.
"""

from __future__ import annotations

import json
import math
import random
import sys
from itertools import combinations
from statistics import NormalDist

EULER_GAMMA = 0.5772156649015329
_N = NormalDist()


def _finite(x, field: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def adjust_pvalues(section: dict) -> dict:
    alpha = _finite(section.get("alpha", 0.05), "pvalues.alpha")
    if not 0 < alpha < 1:
        raise ValueError("pvalues.alpha must be in (0, 1)")
    values = section.get("values")
    if not isinstance(values, dict) or not values:
        raise ValueError("pvalues.values must be a non-empty object of name -> p")
    items = []
    for name, p in values.items():
        p = _finite(p, f"pvalues.values[{name!r}]")
        if not 0 <= p <= 1:
            raise ValueError(f"pvalues.values[{name!r}] must be in [0, 1]")
        items.append((p, name))
    items.sort()
    m = len(items)

    # Holm: adjusted p_(i) = max_{j<=i} min(1, (m - j + 1) p_(j)), 1-based ranks
    holm, running = {}, 0.0
    for rank, (p, name) in enumerate(items, start=1):
        running = max(running, min(1.0, (m - rank + 1) * p))
        holm[name] = running

    # Benjamini-Hochberg: adjusted p_(i) = min_{j>=i} min(1, m p_(j) / j)
    bh, running = {}, 1.0
    for rank in range(m, 0, -1):
        p, name = items[rank - 1]
        running = min(running, min(1.0, m * p / rank))
        bh[name] = running

    bonf = {name: min(1.0, m * p) for p, name in items}

    def rejected(adj):
        return sorted((n for n, q in adj.items() if q <= alpha), key=lambda n: adj[n])

    return {
        "family_size": m,
        "alpha": alpha,
        "adjusted": {"holm": holm, "bh": bh, "bonferroni": bonf},
        "rejected": {"holm": rejected(holm), "bh": rejected(bh), "bonferroni": rejected(bonf)},
        "note": "Holm and Bonferroni control the family-wise error rate; BH controls the false "
                "discovery rate under independence or positive dependence. The family is only "
                "the supplied set.",
    }


def moments(returns) -> dict:
    if not isinstance(returns, list) or len(returns) < 3:
        raise ValueError("sharpe.returns needs at least 3 values")
    xs = [_finite(r, "sharpe.returns[]") for r in returns]
    n = len(xs)
    mean = sum(xs) / n
    dev = [x - mean for x in xs]
    m2 = sum(d * d for d in dev) / n
    if m2 == 0:
        raise ValueError("sharpe.returns has zero variance")
    m3 = sum(d ** 3 for d in dev) / n
    m4 = sum(d ** 4 for d in dev) / n
    sd = math.sqrt(sum(d * d for d in dev) / (n - 1))
    return {"sr": mean / sd, "n_obs": n, "skew": m3 / m2 ** 1.5, "kurtosis": m4 / m2 ** 2}


def psr(sr: float, sr_star: float, n_obs: int, skew: float, kurt: float) -> float:
    denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
    if denom <= 0:
        raise ValueError("PSR denominator is not positive; check skew, kurtosis and SR units")
    return _N.cdf((sr - sr_star) * math.sqrt(n_obs - 1) / math.sqrt(denom))


def expected_max_sr(n_trials: int, sr_variance: float) -> float:
    """Expected maximum of n_trials Sharpe estimates under a zero true Sharpe ratio."""
    return math.sqrt(sr_variance) * (
        (1 - EULER_GAMMA) * _N.inv_cdf(1 - 1 / n_trials)
        + EULER_GAMMA * _N.inv_cdf(1 - 1 / (n_trials * math.e))
    )


def sharpe_section(section: dict) -> dict:
    if "returns" in section:
        stats = moments(section["returns"])
        source = "returns"
    else:
        stats = {
            "sr": _finite(section.get("sr"), "sharpe.sr"),
            "n_obs": section.get("n_obs"),
            "skew": _finite(section.get("skew"), "sharpe.skew"),
            "kurtosis": _finite(section.get("kurtosis"), "sharpe.kurtosis"),
        }
        source = "summary"
    n_obs = stats["n_obs"]
    if isinstance(n_obs, bool) or not isinstance(n_obs, int) or n_obs < 2:
        raise ValueError("sharpe.n_obs must be an integer >= 2")
    if stats["kurtosis"] < 1:
        raise ValueError("sharpe.kurtosis must be >= 1 (non-excess; normal = 3)")

    sr_star = _finite(section.get("sr_benchmark", 0.0), "sharpe.sr_benchmark")
    conf = _finite(section.get("min_trl_confidence", 0.95), "sharpe.min_trl_confidence")
    if not 0.5 < conf < 1:
        raise ValueError("sharpe.min_trl_confidence must be in (0.5, 1)")
    out = {"source": source, **stats, "sr_benchmark": sr_star,
           "psr": psr(stats["sr"], sr_star, n_obs, stats["skew"], stats["kurtosis"]),
           "min_trl_confidence": conf,
           "min_trl": min_trl(stats["sr"], sr_star, stats["skew"], stats["kurtosis"], conf)}

    if "n_trials" in section or "sr_variance" in section:
        n_trials = section.get("n_trials")
        if isinstance(n_trials, bool) or not isinstance(n_trials, int) or n_trials < 2:
            raise ValueError("sharpe.n_trials must be an integer >= 2")
        var = _finite(section.get("sr_variance"), "sharpe.sr_variance")
        if var < 0:
            raise ValueError("sharpe.sr_variance must be >= 0")
        sr0 = expected_max_sr(n_trials, var)
        out.update({
            "n_trials": n_trials,
            "sr_variance": var,
            "sr0_expected_max": sr0,
            "dsr": psr(stats["sr"], sr0, n_obs, stats["skew"], stats["kurtosis"]),
            "min_trl_vs_sr0": min_trl(stats["sr"], sr0, stats["skew"], stats["kurtosis"], conf),
        })
    for key in ("min_trl", "min_trl_vs_sr0"):
        if out.get(key) is not None:
            out[key] = {"n_obs_required": out[key], "n_obs_available": n_obs,
                        "sufficient": n_obs >= out[key]}
    return out


def min_trl(sr: float, sr_star: float, skew: float, kurt: float, conf: float):
    if sr <= sr_star:
        return None
    denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
    if denom <= 0:
        raise ValueError("MinTRL variance term is not positive; check skew, kurtosis and SR units")
    return 1.0 + denom * (_N.inv_cdf(conf) / (sr - sr_star)) ** 2


def pbo_section(section: dict) -> dict:
    raw = section.get("returns")
    if not isinstance(raw, dict) or len(raw) < 2:
        raise ValueError("pbo.returns must be an object with at least 2 configurations")
    names = sorted(raw)
    series = []
    for name in names:
        xs = raw[name]
        if not isinstance(xs, list):
            raise ValueError(f"pbo.returns[{name!r}] must be a list")
        series.append([_finite(x, f"pbo.returns[{name!r}][]") for x in xs])
    t_len = len(series[0])
    if any(len(s) != t_len for s in series):
        raise ValueError("pbo.returns: every configuration needs the same number of returns")
    s_blocks = section.get("n_blocks", 16)
    if isinstance(s_blocks, bool) or not isinstance(s_blocks, int) or s_blocks < 2 \
            or s_blocks % 2 or s_blocks > 16:
        raise ValueError("pbo.n_blocks must be an even integer from 2 to 16")
    if t_len % s_blocks:
        raise ValueError(f"pbo: {t_len} returns are not divisible into {s_blocks} equal blocks; "
                         "trim the oldest rows and say so")
    size = t_len // s_blocks
    if size < 2:
        raise ValueError("pbo: each block needs at least 2 returns")
    n_cfg = len(names)

    # Per configuration and block: (sum, sum of squares). Sharpe from pooled sums.
    blocks = [[(sum(s[b * size:(b + 1) * size]), sum(x * x for x in s[b * size:(b + 1) * size]))
               for b in range(s_blocks)] for s in series]
    totals = [(sum(b[0] for b in cfg), sum(b[1] for b in cfg)) for cfg in blocks]
    half = t_len // 2

    def sharpe(s1, s2, name):
        mean = s1 / half
        var = (s2 - half * mean * mean) / (half - 1)
        if var <= 0:
            raise ValueError(f"pbo: configuration {name!r} has zero variance on a split")
        return mean / math.sqrt(var)

    lambdas, is_sel, oos_sel, chosen = [], [], [], {}
    for combo in combinations(range(s_blocks), s_blocks // 2):
        is_sr, oos_sr = [], []
        for k, cfg in enumerate(blocks):
            a = sum(cfg[b][0] for b in combo)
            q = sum(cfg[b][1] for b in combo)
            is_sr.append(sharpe(a, q, names[k]))
            oos_sr.append(sharpe(totals[k][0] - a, totals[k][1] - q, names[k]))
        best = 0
        for k in range(1, n_cfg):
            if is_sr[k] > is_sr[best]:
                best = k
        target = oos_sr[best]
        below = sum(1 for v in oos_sr if v < target)
        ties = sum(1 for v in oos_sr if v == target) - 1
        rank = 1 + below + ties / 2
        w = rank / (n_cfg + 1)
        lambdas.append(math.log(w / (1 - w)))
        is_sel.append(is_sr[best])
        oos_sel.append(target)
        chosen[names[best]] = chosen.get(names[best], 0) + 1

    n_splits = len(lambdas)
    mx, my = sum(is_sel) / n_splits, sum(oos_sel) / n_splits
    sxx = sum((x - mx) ** 2 for x in is_sel)
    slope = sum((x - mx) * (y - my) for x, y in zip(is_sel, oos_sel)) / sxx if sxx > 0 else None
    ordered = sorted(lambdas)
    mid = n_splits // 2
    median = ordered[mid] if n_splits % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    top = sorted(chosen.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    out = {
        "n_configs": n_cfg, "n_obs": t_len, "n_blocks": s_blocks, "n_splits": n_splits,
        "pbo": sum(1 for v in lambdas if v <= 0) / n_splits,
        "lambda_median": median,
        "prob_oos_loss": sum(1 for v in oos_sel if v < 0) / n_splits,
        "selected_is_sharpe_mean": mx,
        "selected_oos_sharpe_mean": my,
        "degradation_slope": slope,
        "most_selected": [{"config": k, "splits": v} for k, v in top],
    }
    if n_cfg < 10:
        out["warning"] = "fewer than 10 configurations: PBO is coarse and unstable"
    return out


def _int_in(section, key, default, lo, hi, field):
    v = section.get(key, default)
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ValueError(f"{field} must be an integer from {lo} to {hi}")
    return v


def stationary_blocks(rng, t_len: int, mean_block: int):
    """(start, length) blocks of a stationary bootstrap sample of length t_len."""
    p = 1.0 / mean_block
    blocks, filled = [], 0
    while filled < t_len:
        start = rng.randrange(t_len)
        if p >= 1.0:
            length = 1
        else:
            u = 1.0 - rng.random()                       # (0, 1]
            length = 1 + int(math.log(u) / math.log(1.0 - p))
        length = min(length, t_len - filled)
        blocks.append((start, length))
        filled += length
    return blocks


def reality_check_section(section: dict) -> dict:
    raw = section.get("strategies")
    if not isinstance(raw, dict) or not raw:
        raise ValueError("reality_check.strategies must be a non-empty object of name -> returns")
    names = sorted(raw)
    series = []
    for name in names:
        xs = raw[name]
        if not isinstance(xs, list):
            raise ValueError(f"reality_check.strategies[{name!r}] must be a list")
        series.append([_finite(x, f"reality_check.strategies[{name!r}][]") for x in xs])
    t_len = len(series[0])
    if t_len < 20 or any(len(s) != t_len for s in series):
        raise ValueError("reality_check: every strategy needs the same number of returns (>= 20)")
    bench = section.get("benchmark")
    if bench is None:
        bench = [0.0] * t_len
    else:
        if not isinstance(bench, list) or len(bench) != t_len:
            raise ValueError("reality_check.benchmark must have the same length as the strategies")
        bench = [_finite(x, "reality_check.benchmark[]") for x in bench]
    n_boot = _int_in(section, "n_boot", 2000, 100, 100_000, "reality_check.n_boot")
    mean_block = _int_in(section, "mean_block", 10, 1, t_len - 1, "reality_check.mean_block")
    seed = _int_in(section, "seed", 1, 0, 2 ** 63 - 1, "reality_check.seed")
    alpha = _finite(section.get("alpha", 0.05), "reality_check.alpha")
    if not 0 < alpha < 1:
        raise ValueError("reality_check.alpha must be in (0, 1)")

    root_t = math.sqrt(t_len)
    excess = [[x - b for x, b in zip(s, bench)] for s in series]
    means = [sum(f) / t_len for f in excess]
    stats = [root_t * m for m in means]
    prefix = []
    for f in excess:
        acc, p = 0.0, [0.0]
        for x in f:
            acc += x
            p.append(acc)
        prefix.append(p)
    order = sorted(range(len(names)), key=lambda k: (-stats[k], names[k]))
    k_n = len(order)

    rng = random.Random(seed)
    v_obs = stats[order[0]]
    exceed_rc = 0
    exceed_rw = [0] * k_n
    for _ in range(n_boot):
        blocks = stationary_blocks(rng, t_len, mean_block)
        centred = []
        for k in range(k_n):
            p = prefix[k]
            total = 0.0
            for start, length in blocks:
                end = start + length
                total += (p[end] - p[start]) if end <= t_len else (p[t_len] - p[start]) + p[end - t_len]
            centred.append(root_t * (total / t_len - means[k]))
        # suffix maxima over the ordered strategies j..K
        running = -math.inf
        suffix = [0.0] * k_n
        for j in range(k_n - 1, -1, -1):
            running = max(running, centred[order[j]])
            suffix[j] = running
        if suffix[0] >= v_obs:
            exceed_rc += 1
        for j in range(k_n):
            if suffix[j] >= stats[order[j]]:
                exceed_rw[j] += 1

    p_rc = exceed_rc / n_boot
    rows, p_adj = [], 0.0
    for j, k in enumerate(order):
        p_adj = max(p_adj, exceed_rw[j] / n_boot)
        rows.append({"strategy": names[k], "mean_excess_per_period": means[k],
                     "statistic": stats[k], "p_adjusted": p_adj, "rejected": p_adj <= alpha})
    return {
        "n_strategies": k_n, "n_obs": t_len,
        "settings": {"n_boot": n_boot, "mean_block": mean_block, "seed": seed, "alpha": alpha,
                     "benchmark": "given" if section.get("benchmark") is not None else "zero"},
        "best": names[order[0]],
        "reality_check_p": p_rc,
        "reality_check_mc_se": math.sqrt(p_rc * (1 - p_rc) / n_boot),
        "romano_wolf": rows,
        "note": "One-sided: H0 says no strategy beats the benchmark. The Reality Check is "
                "conservative when many clearly bad strategies are included (Hansen, 2005). "
                "Rerun with another seed to see the Monte Carlo variation.",
    }


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = {}
        if "pvalues" in payload:
            out["pvalues"] = adjust_pvalues(payload["pvalues"])
        if "sharpe" in payload:
            out["sharpe"] = sharpe_section(payload["sharpe"])
        if "pbo" in payload:
            out["pbo"] = pbo_section(payload["pbo"])
        if "reality_check" in payload:
            out["reality_check"] = reality_check_section(payload["reality_check"])
        if not out:
            raise ValueError("provide at least one of 'pvalues', 'sharpe', 'pbo' or 'reality_check'")
    except (ValueError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

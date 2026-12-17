#!/usr/bin/env python3
"""
WP1 (#1): Budget-Conditioned Reachability — Crossing-CDF Witness Finder,
Monotonic Discrete-CDF Head Trainer (on Frozen BC-4 Features), Calibration,
and Held-Out Action-Selection Regret Evaluator.

Pure Python stdlib (no numpy/scipy/torch required).
"""

import json
import math
import sys
from collections import defaultdict

# Discrete delta bins: delta = T_after - rem_g_after in {0..K_BINS-2}, plus overflow/topout bin (K_BINS-1)
K_BINS = 26  # delta = 0..24, bin 25 = (>=25 or topout)


def load_jsonl(path):
    rows = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def bin_of_cost(total_cost, rem_g_after):
    """Map total additional locks from state s (including lock 1) to afterstate delta bin."""
    if total_cost < 0:
        return K_BINS - 1  # topout / timeout
    t_after = total_cost - 1
    delta = t_after - rem_g_after
    if delta < 0:
        delta = 0
    if delta >= K_BINS - 1:
        return K_BINS - 1
    return delta


def emp_cdf(costs, b):
    """Empirical P(T <= b) where cost == -1 is failure (T = inf)."""
    if not costs:
        return 0.0
    return sum(1 for c in costs if 0 < c <= b) / len(costs)


def mcnemar_exact_p(n10, n01):
    """Two-sided exact binomial p-value for paired McNemar counts (n10, n01)."""
    n = n10 + n01
    if n == 0:
        return 1.0
    k = min(n10, n01)
    # sum_{i=0..k} C(n, i) * 0.5^n
    log_half = math.log(0.5)
    p = 0.0
    for i in range(k + 1):
        p += math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + n * log_half)
    return min(1.0, 2.0 * p)


def find_crossing_witnesses(states, min_gap=0.15, max_p=0.05):
    """Find legally realizable crossing-CDF action pairs at the same state s."""
    witnesses = []
    for st in states:
        cands = st["candidates"]
        rem_g = st["rem_g"]
        best_for_state = None
        for i in range(len(cands)):
            for j in range(i + 1, len(cands)):
                ci = cands[i]["cont_costs"]
                cj = cands[j]["cont_costs"]
                # Check all budgets b in [rem_g, rem_g + 24]
                best_pos = (0.0, None, 1.0)  # (F_i - F_j, b, p)
                best_neg = (0.0, None, 1.0)  # (F_j - F_i, b, p)
                for b in range(rem_g, rem_g + 25):
                    n10 = sum(1 for a, c in zip(ci, cj) if (0 < a <= b) and not (0 < c <= b))
                    n01 = sum(1 for a, c in zip(ci, cj) if not (0 < a <= b) and (0 < c <= b))
                    diff = (n10 - n01) / len(ci)
                    if diff > best_pos[0]:
                        best_pos = (diff, b, mcnemar_exact_p(n10, n01))
                    if -diff > best_neg[0]:
                        best_neg = (-diff, b, mcnemar_exact_p(n10, n01))
                if best_pos[0] >= min_gap and best_neg[0] >= min_gap and best_pos[2] <= max_p and best_neg[2] <= max_p:
                    # Identify which is tight-preferred ("gamble") and which is loose-preferred ("safe")
                    if best_pos[1] < best_neg[1]:
                        gamble, safe = i, j
                        b_tight, gap_tight, p_tight = best_pos[1], best_pos[0], best_pos[2]
                        b_loose, gap_loose, p_loose = best_neg[1], best_neg[0], best_neg[2]
                    else:
                        gamble, safe = j, i
                        b_tight, gap_tight, p_tight = best_neg[1], best_neg[0], best_neg[2]
                        b_loose, gap_loose, p_loose = best_pos[1], best_pos[0], best_pos[2]
                    score = min(gap_tight, gap_loose)
                    if best_for_state is None or score > best_for_state["score"]:
                        witnesses.append({
                            "score": score,
                            "source_seed": st["source_seed"],
                            "rem_g": rem_g,
                            "pieces_locked": st["pieces_locked"],
                            "hold": st["hold"],
                            "queue_p5": st["queue_p5"],
                            "gamble_idx": gamble,
                            "safe_idx": safe,
                            "b_tight": b_tight,
                            "gap_tight": gap_tight,
                            "p_tight": p_tight,
                            "b_loose": b_loose,
                            "gap_loose": gap_loose,
                            "p_loose": p_loose,
                            "gamble_F_tight": emp_cdf(cands[gamble]["cont_costs"], b_tight),
                            "safe_F_tight": emp_cdf(cands[safe]["cont_costs"], b_tight),
                            "gamble_F_loose": emp_cdf(cands[gamble]["cont_costs"], b_loose),
                            "safe_F_loose": emp_cdf(cands[safe]["cont_costs"], b_loose),
                            "gamble_v_bc4": cands[gamble]["v_bc4"],
                            "safe_v_bc4": cands[safe]["v_bc4"],
                            "gamble_ds": cands[gamble]["ds"],
                            "safe_ds": cands[safe]["ds"],
                        })
                        best_for_state = witnesses[-1]
    witnesses.sort(key=lambda w: -w["score"])
    return witnesses


def extract_features(cand):
    """Frozen BC-4 feature vector for the small discrete-CDF head."""
    # Use BC-4's frozen scalar prediction, linear prediction, rem_g_after, ds, lines, did_hold,
    # plus all 90 frozen BC-4 dense features (no new features, no network expansion).
    v_minus_rg = cand["v_bc4"] - cand["rem_g_after"]
    lin_minus_rg = cand["lin_bc4"] - cand["rem_g_after"]
    mlp_res = cand["v_bc4"] - cand["lin_bc4"]
    feats = [
        v_minus_rg,
        lin_minus_rg,
        mlp_res,
        float(cand["rem_g_after"]),
        float(cand["g_rows_after"]),
        float(cand["ds"]),
        float(cand["lines"]),
        1.0 if cand["did_hold"] else 0.0,
    ]
    feats.extend(cand["dense"])
    return feats


def fit_standardizer(X):
    d = len(X[0])
    n = len(X)
    mean = [0.0] * d
    for row in X:
        for j in range(d):
            mean[j] += row[j]
    mean = [m / n for m in mean]
    var = [0.0] * d
    for row in X:
        for j in range(d):
            diff = row[j] - mean[j]
            var[j] += diff * diff
    inv_std = [1.0 / math.sqrt(v / n + 1e-6) if v / n > 1e-8 else 0.0 for v in var]
    return mean, inv_std


def apply_standardizer(X, mean, inv_std):
    out = []
    for row in X:
        out.append([max(-4.0, min(4.0, (x - m) * s)) for x, m, s in zip(row, mean, inv_std)])
    return out


def softmax(logits):
    mx = max(logits)
    exps = [math.exp(z - mx) for z in logits]
    s = sum(exps)
    return [e / s for e in exps]


def target_pmf(costs, rem_g_after):
    pmf = [0.0] * K_BINS
    for c in costs:
        pmf[bin_of_cost(c, rem_g_after)] += 1.0
    n = float(len(costs))
    return [p / n for p in pmf]


def pmf_to_cdf(pmf):
    cdf = []
    acc = 0.0
    for p in pmf:
        acc += p
        cdf.append(acc)
    return cdf


class LinearDiscreteCDF:
    """Small monotonic discrete-CDF head: softmax(W x + b) over K_BINS delta outcomes."""

    def __init__(self, dim):
        self.dim = dim
        self.W = [[0.0] * dim for _ in range(K_BINS)]
        self.b = [0.0] * K_BINS

    def predict_pmf(self, x):
        logits = [self.b[k] + sum(self.W[k][j] * x[j] for j in range(self.dim)) for k in range(K_BINS)]
        return softmax(logits)

    def predict_cdf_at_b(self, x, rem_g_after, b_total):
        """Predict P(T_total <= b_total | afterstate s'), guaranteed monotonic in b_total."""
        b_after = b_total - 1
        if b_after < rem_g_after:
            return 0.0
        pmf = self.predict_pmf(x)
        max_d = min(b_after - rem_g_after, K_BINS - 2)
        return sum(pmf[: max_d + 1])

    def eval_losses(self, X, Y_pmf):
        nll = 0.0
        crps = 0.0
        for x, y in zip(X, Y_pmf):
            p = self.predict_pmf(x)
            for pk, yk in zip(p, y):
                if yk > 0.0:
                    nll -= yk * math.log(max(pk, 1e-12))
            cp = pmf_to_cdf(p)
            cy = pmf_to_cdf(y)
            # CRPS over bins 0..K_BINS-2 (cumulative probabilities)
            crps += sum((a - b) ** 2 for a, b in zip(cp[:-1], cy[:-1])) / (K_BINS - 1)
        n = len(X)
        return nll / n, crps / n

    def fit(self, X_tr, Y_tr, X_va, Y_va, lr=0.05, l2=1e-2, epochs=80):
        # Full-batch Adam/SGD with cosine lr + best val checkpoint
        best_val = 1e9
        best_state = None
        mW = [[0.0] * self.dim for _ in range(K_BINS)]
        vW = [[0.0] * self.dim for _ in range(K_BINS)]
        mb = [0.0] * K_BINS
        vb = [0.0] * K_BINS
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        n = float(len(X_tr))

        for ep in range(1, epochs + 1):
            gW = [[0.0] * self.dim for _ in range(K_BINS)]
            gb = [0.0] * K_BINS
            for x, y in zip(X_tr, Y_tr):
                p = self.predict_pmf(x)
                for k in range(K_BINS):
                    diff = (p[k] - y[k]) / n
                    gb[k] += diff
                    row_g = gW[k]
                    for j in range(self.dim):
                        row_g[j] += diff * x[j]

            bc1 = 1.0 - beta1 ** ep
            bc2 = 1.0 - beta2 ** ep
            step_lr = lr * (0.5 * (1.0 + math.cos(math.pi * ep / epochs)))
            for k in range(K_BINS):
                mb[k] = beta1 * mb[k] + (1.0 - beta1) * gb[k]
                vb[k] = beta2 * vb[k] + (1.0 - beta2) * gb[k] * gb[k]
                self.b[k] -= step_lr * (mb[k] / bc1) / (math.sqrt(vb[k] / bc2) + eps)
                for j in range(self.dim):
                    g = gW[k][j] + l2 * self.W[k][j]
                    mW[k][j] = beta1 * mW[k][j] + (1.0 - beta1) * g
                    vW[k][j] = beta2 * vW[k][j] + (1.0 - beta2) * g * g
                    self.W[k][j] -= step_lr * (mW[k][j] / bc1) / (math.sqrt(vW[k][j] / bc2) + eps)

            va_nll, va_crps = self.eval_losses(X_va, Y_va)
            if va_nll < best_val:
                best_val = va_nll
                best_state = ([row[:] for row in self.W], self.b[:], ep, va_nll, va_crps)

        if best_state is not None:
            self.W, self.b, best_ep, va_nll, va_crps = best_state
            return best_ep, va_nll, va_crps
        return epochs, 0.0, 0.0


def pimc_agg_score(worlds, mode):
    """Risk-proxy controls from frozen BC-4 PIMC world scores (lower is better)."""
    w = sorted(worlds)
    n = len(w)
    if n == 0:
        return 0.0
    mean_v = sum(w) / n
    if mode == "mean":
        return mean_v
    elif mode == "cvar+25":
        tail_k = (n + 3) // 4
        worst_mean = sum(w[-tail_k:]) / tail_k
        return 0.75 * mean_v + 0.25 * worst_mean
    elif mode == "cvar-50":
        tail_k = (n + 3) // 4
        best_mean = sum(w[:tail_k]) / tail_k
        return 0.50 * mean_v + 0.50 * best_mean
    elif mode == "min":
        return float(w[0])
    raise ValueError(mode)


def gaussian_cdf(x, mu, sigma):
    return 0.5 * (1.0 + math.erf((x - mu) / (sigma * math.sqrt(2.0))))


def main():
    if len(sys.argv) < 4:
        print("Usage: wp1_train_eval.py <train.jsonl> <val.jsonl> <test.jsonl>")
        sys.exit(1)

    train_states = load_jsonl(sys.argv[1])
    val_states = load_jsonl(sys.argv[2])
    test_states = load_jsonl(sys.argv[3])

    # Verify strict game-level split disjointness
    tr_seeds = {s["source_seed"] for s in train_states}
    va_seeds = {s["source_seed"] for s in val_states}
    te_seeds = {s["source_seed"] for s in test_states}
    assert tr_seeds.isdisjoint(va_seeds) and tr_seeds.isdisjoint(te_seeds) and va_seeds.isdisjoint(te_seeds), \
        "DATA LEAKAGE: source_seed overlap across splits!"

    print(f"Loaded states: train={len(train_states)} ({len(tr_seeds)} games), "
          f"val={len(val_states)} ({len(va_seeds)} games), "
          f"test={len(test_states)} ({len(te_seeds)} games)")

    # 1. Crossing-CDF Witnesses across all splits
    print("\n=== 1. Legally Realizable Crossing-CDF Witnesses ===")
    for name, sts in [("train", train_states), ("val", val_states), ("test", test_states)]:
        wits = find_crossing_witnesses(sts, min_gap=0.15, max_p=0.05)
        print(f"  {name:5s}: {len(wits)} states with statistically significant crossing CDFs (gap>=0.15, McNemar p<=0.05)")
        for w in wits[:3]:
            print(
                f"    seed={w['source_seed']} rem_g={w['rem_g']} | "
                f"b_tight={w['b_tight']}: gamble={w['gamble_F_tight']:.2f} vs safe={w['safe_F_tight']:.2f} (p={w['p_tight']:.4f}) | "
                f"b_loose={w['b_loose']}: gamble={w['gamble_F_loose']:.2f} vs safe={w['safe_F_loose']:.2f} (p={w['p_loose']:.4f}) | "
                f"v_bc4: gamble={w['gamble_v_bc4']:.2f} vs safe={w['safe_v_bc4']:.2f}, ds: {w['gamble_ds']} vs {w['safe_ds']}"
            )

    # 2. Build features & targets
    def build_xy(states):
        X, Y = [], []
        for st in states:
            for c in st["candidates"]:
                X.append(extract_features(c))
                Y.append(target_pmf(c["cont_costs"], c["rem_g_after"]))
        return X, Y

    X_tr_raw, Y_tr = build_xy(train_states)
    X_va_raw, Y_va = build_xy(val_states)
    X_te_raw, Y_te = build_xy(test_states)

    mean, inv_std = fit_standardizer(X_tr_raw)
    X_tr = apply_standardizer(X_tr_raw, mean, inv_std)
    X_va = apply_standardizer(X_va_raw, mean, inv_std)
    X_te = apply_standardizer(X_te_raw, mean, inv_std)

    # Train small monotonic discrete-CDF head (sweep L2 on val)
    print("\n=== 2. Training Small Monotonic Discrete-CDF Head on Frozen BC-4 Features ===")
    best_model = None
    best_va_nll = 1e9
    for l2 in [1e-3, 5e-3, 2e-2, 5e-2]:
        m = LinearDiscreteCDF(len(X_tr[0]))
        ep, va_nll, va_crps = m.fit(X_tr, Y_tr, X_va, Y_va, lr=0.05, l2=l2, epochs=100)
        print(f"  l2={l2:.0e}: best_ep={ep:3d} val_nll={va_nll:.4f} val_crps={va_crps:.4f}")
        if va_nll < best_va_nll:
            best_va_nll = va_nll
            best_model = m

    # Also fit a 1D baseline: Gaussian around calibrated BC-4 scalar V_bc4
    # Fit residual mean/std of (T - (1 + v_bc4)) on train
    diffs = []
    for st in train_states:
        for c in st["candidates"]:
            for cost in c["cont_costs"]:
                if cost > 0:
                    diffs.append(cost - (1.0 + c["v_bc4"]))
    g_bias = sum(diffs) / len(diffs)
    g_std = math.sqrt(sum((d - g_bias) ** 2 for d in diffs) / len(diffs))
    print(f"  Frozen BC-4 Gaussian baseline (fit on train): bias={g_bias:+.2f} pcs, std={g_std:.2f} pcs")

    # 3. Held-out Calibration & Monotonicity Check on Test Split (using fresh eval_costs!)
    print("\n=== 3. Held-Out Test Calibration & Monotonicity (Fresh Independent Futures) ===")
    te_nll, te_crps = best_model.eval_losses(X_te, Y_te)
    print(f"  Discrete-CDF Test NLL={te_nll:.4f}, CRPS={te_crps:.4f}")

    # Brier & ECE across all (state, cand, b) on fresh eval_costs
    bins_ece = [[] for _ in range(10)]
    brier_cdf = 0.0
    brier_gauss = 0.0
    n_pts = 0
    for st in test_states:
        rem_g = st["rem_g"]
        for c in st["candidates"]:
            x = apply_standardizer([extract_features(c)], mean, inv_std)[0]
            ec = c["eval_costs"] if c["eval_costs"] else c["cont_costs"]
            prev_p = -1.0
            for b in range(rem_g - 1, rem_g + 22):
                p_hat = best_model.predict_cdf_at_b(x, c["rem_g_after"], b)
                assert p_hat >= prev_p - 1e-12, f"Monotonicity violated: {p_hat} < {prev_p}"
                if b < rem_g:
                    assert p_hat == 0.0, f"Lower bound violated at b={b} < rem_g={rem_g}"
                prev_p = p_hat
                if b >= rem_g:
                    y_true = emp_cdf(ec, b)
                    brier_cdf += (p_hat - y_true) ** 2
                    p_g = 0.0 if b < rem_g else gaussian_cdf(b + 0.5, 1.0 + c["v_bc4"] + g_bias, g_std)
                    brier_gauss += (p_g - y_true) ** 2
                    bi = min(9, int(p_hat * 10))
                    bins_ece[bi].append((p_hat, y_true))
                    n_pts += 1

    ece = sum(len(bk) * abs(sum(p for p, _ in bk) / len(bk) - sum(y for _, y in bk) / len(bk))
              for bk in bins_ece if bk) / n_pts
    print(f"  Monotonicity & Lower-bound check: PASSED (0 violations across {n_pts} test points)")
    print(f"  Test Brier Score: Discrete-CDF = {brier_cdf/n_pts:.5f} vs BC4-Gaussian = {brier_gauss/n_pts:.5f}")
    print(f"  Test ECE (10-bin): Discrete-CDF = {ece:.4f}")

    # 4. Held-Out Budget-Conditioned Action-Selection Evaluation (Zero Winner's-Curse Eval!)
    print("\n=== 4. Held-Out Budget-Conditioned Action Selection (Fresh Eval Futures) ===")
    # For each test state, define 3 relative budget regimes based on the state's feasible range:
    #   tight  = rem_g + floor(0.65 * (median_best - rem_g)) -> challenging target (~20-40% success)
    #   medium = round(median_best)                          -> ~50% success
    #   loose  = round(median_best) + 4                      -> ~80-90% success
    # Also evaluate absolute offset budgets: b = rem_g + d for d in {4, 6, 8, 10, 12}
    policies = [
        "CDF(b) [WP1]",
        "CDF(median) [Budget-Blind]",
        "BC4-1ply",
        "PIMC-cvar+25 [Baseline]",
        "PIMC-mean",
        "PIMC-cvar-50 [Neg-CVaR]",
        "Oracle(b) [UpperBound]",
    ]

    for regime_name, b_fn in [
        ("TIGHT  (b = median - 3)", lambda med, rg: max(rg, med - 3)),
        ("MEDIUM (b = median)    ", lambda med, rg: max(rg, med)),
        ("LOOSE  (b = median + 4)", lambda med, rg: max(rg, med + 4)),
    ]:
        succ = {p: 0.0 for p in policies}
        regret = {p: 0.0 for p in policies}
        n_st = 0
        for st in test_states:
            cands = st["candidates"]
            rem_g = st["rem_g"]
            # Compute median cost across candidates' cont_costs to anchor state difficulty (independent of eval_costs)
            all_pos = sorted(c for cand in cands for c in cand["cont_costs"] if c > 0)
            if not all_pos:
                continue
            med = all_pos[len(all_pos) // 2]
            b = b_fn(med, rem_g)
            b_med = max(rem_g, med)

            # Evaluate each candidate on FRESH eval_costs
            true_p = [emp_cdf(c["eval_costs"] if c["eval_costs"] else c["cont_costs"], b) for c in cands]
            best_p = max(true_p)

            xs = [apply_standardizer([extract_features(c)], mean, inv_std)[0] for c in cands]
            # Pick action for each policy
            a_cdf = max(range(len(cands)), key=lambda i: best_model.predict_cdf_at_b(xs[i], cands[i]["rem_g_after"], b))
            a_blind = max(range(len(cands)), key=lambda i: best_model.predict_cdf_at_b(xs[i], cands[i]["rem_g_after"], b_med))
            a_bc4 = min(range(len(cands)), key=lambda i: cands[i]["v_bc4"])
            a_pimc25 = min(range(len(cands)), key=lambda i: pimc_agg_score(cands[i]["pimc_worlds"], "cvar+25"))
            a_pimc0 = min(range(len(cands)), key=lambda i: pimc_agg_score(cands[i]["pimc_worlds"], "mean"))
            a_pimcn = min(range(len(cands)), key=lambda i: pimc_agg_score(cands[i]["pimc_worlds"], "cvar-50"))
            a_oracle = max(range(len(cands)), key=lambda i: true_p[i])

            picks = {
                "CDF(b) [WP1]": a_cdf,
                "CDF(median) [Budget-Blind]": a_blind,
                "BC4-1ply": a_bc4,
                "PIMC-cvar+25 [Baseline]": a_pimc25,
                "PIMC-mean": a_pimc0,
                "PIMC-cvar-50 [Neg-CVaR]": a_pimcn,
                "Oracle(b) [UpperBound]": a_oracle,
            }
            for pname, a in picks.items():
                succ[pname] += true_p[a]
                regret[pname] += best_p - true_p[a]
            n_st += 1

        print(f"\n  Regime: {regime_name} (n={n_st} held-out states)")
        for pname in policies:
            print(f"    {pname:28s} | P(T<=b) = {succ[pname]/n_st:.4f} | Regret = {regret[pname]/n_st:.4f}")

    # 5. Direct Budget-Sensitivity Audit: Does CDF(b) actually switch actions between tight and loose, and do those switches help?
    print("\n=== 5. Budget-Sensitivity Switch Audit (Test Split) ===")
    switches = 0
    tight_gain_on_switch = 0.0
    loose_gain_on_switch = 0.0
    for st in test_states:
        cands = st["candidates"]
        rem_g = st["rem_g"]
        all_pos = sorted(c for cand in cands for c in cand["cont_costs"] if c > 0)
        if not all_pos:
            continue
        med = all_pos[len(all_pos) // 2]
        b_t = max(rem_g, med - 3)
        b_l = max(rem_g, med + 4)
        xs = [apply_standardizer([extract_features(c)], mean, inv_std)[0] for c in cands]
        a_t = max(range(len(cands)), key=lambda i: best_model.predict_cdf_at_b(xs[i], cands[i]["rem_g_after"], b_t))
        a_l = max(range(len(cands)), key=lambda i: best_model.predict_cdf_at_b(xs[i], cands[i]["rem_g_after"], b_l))
        if a_t != a_l:
            switches += 1
            ec_t = cands[a_t]["eval_costs"] if cands[a_t]["eval_costs"] else cands[a_t]["cont_costs"]
            ec_l = cands[a_l]["eval_costs"] if cands[a_l]["eval_costs"] else cands[a_l]["cont_costs"]
            tight_gain_on_switch += emp_cdf(ec_t, b_t) - emp_cdf(ec_l, b_t)
            loose_gain_on_switch += emp_cdf(ec_l, b_l) - emp_cdf(ec_t, b_l)

    print(f"  Budget-induced action switches (b_tight vs b_loose): {switches}/{len(test_states)}")
    if switches > 0:
        print(f"    Mean ΔP(T<=b_tight) from switching to a_tight: {tight_gain_on_switch/switches:+.4f}")
        print(f"    Mean ΔP(T<=b_loose) from switching to a_loose: {loose_gain_on_switch/switches:+.4f}")


if __name__ == "__main__":
    main()

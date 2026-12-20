#!/usr/bin/env python3
"""Exact Markov chain statistics for the JstrisRounded garbage-hole kernel
vs the legacy Uniform-reject kernel:
  - Stationary distribution pi
  - P(|delta| = 1)
  - Mean/var of |delta| and edge rate P(h in {0, 9})
  - Exact distribution of first column repeat time (2^10 x 10 DP)
"""
import json
from fractions import Fraction
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "kernel_stats.json"


def jstris_rounded_weights():
    # Math.round(U * 9) for U ~ Uniform[0, 1):
    # 0 -> [0, 0.5/9) weight 1/18
    # 1..8 -> [k-0.5, k+0.5)/9 weight 1/9 = 2/18
    # 9 -> [8.5/9, 1) weight 1/18
    return [Fraction(1, 18)] + [Fraction(1, 9)] * 8 + [Fraction(1, 18)]


def uniform_weights():
    return [Fraction(1, 10)] * 10


def build_transition(q):
    # Reject duplicate with previous hole
    P = []
    for i in range(10):
        denom = 1 - q[i]
        row = [Fraction(0) if j == i else q[j] / denom for j in range(10)]
        assert sum(row) == 1
        P.append(row)
    return P


def stationary_distribution(q):
    # Detailed balance for reject-self: pi_i propto q_i * (1 - q_i)
    raw = [qi * (1 - qi) for qi in q]
    s = sum(raw)
    pi = [x / s for x in raw]
    return pi


def verify_stationary(P, pi):
    for j in range(10):
        lhs = sum(pi[i] * P[i][j] for i in range(10))
        assert lhs == pi[j], f"Stationary check failed at {j}: {lhs} != {pi[j]}"


def first_repeat_distribution(P, pi):
    """Exact distribution of T = min{t >= 1 : h_t in {h_0, ..., h_{t-1}}},
    starting from h_0 ~ pi. Note T >= 2 because adjacent holes differ.
    State (mask, last_col) has sum of probs of non-repeating paths of length k (k = popcount(mask)).
    """
    # Use float64 here for speed (exact Fraction DP over 1024*10*10 transitions is slow, though tiny).
    # We'll verify total probability sums to 1 to <1e-14.
    Pf = [[float(x) for x in row] for row in P]
    pif = [float(x) for x in pi]

    # cur[(mask, last)] = prob
    cur = {}
    for c in range(10):
        cur[(1 << c, c)] = pif[c]

    surv = [0.0] * 12  # surv[k] = P(all k+1 holes h_0..h_k are distinct)
    surv[0] = 1.0
    pmf = {}  # T -> P(T = t), t in 2..11 (pigeonhole guarantees T <= 10! wait: 11th hole h_10 MUST repeat)

    for step in range(1, 11):  # choosing h_step
        nxt = {}
        repeat_prob = 0.0
        for (mask, last), prob in cur.items():
            row = Pf[last]
            for c in range(10):
                if c == last:
                    continue
                p_next = prob * row[c]
                if mask & (1 << c):
                    repeat_prob += p_next
                else:
                    key = (mask | (1 << c), c)
                    nxt[key] = nxt.get(key, 0.0) + p_next
        pmf[step] = repeat_prob
        surv[step] = sum(nxt.values())
        cur = nxt

    assert abs(sum(pmf.values()) - 1.0) < 1e-13, f"pmf sum = {sum(pmf.values())}"
    assert pmf[1] == 0.0
    assert abs(surv[10]) < 1e-13

    mean_T = sum(t * p for t, p in pmf.items())
    # Conditional on each starting hole h_0
    per_start_mean = []
    for h0 in range(10):
        c_cur = {(1 << h0, h0): 1.0}
        c_pmf = {}
        for step in range(1, 11):
            nxt = {}
            rp = 0.0
            for (mask, last), prob in c_cur.items():
                row = Pf[last]
                for c in range(10):
                    if c == last:
                        continue
                    pn = prob * row[c]
                    if mask & (1 << c):
                        rp += pn
                    else:
                        k = (mask | (1 << c), c)
                        nxt[k] = nxt.get(k, 0.0) + pn
            c_pmf[step] = rp
            c_cur = nxt
        per_start_mean.append(sum(t * p for t, p in c_pmf.items()))

    return {
        "pmf_index_T": {str(t): pmf[t] for t in range(2, 11)},  # h_T repeats one of h_0..h_{T-1}
        "surv_distinct_len": {str(k + 1): surv[k] for k in range(11)},
        "mean_first_repeat_index": mean_T,
        "mean_distinct_prefix_len": mean_T,  # # of distinct holes {h_0,...,h_{T-1}} equals T
        "per_start_mean_T": per_start_mean,
    }


def analyze_kernel(name, q):
    P = build_transition(q)
    pi = stationary_distribution(q)
    verify_stationary(P, pi)

    edge_prob = pi[0] + pi[9]
    p_adj1 = sum(pi[i] * P[i][j] for i in range(10) for j in range(10) if abs(i - j) == 1)
    p_adj2 = sum(pi[i] * P[i][j] for i in range(10) for j in range(10) if abs(i - j) == 2)
    mean_abs_delta = sum(pi[i] * P[i][j] * abs(i - j) for i in range(10) for j in range(10))
    var_abs_delta = sum(
        pi[i] * P[i][j] * (abs(i - j) - float(mean_abs_delta)) ** 2
        for i in range(10) for j in range(10)
    )
    # Parity flip probability: P(h_t mod 2 != h_{t-1} mod 2)
    p_parity_flip = sum(pi[i] * P[i][j] for i in range(10) for j in range(10) if (i - j) % 2 != 0)

    # Exact transition matrix for distance |delta| = d in 1..9
    dist_pmf = {}
    for d in range(1, 10):
        dist_pmf[str(d)] = float(
            sum(pi[i] * P[i][j] for i in range(10) for j in range(10) if abs(i - j) == d)
        )

    # Expected return time to column c is 1/pi[c] (Kac's lemma)
    mean_return = [float(1 / p) for p in pi]

    # Expected repeat gap for a single column (non-adjacent repeats only): already 1/pi[c]
    # Entropy rate H(h_t | h_{t-1})
    import math
    h_rate = -sum(
        float(pi[i] * P[i][j]) * math.log2(float(P[i][j]))
        for i in range(10) for j in range(10) if P[i][j] > 0
    )

    rep = first_repeat_distribution(P, pi)
    return {
        "name": name,
        "q_exact": [str(x) for x in q],
        "pi_exact": [str(x) for x in pi],
        "pi_float": [float(x) for x in pi],
        "edge_prob_0_or_9": float(edge_prob),
        "edge_prob_exact": str(edge_prob),
        "p_abs_delta_eq_1": float(p_adj1),
        "p_abs_delta_eq_1_exact": str(p_adj1),
        "p_abs_delta_eq_2": float(p_adj2),
        "p_parity_flip": float(p_parity_flip),
        "p_parity_flip_exact": str(p_parity_flip),
        "mean_abs_delta": float(mean_abs_delta),
        "std_abs_delta": float(var_abs_delta) ** 0.5,
        "dist_pmf": dist_pmf,
        "entropy_rate_bits": h_rate,
        "kac_mean_return": mean_return,
        "first_repeat": rep,
    }


def main():
    res = {
        "jstris_rounded": analyze_kernel("JstrisRounded", jstris_rounded_weights()),
        "uniform_reject": analyze_kernel("UniformReject", uniform_weights()),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2) + "\n")

    for k, v in res.items():
        print(f"=== {v['name']} ===")
        print(f"  pi(0) = pi(9) = {v['pi_exact'][0]} ({v['pi_float'][0]:.6f})")
        print(f"  pi(1..8)      = {v['pi_exact'][1]} ({v['pi_float'][1]:.6f})")
        print(f"  P(edge)       = {v['edge_prob_exact']} ({v['edge_prob_0_or_9']:.6f})")
        print(f"  P(|d|=1)      = {v['p_abs_delta_eq_1_exact']} ({v['p_abs_delta_eq_1']:.6f})")
        print(f"  P(|d|=2)      = {v['p_abs_delta_eq_2']:.6f}")
        print(f"  P(flip par.)  = {v['p_parity_flip_exact']} ({v['p_parity_flip']:.6f})")
        print(f"  E[|d|]        = {v['mean_abs_delta']:.6f}  SD={v['std_abs_delta']:.6f}")
        print(f"  H(h_t|h_t-1)  = {v['entropy_rate_bits']:.6f} bits")
        print(f"  E[first rep T]= {v['first_repeat']['mean_first_repeat_index']:.6f} (h_T repeats h_0..h_{{T-1}})")
        print("  P(T = t)      =", {int(t): round(p, 5) for t, p in v["first_repeat"]["pmf_index_T"].items()})


if __name__ == "__main__":
    main()

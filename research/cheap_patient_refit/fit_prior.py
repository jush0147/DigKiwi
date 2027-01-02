#!/usr/bin/env python3
"""Refit Cheap Patient's 14-parameter Prior (CHEAP_NEAR T=1.35, CHEAP_FAR T=1.67) for lite.bin CHEAP trials,
and evaluate 5-fold out-of-fold CV on the calibration boards against Steady (SMALL) and unrefitted NEAR (#450).
Pure Python stdlib (no external dependencies)."""
import gzip
import math
import random
import sys

PACE = 0.535

# #411 Steady SMALL prior (for CHEAP lite.bin trials, 1-signal luck-off mean)
SMALL = [
    [0.3011, 0.0016, 0.0070, 0.1503, -0.0041, 0.0069, 0.0140, 0.1937],
    [0.7064, -0.0201, 0.0181, 0.7262, -0.0385, 0.0171, 0.0294, 0.3458],
    [0.7421, -0.0455, 0.0206, 0.8419, -0.0872, 0.0216, 0.0406, 0.4211],
]

# #285 unrefitted USUAL NEAR prior (T = 1.35)
NEAR_UNREFIT = [
    [0.4880, -0.0017, 0.3700, -0.0009, 0.5037, -0.0004, 0.0075, 0.0089, 0.0101, 0.0116, 0.0095, 0.1635, 0.1923, 0.0420],
    [0.8900, -0.0584, 0.8661, -0.0494, 0.8382, -0.0457, 0.0187, 0.0229, 0.0261, 0.0282, 0.0235, 0.3199, 0.4748, 0.0879],
    [1.0842, -0.1697, 1.0856, -0.1551, 1.0928, -0.1782, 0.0384, 0.0444, 0.0453, 0.0573, 0.0452, 0.3844, 0.5640, 0.1039],
]

# #285 unrefitted USUAL FAR prior (T = 1.67)
FAR_UNREFIT = [
    [0.4764, -0.0014, 0.3700, -0.0009, 0.5102, 0.0000, 0.0074, 0.0093, 0.0101, 0.0125, 0.0094, 0.1635, 0.2197, 0.0417],
    [0.9008, -0.0608, 0.8661, -0.0494, 0.8492, -0.0477, 0.0188, 0.0246, 0.0261, 0.0314, 0.0233, 0.3199, 0.5420, 0.0873],
    [1.0819, -0.1670, 1.0856, -0.1551, 1.0894, -0.1760, 0.0380, 0.0460, 0.0453, 0.0640, 0.0453, 0.3844, 0.6087, 0.1022],
]


def open_any(path):
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path, "r")


def read_cal(files):
    out = []
    for f in files:
        with open_any(f) as fh:
            for line in fh:
                v = line.rstrip("\n").split("\t")
                if len(v) < 5:
                    continue
                locks = [x.split(";") for x in v[4:]]
                if not all(len(x) == 5 for x in locks):
                    continue
                words = [float(x[0]) for x in locks]
                data = [
                    [
                        [float(y) / 1000.0 for y in x[1 + q].split(",")] if x[1 + q] else []
                        for q in range(4)
                    ]
                    for x in locks
                ]
                out.append((v[0], words, data))
    return out


def cls(w):
    return int(w >= 0.1) + int(w >= 0.4)


def soft(a, b, T):
    n = len(a)
    k = min(min(a), min(b))
    x = [math.exp(-T * (v - k)) for v in a]
    y = [math.exp(-T * (v - k)) for v in b]
    A = sum(x) / n
    B = sum(y) / n
    p = -math.log(A / B) / T
    q = [-(xi / A - yi / B) / T for xi, yi in zip(x, y)]
    return p, q


def signals(x, y, T):
    n = len(x[0])
    d = [x[0][i] - y[0][i] for i in range(n)]
    dm = sum(d) / n
    p, q = soft(x[1], y[1][:n], T)
    qm = sum(q) / n
    e0 = [v - dm for v in d]
    e1 = [v - qm for v in q]
    return (dm, p), e0, e1


def linfit(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx if sxx > 1e-12 else 0.0
    offset = my - slope * mx
    return slope, offset


def clip_sym_2x2(w00, w11, w01, floor=1e-4):
    """Eigenvalue-clip a 2x2 symmetric matrix [[w00, w01], [w01, w11]] at `floor`."""
    tr = w00 + w11
    diff = w00 - w11
    rad = math.hypot(diff, 2.0 * w01)
    l1 = 0.5 * (tr + rad)
    l2 = 0.5 * (tr - rad)
    c1 = max(l1, floor)
    c2 = max(l2, floor)
    if rad < 1e-15:
        return c1, c1, 0.0
    # Eigenvector for l1
    if abs(w01) > 1e-15:
        vx, vy = l1 - w11, w01
    elif w00 >= w11:
        vx, vy = 1.0, 0.0
    else:
        vx, vy = 0.0, 1.0
    norm = math.hypot(vx, vy)
    ux, uy = vx / norm, vy / norm
    # u2 = (-uy, ux)
    nw00 = c1 * ux * ux + c2 * uy * uy
    nw11 = c1 * uy * uy + c2 * ux * ux
    nw01 = (c1 - c2) * ux * uy
    return nw00, nw11, nw01


def learn_prior(R, I, T, anchor=None):
    """Exact #285 price_race.py 14-parameter estimator.
    When `anchor` is given (e.g. #285's 6,456-board NEAR/FAR), keep its exact trial-independent (p[0], p[1])
    for E[Y | w] and fit only the trial-dependent parameters p[2..14] for CHEAP (lite.bin)."""
    out_14 = []
    counts = []
    for c in range(3):
        s, y, m0, m1 = [], [], [], []
        N00, N11, N01, ns = [], [], [], []
        for i in I:
            _, w, x = R[i]
            for j in range(1, len(w)):
                if cls(w[j]) != c or len(x[j][0]) < 12 or len(x[j][2]) < 12:
                    continue
                (a0, a1), e0, e1 = signals(x[j], x[0], T)
                if abs(a0) > 5.0 or abs(a1) > 5.0:
                    continue
                k = len(x[j][2])
                yv, _ = soft(x[j][3], x[0][3][:k], T)
                if abs(yv) > 5.0:
                    continue
                nf = len(e0)
                s.append(w[j])
                y.append(yv)
                m0.append(a0)
                m1.append(a1)
                N00.append(sum(u * u for u in e0) / (nf - 1))
                N11.append(sum(u * u for u in e1) / (nf - 1))
                N01.append(sum(u * v for u, v in zip(e0, e1)) / (nf - 1))
                ns.append(nf)
        cnt = len(s)
        counts.append(cnt)
        if anchor is not None:
            by_s, by_o = anchor[c][0], anchor[c][1]
        else:
            by_s, by_o = linfit(s, y)
        b0_s, b0_o = linfit(s, m0)
        b1_s, b1_o = linfit(s, m1)
        ry = [yv - (by_s * sv + by_o) for sv, yv in zip(s, y)]
        r0 = [mv - (b0_s * sv + b0_o) for sv, mv in zip(s, m0)]
        r1 = [mv - (b1_s * sv + b1_o) for sv, mv in zip(s, m1)]
        g0 = sum(a * b for a, b in zip(ry, r0)) / cnt
        g1 = sum(a * b for a, b in zip(ry, r1)) / cnt
        w00 = sum(a * a for a in r0) / cnt - sum(v / nf for v, nf in zip(N00, ns)) / cnt
        w11 = sum(a * a for a in r1) / cnt - sum(v / nf for v, nf in zip(N11, ns)) / cnt
        w01 = sum(a * b for a, b in zip(r0, r1)) / cnt - sum(v / nf for v, nf in zip(N01, ns)) / cnt
        w00, w11, w01 = clip_sym_2x2(w00, w11, w01, 1e-4)
        o00 = sum(N00) / cnt
        o11 = sum(N11) / cnt
        o01 = sum(N01) / cnt
        out_14.append([by_s, by_o, b0_s, b0_o, b1_s, b1_o, g0, g1, w00, w11, w01, o00, o11, o01])
    return out_14, counts


def above(z):
    return max(math.exp(-z * z / 2.0) / 2.5066282746 - z * 0.5 * math.erfc(z / math.sqrt(2.0)), 0.0)


def form2(x0, x1, v0, v1, v2, n0, n1, n2, n, y0, y1):
    m0 = v0 + n0 / n
    m1 = v1 + n1 / n
    m2 = v2 + n2 / n
    return (x0 * (m1 * y0 - m2 * y1) + x1 * (m0 * y1 - m2 * y0)) / (m0 * m1 - m2 * m2)


def spend_patient(P14, s, x, T, most=48, cap=36, least=1e-5, step=4, weight=12):
    K = len(s)
    p = [P14[cls(v)] for v in s]
    mean = [0.0] + [p[j][0] * s[j] + p[j][1] for j in range(1, K)]
    noise = [[q[11], q[12], q[13]] for q in p]
    seen = [0] * K
    plays = 0
    top = [min(most, len(x[j][0])) for j in range(K)]

    while True:
        best = (least, 0, 0)
        for j in range(1, K):
            n = seen[j]
            new = step + max(0, n + step - seen[0])
            if n + step > top[j] or plays + new > cap:
                continue
            pj = p[j]
            nj = noise[j]
            t0 = form2(pj[6], pj[7], pj[8], pj[9], pj[10], nj[0], nj[1], nj[2], n, pj[6], pj[7]) if n else 0.0
            t1 = form2(pj[6], pj[7], pj[8], pj[9], pj[10], nj[0], nj[1], nj[2], n + step, pj[6], pj[7])
            d = max(t1 - t0, 1e-12) ** 0.5
            other = min(mean[i] for i in range(K) if i != j)
            w = d * above(abs(mean[j] - other) / d) / new
            if w > best[0]:
                best = (w, j, new)
        _, j, new = best
        if j == 0:
            break
        n = seen[j] = seen[j] + step
        seen[0] = max(seen[0], n)
        plays += new
        pj = p[j]
        (a0, a1), e0, e1 = signals([x[j][0][:n], x[j][1][:n]], [x[0][0][:n], x[0][1][:n]], T)
        s00 = sum(u * u for u in e0)
        s11 = sum(u * u for u in e1)
        s01 = sum(u * v for u, v in zip(e0, e1))
        noise[j] = [
            (weight * pj[11] + s00) / (weight - 1 + n),
            (weight * pj[12] + s11) / (weight - 1 + n),
            (weight * pj[13] + s01) / (weight - 1 + n),
        ]
        off0 = a0 - pj[2] * s[j] - pj[3]
        off1 = a1 - pj[4] * s[j] - pj[5]
        nj = noise[j]
        mean[j] = pj[0] * s[j] + pj[1] + form2(pj[6], pj[7], pj[8], pj[9], pj[10], nj[0], nj[1], nj[2], n, off0, off1)
    return min(range(K), key=lambda i: mean[i]), plays


def spend_steady(line, s, x, most=48, cap=36, least=1e-6, step=4):
    K = len(s)
    p = [line[cls(v)] for v in s]
    mean = [0.0] + [p[j][0] * s[j] + p[j][1] for j in range(1, K)]
    noise = [1.2 * q[7] for q in p]
    seen = [0] * K
    plays = 0
    top = [min(most, len(x[j][0])) for j in range(K)]

    while True:
        best = (least, 0, 0)
        for j in range(1, K):
            n = seen[j]
            new = step + max(0, n + step - seen[0])
            if n + step > top[j] or plays + new > cap:
                continue
            c, v = p[j][5], p[j][6]
            t0 = (c * c / (v + noise[j] / n)) if n else 0.0
            t1 = c * c / (v + noise[j] / (n + step))
            d = max(t1 - t0, 1e-12) ** 0.5
            other = min(mean[i] for i in range(K) if i != j)
            w = d * above(abs(mean[j] - other) / d) / new
            if w > best[0]:
                best = (w, j, new)
        _, j, new = best
        if j == 0:
            break
        n = seen[j] = seen[j] + step
        seen[0] = max(seen[0], n)
        plays += new
        d = [x[j][0][k] - x[0][0][k] for k in range(n)]
        m = sum(d) / n
        a, o, _, a4, o4, c, v, one = p[j]
        noise[j] = (6.0 * one + sum((u - m) ** 2 for u in d)) / (5.0 + n)
        mean[j] = a * s[j] + o + c / (v + noise[j] / n) * (m - a4 * s[j] - o4)
    return min(range(K), key=lambda i: mean[i]), plays


def main():
    files = sys.argv[1:]
    R = read_cal(files)
    seeds = sorted({r[0] for r in R})
    at = [seeds.index(r[0]) for r in R]
    n_choice = sum(len(r[1]) > 1 for r in R)
    print(f"Loaded {len(R)} boards from {len(seeds)} seeds ({n_choice} with >=2 candidates, {100*n_choice/len(R):.1f}%)")

    for label, T, anch in [("CHEAP_NEAR", 1.35, NEAR_UNREFIT), ("CHEAP_FAR", 1.67, FAR_UNREFIT)]:
        P14, cnts = learn_prior(R, list(range(len(R))), T, anchor=anch)
        print(f"\n=== Fitted {label} (anchored p[0..2] to #285, T={T}, class counts={cnts}) ===")
        print(f"const {label}: (f64, Prior) = ({T:.2f}, [")
        for row in P14:
            print("    [" + ", ".join(f"{v:.4f}" for v in row) + "],")
        print("]);")

    # 5-fold out-of-fold CV at T=1.35
    T = 1.35
    fold_anch = [learn_prior(R, [i for i in range(len(R)) if at[i] % 5 != f], T, anchor=NEAR_UNREFIT)[0] for f in range(5)]
    fold_free = [learn_prior(R, [i for i in range(len(R)) if at[i] % 5 != f], T, anchor=None)[0] for f in range(5)]

    rng = random.Random(1)
    n_seeds = len(seeds)
    cnt = [0] * n_seeds
    for a in at:
        cnt[a] += 1
    boots = [[rng.randrange(n_seeds) for _ in range(n_seeds)] for _ in range(4000)]

    def say(g):
        by_s = [0.0] * n_seeds
        for a, val in zip(at, g):
            by_s[a] += val
        vals = []
        for idx in boots:
            num = sum(by_s[k] for k in idx)
            den = sum(cnt[k] for k in idx)
            vals.append(num / den)
        vals.sort()
        lo, hi = vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals))]
        mu = sum(g) / len(g)
        return f"{100*mu/PACE:+.2f}% [{100*lo/PACE:+.2f}, {100*hi/PACE:+.2f}]"

    def eval_rule(name, fn):
        m_gain = [0.0] * len(R)
        t_gain = [0.0] * len(R)
        plays = 0
        sw = 0
        for i, (_, s, x) in enumerate(R):
            if len(s) < 2:
                continue
            j, u = fn(i, s, x)
            plays += u
            if j > 0:
                sw += 1
                k = len(x[j][2])
                m_gain[i] = sum(x[0][2][t] - x[j][2][t] for t in range(k)) / k
                t_gain[i] = -soft(x[j][3], x[0][3][:k], T)[0]
        print(f"{name:34s} | plays {plays/len(R):5.1f} | sw {100*sw/len(R):5.1f}% | mean {say(m_gain)} | tilt1.35 {say(t_gain)}")
        return m_gain, t_gain

    print("\n=== 5-Fold Out-of-Fold Exam Evaluation (T = 1.35, 4 PPS cap=36 & cap=80) ===")
    m_st, t_st = eval_rule("steady_36 (SMALL)", lambda i, s, x: spend_steady(SMALL, s, x, cap=36, least=1e-6))
    m_un, t_un = eval_rule("cheap_unrefit_36 (NEAR #450)", lambda i, s, x: spend_patient(NEAR_UNREFIT, s, x, T, cap=36, least=1e-5))
    m_an, t_an = eval_rule("cheap_refit_anch_36 (OOF)", lambda i, s, x: spend_patient(fold_anch[at[i] % 5], s, x, T, cap=36, least=1e-5))
    m_an6, t_an6 = eval_rule("cheap_refit_anch_36 (least=1e-6)", lambda i, s, x: spend_patient(fold_anch[at[i] % 5], s, x, T, cap=36, least=1e-6))
    m_fr, t_fr = eval_rule("cheap_refit_free_36 (OOF)", lambda i, s, x: spend_patient(fold_free[at[i] % 5], s, x, T, cap=36, least=1e-5))
    m_an80, t_an80 = eval_rule("cheap_refit_anch_80 (OOF)", lambda i, s, x: spend_patient(fold_anch[at[i] % 5], s, x, T, cap=80, least=1e-5))

    print("\n=== Paired Differences (5-Fold OOF) ===")
    print(f"anch_36 - unrefit_36 : mean {say([a - b for a, b in zip(m_an, m_un)])} | tilt1.35 {say([a - b for a, b in zip(t_an, t_un)])}")
    print(f"anch_36 - steady_36  : mean {say([a - b for a, b in zip(m_an, m_st)])} | tilt1.35 {say([a - b for a, b in zip(t_an, t_st)])}")
    print(f"anch_36(1e-6) - st36 : mean {say([a - b for a, b in zip(m_an6, m_st)])} | tilt1.35 {say([a - b for a, b in zip(t_an6, t_st)])}")
    print(f"anch_80 - steady_36  : mean {say([a - b for a, b in zip(m_an80, m_st)])} | tilt1.35 {say([a - b for a, b in zip(t_an80, t_st)])}")


if __name__ == "__main__":
    main()


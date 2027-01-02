#!/usr/bin/env python3
"""
Pure-Python dev calibration & ablation study for SOFT + Steady fusion (T=1.35, target=165).
Aligns `dev_wishes_422.tsv` (48w_wide, 96w_funnel, 192w_funnel full-net wishes) with
`research/cheap_patient_refit/cal_boards_422.tsv.gz` (48 CHEAP lite.bin trials + 16 independent USUAL futures)
on the 24 dev seeds (2027010200..2027010223). Zero blind seeds touched!
"""
import gzip, math, random, sys

PACE = 0.535
T = 1.35

# Exact steady.rs SMALL (lite.bin linear trials)
SMALL = [
    [0.3011, 0.0016, 0.0070, 0.1503, -0.0041, 0.0069, 0.0140, 0.1937],
    [0.7064, -0.0201, 0.0181, 0.7262, -0.0385, 0.0171, 0.0294, 0.3458],
    [0.7421, -0.0455, 0.0206, 0.8419, -0.0872, 0.0216, 0.0406, 0.4211],
]

# Exact 5ebffe45 coef135.txt [word, const, dm, dp] fitted on 6,456 boards
COEF_135 = [
    [0.2266, 0.0073, -0.5676, 0.6649],
    [0.6624, -0.0230, -0.7721, 0.8546],
    [0.6901, -0.0343, -0.8985, 0.9898],
]


def cls(gap):
    return (1 if gap >= 0.1 else 0) + (1 if gap >= 0.4 else 0)


def erfc_approx(x):
    return math.erfc(x)


def above(z):
    e = erfc_approx(z / math.sqrt(2.0))
    return max(0.0, math.exp(-0.5 * z * z) / 2.5066282746 - 0.5 * z * e)


def price_lse(vals, tilt=T):
    m = sum(vals) / len(vals)
    zs = [-tilt * (v - m) for v in vals]
    mz = max(zs)
    g = sum(math.exp(z - mz) for z in zs) / len(vals)
    return m - (mz + math.log(g)) / tilt


def load_cal(path):
    boards = {}
    with gzip.open(path, "rt") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            key = (int(parts[0]), int(parts[1]))
            cands = []
            for tok in parts[4:]:
                w_s, co_s, ci_s, uo_s, ui_s = tok.split(";")
                if not co_s:
                    continue
                cands.append({
                    "gap48": float(w_s),
                    "c_off": [float(x) / 1000.0 for x in co_s.split(",")],
                    "c_in": [float(x) / 1000.0 for x in ci_s.split(",")],
                    "u_off": [float(x) / 1000.0 for x in uo_s.split(",")],
                    "u_in": [float(x) / 1000.0 for x in ui_s.split(",")],
                })
            if len(cands) >= 2:
                boards[key] = cands
    return boards


def load_wishes(path):
    wishes = {}
    with open(path) as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            key = (int(parts[0]), int(parts[1]))
            modes = {}
            for name, col in (("48w", parts[4]), ("96w", parts[5]), ("192w", parts[6])):
                arr = []
                for tok in col.split(";"):
                    if tok == "NA":
                        arr.append(None)
                    else:
                        g, m135, p135, m167, p167 = map(float, tok.split(","))
                        arr.append((g, m135, p135, m167, p167))
                modes[name] = arr
            wishes[key] = modes
    return wishes


def sim_steady(cands, tail_bonus, cap=80, step=4, most=48, least=1e-6):
    """Exact mirror of steady.rs Steady::choose with additive tail_bonus."""
    k = len(cands)
    gaps = [c["gap48"] for c in cands]
    priors = [SMALL[cls(g)] for g in gaps]
    mean = [0.0 if i == 0 else priors[i][0] * gaps[i] + priors[i][1] + tail_bonus[i] for i in range(k)]
    noise = [1.2 * priors[i][7] for i in range(k)]
    seen = [0] * k
    plays = 0
    while True:
        pick = (least, 0, 0)
        for i in range(1, k):
            n = seen[i]
            fresh = step + max(0, n + step - seen[0])
            if n + step > most or plays + fresh > cap:
                continue
            c, v = priors[i][5], priors[i][6]
            t_cur = 0.0 if n == 0 else (c * c) / (v + noise[i] / n)
            t_nxt = (c * c) / (v + noise[i] / (n + step))
            d = math.sqrt(max(t_nxt - t_cur, 1e-12))
            other = min(mean[j] for j in range(k) if j != i)
            worth = d * above(abs(mean[i] - other) / d) / fresh
            if worth > pick[0]:
                pick = (worth, i, fresh)
        _, i, fresh = pick
        if i == 0:
            break
        n = seen[i] + step
        seen[i] = n
        seen[0] = max(seen[0], n)
        plays += fresh
        a, o, _, a4, o4, c, v, one = priors[i]
        diff = [cands[i]["c_off"][t] - cands[0]["c_off"][t] for t in range(n)]
        m = sum(diff) / n
        ss = sum((x - m) ** 2 for x in diff)
        noise[i] = (6.0 * one + ss) / (5.0 + n)
        mean[i] = a * gaps[i] + o + tail_bonus[i] + c / (v + noise[i] / n) * (m - a4 * gaps[i] - o4)
    best = min(range(k), key=lambda i: mean[i])
    return best, plays


def mode_reorder_and_bonus(cands, wlist, mode_kind, scale=1.0):
    """
    Simulate what Engine::decide actually does when Pilot runs `wlist` (e.g. 96w_funnel):
    Pilot's own best candidate `b` (argmin of wlist[j][0]) becomes candidate 0!
    Returns (order, tail_bonus_in_order) where `order` maps local idx -> original cands idx.
    """
    valid = [j for j, w in enumerate(wlist) if w is not None]
    if len(valid) < 2:
        return list(range(len(cands))), [0.0] * len(cands)
    # Sort valid candidates by their gap in this mode (Pilot's ranked order!)
    order = sorted(valid, key=lambda j: wlist[j][0])
    b = order[0]
    g0 = wlist[b][0]
    # Keep within 1.0 row of this mode's best
    order = [j for j in order if wlist[j][0] - g0 <= 1.0]
    if len(order) < 2:
        return [b], [0.0]
    _, m0, p0, _, _ = wlist[b]
    tb = [0.0]
    for j in order[1:]:
        gap = wlist[j][0] - g0
        c = cls(gap)
        _, mi, pi, _, _ = wlist[j]
        dm, dp = mi - m0, pi - p0
        r = COEF_135[c]
        if mode_kind == "none":
            tb.append(0.0)
        elif mode_kind == "pure_spread":
            tb.append(scale * r[3] * (dp - dm))
        elif mode_kind == "soft_prior":
            soft_p = r[0] * gap + r[1] + r[2] * dm + r[3] * dp
            st_p = SMALL[c][0] * gap + SMALL[c][1]
            tb.append(scale * (soft_p - st_p))
        else:
            raise ValueError(mode_kind)
    return order, tb


def bootstrap_ci(seed_list, seed_to_vals, B=4000, rng_seed=42):
    rng = random.Random(rng_seed)
    n = len(seed_list)
    sums = [sum(seed_to_vals[s]) for s in seed_list]
    cnts = [len(seed_to_vals[s]) for s in seed_list]
    tot_n = sum(cnts)
    mean = sum(sums) / tot_n
    boots = []
    for _ in range(B):
        bs = 0.0
        bn = 0
        for _ in range(n):
            idx = rng.randrange(n)
            bs += sums[idx]
            bn += cnts[idx]
        boots.append(bs / bn)
    boots.sort()
    lo = boots[int(0.025 * B)]
    hi = boots[int(0.975 * B)]
    return mean, lo, hi


def main():
    cal_path = sys.argv[1]
    wish_path = sys.argv[2]
    cal = load_cal(cal_path)
    wishes = load_wishes(wish_path)
    keys = sorted(set(cal.keys()) & set(wishes.keys()))
    # Verify exact candidate count match
    aligned = []
    for k in keys:
        c = cal[k]
        w = wishes[k]
        if len(w["48w"]) == len(c):
            # Check gap48 matches within 0.001
            ok = all(w["48w"][i] is not None and abs(w["48w"][i][0] - c[i]["gap48"]) < 0.01 for i in range(len(c)))
            if ok:
                aligned.append((k, c, w))
    seeds = sorted({k[0] for k, _, _ in aligned})
    print(f"Aligned {len(aligned)} / {len(keys)} boards across {len(seeds)} dev seeds (T={T}, independent 16-future USUAL ground truth).")

    # Precompute independent USUAL ground-truth diffs vs 48w candidate 0
    truth = []
    for k, c, w in aligned:
        m0 = sum(c[0]["u_off"]) / len(c[0]["u_off"])
        p0 = price_lse(c[0]["u_in"], T)
        dm = [sum(ci["u_off"]) / len(ci["u_off"]) - m0 for ci in c]
        dp = [price_lse(ci["u_in"], T) - p0 for ci in c]
        truth.append((k, c, w, dm, dp))

    configs = [
        ("48w_base (no steady)",       "48w",  "none",        0.0, False, 0),
        ("allin (48w + Steady c80)",   "48w",  "none",        0.0, True,  80),
        ("allin_c36 (48w + St c36)",   "48w",  "none",        0.0, True,  36),
        ("96w_own (no steady)",        "96w",  "none",        0.0, False, 0),
        ("96w_own + Steady c80",       "96w",  "none",        0.0, True,  80),
        ("soft_only_48w (0 trials)",   "48w",  "soft_prior",  1.0, False, 0),
        ("soft_only_96w (0 trials)",   "96w",  "soft_prior",  1.0, False, 0),
        ("soft_only_192w (0 trials)",  "192w", "soft_prior",  1.0, False, 0),
        ("soft_st_48w s1.0 c80",       "48w",  "soft_prior",  1.0, True,  80),
        ("soft_st_48w s0.5 c80",       "48w",  "soft_prior",  0.5, True,  80),
        ("soft_st_96w s1.0 c80",       "96w",  "soft_prior",  1.0, True,  80),
        ("soft_st_96w s0.75 c80",      "96w",  "soft_prior",  0.75,True,  80),
        ("soft_st_96w s0.5 c80",       "96w",  "soft_prior",  0.5, True,  80),
        ("soft_st_96w s1.0 c36",       "96w",  "soft_prior",  1.0, True,  36),
        ("spread_st_48w s1.0 c80",     "48w",  "pure_spread", 1.0, True,  80),
        ("spread_st_96w s1.0 c80",     "96w",  "pure_spread", 1.0, True,  80),
        ("spread_st_96w s0.5 c80",     "96w",  "pure_spread", 0.5, True,  80),
        ("soft_st_192w s1.0 c80",      "192w", "soft_prior",  1.0, True,  80),
        ("soft_st_192w s1.0 c36",      "192w", "soft_prior",  1.0, True,  36),
        ("spread_st_192w s1.0 c80",    "192w", "pure_spread", 1.0, True,  80),
    ]

    results = {}
    print(f"\n{'Strategy':28s} | {'Sw%':5s} | {'Plays':5s} | {'Lucky T=1.35 [95% CI]':25s} | {'Mean T=0 [95% CI]':25s} | {'vs allin Lucky [95% CI]':25s}")
    print("-" * 126)

    for name, wmode, mkind, scale, use_st, cap in configs:
        luck_by_s = {s: [] for s in seeds}
        mean_by_s = {s: [] for s in seeds}
        switches = 0
        tot_plays = 0
        for (seed, lock), c, w, dm, dp in truth:
            wlist = w[wmode]
            order, tb = mode_reorder_and_bonus(c, wlist, mkind, scale)
            sub_c = []
            g0 = wlist[order[0]][0] if wlist[order[0]] is not None else 0.0
            for j in order:
                sub = dict(c[j])
                sub["gap48"] = (wlist[j][0] - g0) if wlist[j] is not None else c[j]["gap48"]
                sub_c.append(sub)
            if use_st and len(sub_c) >= 2:
                local_pick, pl = sim_steady(sub_c, tb, cap=cap)
                tot_plays += pl
                orig_pick = order[local_pick]
            else:
                if mkind == "none" or len(sub_c) < 2:
                    orig_pick = order[0]
                else:
                    # Pick argmin of prior + tb
                    scores = [0.0 if i == 0 else SMALL[cls(sub_c[i]["gap48"])][0] * sub_c[i]["gap48"] + SMALL[cls(sub_c[i]["gap48"])][1] + tb[i] for i in range(len(sub_c))]
                    orig_pick = order[min(range(len(sub_c)), key=lambda i: scores[i])]
            if orig_pick != 0:
                switches += 1
            luck_by_s[seed].append(-dp[orig_pick])
            mean_by_s[seed].append(-dm[orig_pick])

        results[name] = (luck_by_s, mean_by_s)
        lm, llo, lhi = bootstrap_ci(seeds, luck_by_s)
        mm, mlo, mhi = bootstrap_ci(seeds, mean_by_s)
        if "allin (48w + Steady c80)" in results:
            base_l = results["allin (48w + Steady c80)"][0]
            diff_by_s = {s: [a - b for a, b in zip(luck_by_s[s], base_l[s])] for s in seeds}
            dm_v, dlo, dhi = bootstrap_ci(seeds, diff_by_s)
            diff_s = f"{100/PACE*dm_v:+6.2f}% [{100/PACE*dlo:+6.2f},{100/PACE*dhi:+6.2f}]"
        else:
            diff_s = "baseline"
        print(
            f"{name:28s} | {100*switches/len(truth):4.1f}% | {tot_plays/len(truth):5.1f} | "
            f"{100/PACE*lm:+6.2f}% [{100/PACE*llo:+6.2f},{100/PACE*lhi:+6.2f}] | "
            f"{100/PACE*mm:+6.2f}% [{100/PACE*mlo:+6.2f},{100/PACE*mhi:+6.2f}] | {diff_s}"
        )

    # Also evaluate correlation of (dp_w - dm_w) with true (dp_u - dm_u) across 48w, 96w, 192w!
    print("\n--- Diagnostics: Pure Tail-Spread Correlation (dp_w - dm_w) vs Independent USUAL (dp_u - dm_u) ---")
    for wmode in ("48w", "96w", "192w"):
        xs, ys, xp, yp = [], [], [], []
        for _, c, w, dm, dp in truth:
            wl = w[wmode]
            if wl[0] is None:
                continue
            _, m0, p0, _, _ = wl[0]
            for j in range(1, len(c)):
                if wl[j] is None:
                    continue
                _, mj, pj, _, _ = wl[j]
                xs.append((pj - p0) - (mj - m0))
                ys.append(dp[j] - dm[j])
                xp.append(pj - p0)
                yp.append(dp[j])
        def corr(a, b):
            ma, mb = sum(a)/len(a), sum(b)/len(b)
            cov = sum((x - ma)*(y - mb) for x, y in zip(a, b))
            va = sum((x - ma)**2 for x in a)
            vb = sum((y - mb)**2 for y in b)
            return cov / math.sqrt(max(va * vb, 1e-18))
        print(f"  {wmode:4s}: N={len(xs):4d} cands | corr(spread_w, true_spread) = {corr(xs, ys):+.3f} | corr(price_w, true_price) = {corr(xp, yp):+.3f}")


if __name__ == "__main__":
    main()

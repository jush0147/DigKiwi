#!/usr/bin/env python3
"""
Unbiased paired Guided SMC analyzer for SOFT + Steady vs #430 all-in (<=165).
Pure Python stdlib (no numpy). Computes group-level paired bootstrap 95% CIs (B=20,000),
LOO sensitivity, first/second-half split, drop-top-3 check, and group ESS.
"""
import csv, math, random, sys

TARGET = 165
LO = TARGET - 12  # 153..165 -> 13 columns


def load_rows(paths):
    groups = {}
    for p in paths:
        with open(p) as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or s.startswith("seed,"):
                    continue
                parts = s.split(",")
                seed = int(parts[0])
                arm = parts[1]
                rec = groups.setdefault(seed, {})
                if arm == "start":
                    rec["start"] = {
                        "alive": int(parts[2]),
                        "eff_root": float(parts[3]),
                        "resampled": int(parts[4]),
                        "boxed": int(parts[5]),
                        "time": float(parts[6]),
                        "s_per_lock": float(parts[7]),
                        "locks": int(parts[9]),
                        "noise": float(parts[10]),
                        "w": float(parts[11]),
                        "avg_lock": float(parts[12]),
                        "avg_dug": float(parts[13]),
                    }
                else:
                    sw, ca, pl = map(int, parts[8].split("/"))
                    tail = [float(x) for x in parts[11:]]
                    rec[arm] = {
                        "alive": int(parts[2]),
                        "eff_root": float(parts[3]),
                        "resampled": int(parts[4]),
                        "boxed": int(parts[5]),
                        "time": float(parts[6]),
                        "s_per_lock": float(parts[7]),
                        "switches": sw,
                        "calls": ca,
                        "plays": pl,
                        "locks": int(parts[9]),
                        "noise": float(parts[10]),
                        "tail": tail,
                    }
    return groups


def ess(xs):
    s = sum(xs)
    if s <= 0:
        return 0.0
    s2 = sum(x * x for x in xs)
    return (s * s) / s2


def rel_se(xs):
    n = len(xs)
    m = sum(xs) / n
    if m <= 0 or n < 2:
        return float("inf")
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    return math.sqrt(var / n) / m


def paired_ratio_ci(num, den, B=20000, seed=20270102):
    rng = random.Random(seed)
    n = len(num)
    est = sum(num) / sum(den) if sum(den) > 0 else float("nan")
    boots = []
    for _ in range(B):
        sn = 0.0
        sd = 0.0
        for _ in range(n):
            i = rng.randrange(n)
            sn += num[i]
            sd += den[i]
        boots.append(sn / sd if sd > 0 else float("inf"))
    boots.sort()
    return est, boots[int(0.025 * B)], boots[int(0.975 * B)]


def main():
    paths = sys.argv[1:]
    groups = load_rows(paths)
    seeds = sorted(groups.keys())
    # Identify arms present across all complete groups
    arm_sets = [set(groups[s].keys()) - {"start"} for s in seeds if "start" in groups[s]]
    common_arms = sorted(set.intersection(*arm_sets)) if arm_sets else []
    complete = [s for s in seeds if "start" in groups[s] and all(a in groups[s] for a in common_arms)]
    print(f"Loaded {len(complete)} complete groups across arms: {common_arms}")
    if not complete:
        return

    # Start summary
    st_list = [groups[s]["start"] for s in complete]
    print(
        f"Prefix (`start`): avg_lock={sum(x['avg_lock'] for x in st_list)/len(st_list):.1f}, "
        f"avg_dug={sum(x['avg_dug'] for x in st_list)/len(st_list):.1f}, "
        f"mean_w={sum(x['w'] for x in st_list)/len(st_list):.4e}, "
        f"boxed={sum(x['boxed'] for x in st_list)}, "
        f"mean_noise={sum(x['noise'] for x in st_list)/len(st_list):.2f}"
    )

    print("\n=== Per-Arm Summary ===")
    for arm in common_arms:
        rs = [groups[s][arm] for s in complete]
        tot_locks = sum(x["locks"] for x in rs)
        tot_sw = sum(x["switches"] for x in rs)
        tot_ca = sum(x["calls"] for x in rs)
        tot_pl = sum(x["plays"] for x in rs)
        tot_box = sum(x["boxed"] for x in rs)
        mean_spl = sum(x["s_per_lock"] for x in rs) / len(rs)
        mean_noise = sum(x["noise"] for x in rs) / len(rs)
        mean_eff = sum(x["eff_root"] for x in rs) / len(rs)
        print(
            f"  {arm:18s}: locks={tot_locks:6d} | s/lock(1t)={mean_spl:.3f} | "
            f"sw={tot_sw}/{tot_ca} ({100*tot_sw/max(tot_ca,1):4.1f}%) | plays/call={tot_pl/max(tot_ca,1):5.1f} | "
            f"noise={mean_noise:5.2f} | eff_root={mean_eff:.2f} | boxed={tot_box}"
        )

    print("\n=== Unbiased Rare-Tail Probabilities P(locks <= k) ===")
    for k in (165, 164, 163, 162, 161):
        idx = k - LO
        print(f"\nTarget <= {k}:")
        for arm in common_arms:
            xs = [groups[s][arm]["tail"][idx] for s in complete]
            m = sum(xs) / len(xs)
            rse = rel_se(xs)
            hits = sum(1 for x in xs if x > 0)
            g_ess = ess(xs)
            inv = (1.0 / m) if m > 0 else float("inf")
            print(f"  {arm:18s}: P = {m:.4e} (±{100*rse:4.1f}%, {hits:2d}/{len(complete)}, ESS={g_ess:4.1f}, ~1 in {inv:,.0f})")

    if "allin" in common_arms:
        print("\n=== Paired Ratios vs `allin` (20,000 Group Bootstrap) ===")
        for arm in common_arms:
            if arm == "allin":
                continue
            print(f"\n--- {arm} / allin ---")
            for k in (165, 164, 163, 162):
                idx = k - LO
                num = [groups[s][arm]["tail"][idx] for s in complete]
                den = [groups[s]["allin"]["tail"][idx] for s in complete]
                est, lo, hi = paired_ratio_ci(num, den)
                wins = sum(1 for a, b in zip(num, den) if a > b)
                ties = sum(1 for a, b in zip(num, den) if a == b)
                losses = sum(1 for a, b in zip(num, den) if a < b)
                print(f"  <={k}: {est:.3f}x [{lo:.3f}, {hi:.3f}]  ({wins}W / {ties}T / {losses}L)")
            # Sensitivity on primary target <= 165
            idx = 165 - LO
            num = [groups[s][arm]["tail"][idx] for s in complete]
            den = [groups[s]["allin"]["tail"][idx] for s in complete]
            half = len(complete) // 2
            h1 = sum(num[:half]) / sum(den[:half]) if sum(den[:half]) > 0 else float("nan")
            h2 = sum(num[half:]) / sum(den[half:]) if sum(den[half:]) > 0 else float("nan")
            loos = []
            for i in range(len(complete)):
                sn = sum(num) - num[i]
                sd = sum(den) - den[i]
                if sd > 0:
                    loos.append(sn / sd)
            # Drop top-3 of arm
            order_arm = sorted(range(len(complete)), key=lambda i: num[i], reverse=True)
            keep_no3 = set(order_arm[3:])
            no3_arm = sum(num[i] for i in keep_no3) / max(sum(den[i] for i in keep_no3), 1e-30)
            order_den = sorted(range(len(complete)), key=lambda i: den[i], reverse=True)
            keep_no3d = set(order_den[3:])
            no3_den = sum(num[i] for i in keep_no3d) / max(sum(den[i] for i in keep_no3d), 1e-30)
            print(
                f"  Sensitivity <=165: halves=({h1:.3f}x, {h2:.3f}x) | "
                f"LOO=[{min(loos):.3f}x, {max(loos):.3f}x] | "
                f"drop-top3({arm})={no3_arm:.3f}x | drop-top3(allin)={no3_den:.3f}x"
            )

    if "soft_spread_96" in common_arms and "soft_only_96" in common_arms:
        idx = 165 - LO
        num = [groups[s]["soft_spread_96"]["tail"][idx] for s in complete]
        den = [groups[s]["soft_only_96"]["tail"][idx] for s in complete]
        est, lo, hi = paired_ratio_ci(num, den)
        wins = sum(1 for a, b in zip(num, den) if a > b)
        ties = sum(1 for a, b in zip(num, den) if a == b)
        losses = sum(1 for a, b in zip(num, den) if a < b)
        print(f"\n=== Direct Ablation <=165: soft_spread_96 / soft_only_96 = {est:.3f}x [{lo:.3f}, {hi:.3f}] ({wins}W/{ties}T/{losses}L) ===")


if __name__ == "__main__":
    main()

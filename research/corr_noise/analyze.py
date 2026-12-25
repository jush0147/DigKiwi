#!/usr/bin/env python3
"""Parse all raw blind benchmark outputs in research/corr_noise/results/ and compute exact k, R, and 95% CIs."""
import glob
import math
import re
from collections import defaultdict

FEAT_NAMES = ["cells", "gaps", "turns", "cover0", "cover1", "max_h"]
FEAT_INV_L = [
    [0.19895900, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000],
    [-0.00518216, 1.44236030, 0.00000000, 0.00000000, 0.00000000, 0.00000000],
    [-0.07561806, -0.07323994, 0.41644688, 0.00000000, 0.00000000, 0.00000000],
    [-0.07450354, -0.08804923, 0.09885919, 1.66975478, 0.00000000, 0.00000000],
    [-0.12478726, 0.02992622, 0.08503514, -0.18755229, 1.29309198, 0.00000000],
    [-0.15751112, 0.13663341, -0.20955068, 0.13856664, 0.18498855, 1.57178042],
]
MASK64 = (1 << 64) - 1


def splitmix64(z):
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    return (z ^ (z >> 31)) & MASK64


def box_muller(x):
    u1 = ((x >> 32) + 0.5) / 4294967296.0
    u2 = ((x & 0xFFFFFFFF) + 0.5) / 4294967296.0
    return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)


def seed_feat_weights(seed):
    seed_mix = splitmix64((seed + 0x9E3779B97F4A7C15) & MASK64)
    g = []
    for i in range(6):
        x = splitmix64(seed_mix ^ (((i + 1) * 0x517CC1B727220A95) & MASK64))
        g.append(box_muller(x))
    norm = math.sqrt(sum(v * v for v in g))
    u = [v / norm for v in g]
    w = [0.0] * 6
    for i in range(6):
        for j in range(6):
            w[j] += u[i] * FEAT_INV_L[i][j]
    return u, w


def parse_all():
    rows = []
    header_re = re.compile(r"^>>>\s+(.*)$")
    val_re = re.compile(
        r"width (\d+) chance (\d+) rows/lock ([0-9.]+) se ([0-9.]+) pieces/100 ([0-9.]+) se ([0-9.]+) resets (\d+) secs (\d+)"
    )
    for path in sorted(glob.glob("research/corr_noise/results/*.txt")):
        cur = None
        with open(path) as f:
            for line in f:
                line = line.strip()
                m = header_re.match(line)
                if m:
                    cur = m.group(1)
                    continue
                m = val_re.search(line)
                if m and cur is not None:
                    soft = 0.15 if "SOFT=0.15" in cur else 0.0
                    tokens = [t for t in cur.split() if not t.startswith("SOFT=")]
                    mode = tokens[0]
                    kv = {}
                    for t in tokens[1:]:
                        if "=" in t:
                            k, v = t.split("=", 1)
                            kv[k] = v
                    rows.append(
                        {
                            "file": path,
                            "soft": soft,
                            "mode": mode,
                            "sigma": float(kv.get("s", 0.0)),
                            "seed": int(kv.get("seed", 0)),
                            "w": int(m.group(1)),
                            "c": int(m.group(2)),
                            "rpl": float(m.group(3)),
                            "rpl_se": float(m.group(4)),
                            "p100": float(m.group(5)),
                            "p100_se": float(m.group(6)),
                            "resets": int(m.group(7)),
                            "secs": int(m.group(8)),
                        }
                    )
    return rows


def agg(entries):
    # Average pieces/100 across seeds; combine within-seed SE cleanly.
    n = len(entries)
    mean_p = sum(e["p100"] for e in entries) / n
    se_within = math.sqrt(sum(e["p100_se"] ** 2 for e in entries)) / n
    resets = sum(e["resets"] for e in entries)
    return mean_p, se_within, resets


def ratio_ci(a, sa, b, sb):
    # Ratio R = a / b with delta-method SE
    r = a / b
    se = abs(r) * math.sqrt((sa / a) ** 2 + (sb / b) ** 2)
    return r, se, r - 1.96 * se, r + 1.96 * se


def main():
    rows = parse_all()
    by_key = defaultdict(list)
    for r in rows:
        by_key[(r["soft"], r["mode"], r["sigma"], r["w"], r["c"])].append(r)

    print("=== 1. CORR_FEAT RANDOM DIRECTION WEIGHTS (per 1 unit raw feature at sigma=0.45) ===")
    for s in [1, 2, 3, 4]:
        u, w = seed_feat_weights(s)
        w45 = [0.45 * v for v in w]
        s_str = ", ".join(f"{name}={val:+.3f}" for name, val in zip(FEAT_NAMES, w45))
        print(f"  seed={s}: {s_str}")

    print("\n=== 2. PRIMARY TABLE (SOFT=0, sigma=0.45, GAME_SEED=20261225) ===")
    configs = [(16, 0), (64, 0), (256, 0), (256, 48)]
    base = {}
    for w, c in configs:
        p, se, res = agg(by_key[(0.0, "base", 0.0, w, c)])
        base[(w, c)] = (p, se)
        print(f"  base {w}:{c} -> {p:.2f} ± {se:.2f} (resets={res})")

    for mode in ["indep", "corr_local", "corr_feat"]:
        print(f"\n  Mode: {mode} (sigma=0.45)")
        ks = {}
        for w, c in configs:
            entries = by_key[(0.0, mode, 0.45, w, c)]
            p, se, res = agg(entries)
            bp, bse = base[(w, c)]
            d = p - bp
            dse = math.sqrt(se**2 + bse**2)
            k = d / (0.45**2)
            kse = dse / (0.45**2)
            ks[(w, c)] = (k, kse)
            print(f"    {w:3d}:{c:<2d} p100={p:7.2f}±{se:5.2f}  delta={d:+7.2f}±{dse:5.2f}  k={k:7.2f}±{kse:5.2f}  resets={res}")
        r, rse, lo, hi = ratio_ci(ks[(256, 48)][0], ks[(256, 48)][1], ks[(16, 0)][0], ks[(16, 0)][1])
        print(f"    --> R = k(256:48)/k(16:0) = {r:.3f} ± {rse:.3f}  95% CI [{lo:.3f}, {hi:.3f}]")
        r_beam, _, _, _ = ratio_ci(ks[(256, 0)][0], ks[(256, 0)][1], ks[(16, 0)][0], ks[(16, 0)][1])
        r_ch, _, _, _ = ratio_ci(ks[(256, 48)][0], ks[(256, 48)][1], ks[(256, 0)][0], ks[(256, 0)][1])
        print(f"    --> Beam-only k(256:0)/k(16:0) = {r_beam:.3f} | Chance-only k(256:48)/k(256:0) = {r_ch:.3f}")

    print("\n=== 3. CORR_FEAT PER-SEED BREAKDOWN (sigma=0.45) ===")
    for s in [1, 2, 3, 4]:
        parts = []
        k16 = k256_48 = None
        for w, c in configs:
            e = [x for x in by_key[(0.0, "corr_feat", 0.45, w, c)] if x["seed"] == s][0]
            bp, bse = base[(w, c)]
            d = e["p100"] - bp
            dse = math.sqrt(e["p100_se"] ** 2 + bse**2)
            k = d / (0.45**2)
            kse = dse / (0.45**2)
            if (w, c) == (16, 0):
                k16 = (k, kse)
            if (w, c) == (256, 48):
                k256_48 = (k, kse)
            parts.append(f"{w}:{c} p={e['p100']:.2f}(k={k:.1f},rst={e['resets']})")
        r, rse, lo, hi = ratio_ci(k256_48[0], k256_48[1], k16[0], k16[1])
        print(f"  seed={s}: " + " | ".join(parts) + f" || R={r:.3f} [{lo:.3f}, {hi:.3f}]")

    print("\n=== 4. SMOOTH SMALL-SIGMA REGIME (corr_feat sigma=0.15, 0 resets all 4 seeds) ===")
    ks15 = {}
    for w, c in [(16, 0), (256, 48)]:
        entries = by_key[(0.0, "corr_feat", 0.15, w, c)]
        p, se, res = agg(entries)
        bp, bse = base[(w, c)]
        d = p - bp
        dse = math.sqrt(se**2 + bse**2)
        k = d / (0.15**2)
        kse = dse / (0.15**2)
        ks15[(w, c)] = (k, kse)
        print(f"  corr_feat s=0.15 {w:3d}:{c:<2d} p100={p:.2f}±{se:.2f}  delta={d:+.2f}±{dse:.2f}  k={k:.1f}±{kse:.1f}  resets={res}")
    r, rse, lo, hi = ratio_ci(ks15[(256, 48)][0], ks15[(256, 48)][1], ks15[(16, 0)][0], ks15[(16, 0)][1])
    print(f"  --> R(corr_feat, s=0.15) = {r:.3f} ± {rse:.3f}  95% CI [{lo:.3f}, {hi:.3f}]")

    print("\n=== 5. SECONDARY CHECK A: sigma=0.30 at 16:0 ===")
    for mode in ["indep", "corr_local", "corr_feat"]:
        entries = by_key[(0.0, mode, 0.30, 16, 0)]
        p, se, res = agg(entries)
        bp, bse = base[(16, 0)]
        d = p - bp
        dse = math.sqrt(se**2 + bse**2)
        k = d / (0.30**2)
        kse = dse / (0.30**2)
        print(f"  {mode:10s} s=0.30 16:0 p100={p:.2f}±{se:.2f}  delta={d:+.2f}±{dse:.2f}  k={k:.1f}±{kse:.1f}  resets={res}")

    print("\n=== 6. SECONDARY CHECK B: SOFT=0.15 vs SOFT=0 at 64:0 (sigma=0.45) ===")
    b0, b0se = base[(64, 0)]
    bs, bsse, _ = agg(by_key[(0.15, "base", 0.0, 64, 0)])
    print(f"  base: SOFT=0 {b0:.2f}±{b0se:.2f} -> SOFT=0.15 {bs:.2f}±{bsse:.2f} (diff={bs-b0:+.2f})")
    for mode in ["indep", "corr_local", "corr_feat"]:
        p0, se0, _ = agg(by_key[(0.0, mode, 0.45, 64, 0)])
        ps, ses, _ = agg(by_key[(0.15, mode, 0.45, 64, 0)])
        d0 = p0 - b0
        ds = ps - bs
        print(f"  {mode:10s}: SOFT=0 delta={d0:+.2f} (k={d0/0.2025:.1f}) -> SOFT=0.15 delta={ds:+.2f} (k={ds/0.2025:.1f})  absorbed={(1 - ds/d0)*100:.1f}%")
    print("  corr_feat per-seed under SOFT=0.15:")
    for s in [1, 2, 3, 4]:
        e0 = [x for x in by_key[(0.0, "corr_feat", 0.45, 64, 0)] if x["seed"] == s][0]
        es = [x for x in by_key[(0.15, "corr_feat", 0.45, 64, 0)] if x["seed"] == s][0]
        d0 = e0["p100"] - b0
        ds = es["p100"] - bs
        print(f"    seed={s}: SOFT=0 delta={d0:+.2f} -> SOFT=0.15 delta={ds:+.2f}  absorbed={(1 - ds/d0)*100:.1f}%")


if __name__ == "__main__":
    main()

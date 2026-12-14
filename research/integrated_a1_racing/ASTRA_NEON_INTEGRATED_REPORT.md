# Astra + Neon Integrated Candidate Report: Single-Search `A1` Geometric Cache + Cost-Aware `Racing_CRN_M`

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b7696ab1fdfb134e9d421eb37961bf095b59`)
- **Upstream Components Integrated (Both Opt-In, Default Off, Original `L0_Formal` Untouched):**
  - **Astra `A1` (`7491f4f` / `5d80239`):** Single-search `LandingCache` (`Off | On | Verify`) ported verbatim to [`blockfish-engine/src/ai/fast/landing.rs`](../../blockfish-engine/src/ai/fast/landing.rs) (`12,604` boundary tests passed).
  - **Neon `Racing_CRN_M` (`c15894f`):** World-major adaptive PIMC racing (`w1=4, w2=8, m1=120, m2=60`) in [`blockfish-engine/src/ai/beam.rs`](../../blockfish-engine/src/ai/beam.rs).
  - **Sound `non-O` Upper-Bound Early Stop:** Mathematically sound necessary condition (`rem_g > max_non_o_digs(161 - pcs, hold, queue, bag_mask)`) in [`blockfish-engine/examples/wp_integrated_a1_racing.rs`](../../blockfish-engine/examples/wp_integrated_a1_racing.rs).
- **Frozen Model:** `models/spatial_bc4.txt` (SHA-256: `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`)
- **Source Kernel:** Jstris v3.3 uniform first-bag (`jstris_first_bag = false`, aligned with Astra `7491f4f`; note simulator PCG and separated garbage stream still differ from official client).
- **GitHub Actions Runs:**
  - **Run `49320529108`** (commit `90f4551`, 18 shards): 16-seed v3.3 full-100L 2×2 factorial (`64` games) + `4` live `LandingCache::Verify` games.
  - **Run `49324156403`** (commit `ffa6111`, 20 shards): 4-seed same-VM ABBA 2×2 timing (`16` attempts, zero cross-runner CPU heterogeneity) + `128` fresh unseen v3.3 legal `<= 161` attempts (`2026170001..=2026170128`).

---

## 1. Strict Turn-by-Turn Trajectory Identity & Legality (Run `49320529108`)

Every game hashes every single turn's `(turn, color_idx, norm_i, norm_j, rot, did_hold, rating, inputs)` into a 128-bit FNV-1a digest (`traj_hash128`). Summary statistics are never conflated with turn-by-turn trajectory identity.

| Comparison (`2026160001..=2026160016`, v3.3 uniform) | Exact 128-bit Turn-by-Turn Hash Match | Notes |
|---|---:|---|
| **`A1_R0 == A0_R0`** | **16 / 16 (100.0%)** | `2,963` consecutive turns, 0 diffs |
| **`A1_R1 == A0_R1`** | **16 / 16 (100.0%)** | `2,965` consecutive turns, 0 diffs |
| **Live `LandingCache::Verify`** (`A1V_R0 == A0_R0`, `A1V_R1 == A0_R1`) | **2 / 2 & 2 / 2 (100.0%)** | Every single placement list regenerated & asserted bit-identical |
| **`A1_R1 == A0_R0`** (Integrated vs Original `L0_Formal`) | **15 / 16 (93.75%)** | Only `seed = 2026160003` diverged (`185` vs `183` pcs); paired `dPcs = +0.12 ± 0.12` (`0W/15T/1L`) |

---

## 2. Full-100L 2×2 Factorial Results (`2026160001..=2026160016`, Run `49320529108`)

| Arm | Clear | Mean Pcs | Med / Min / Max | `<=175` | `<=161` | Full CPU (s) | Naive `n+r>161` CPU (s) | Sound `non-O` CPU (s) | Total Nodes (vs `A0_R0`) | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A0_R0` (`L0_Formal`) | 16/16 | 185.19 | 186.0 / 178 / 191 | 0 | 0 | 579.53 | 417.26 | 390.08 | 1.00× (`1.547B`) | 28.09 |
| `A1_R0` (A1 only) | 16/16 | 185.19 | 186.0 / 178 / 191 | 0 | 0 | 583.58* | 417.04* | 389.36* | 1.00× (`1.547B`) | 55.79 |
| `A0_R1` (Racing M only) | 16/16 | 185.31 | 186.0 / 178 / 191 | 0 | 0 | 299.24 | 197.56 | 185.27 | 1.93× (`0.801B`) | 28.41 |
| **`A1_R1` (Integrated)** | **16/16** | **185.31** | **186.0 / 178 / 191** | **0** | **0** | **274.21** | **180.44** | **168.87** | **1.93× (`0.801B`)** | **55.98** |

*\*Note on Cross-Runner Noise:* In Run `49320529108`, separate GitHub Actions shards landed on heterogeneous `ubuntu-latest` CPU models, masking `A1`'s ~5% effect on `R0` (`0.99×`) while inflating it on `R1` (`+8.4%`). Therefore, exact speedup composition was measured on **identical VMs in alternating ABBA order** in Run `49324156403` below.

---

## 3. Exact Same-VM ABBA 2×2 Speedup Composition (Run `49324156403`, Zero Cross-Runner Noise)

Each shard ran all 4 arms (`A0_R0`, `A1_R0`, `A0_R1`, `A1_R1`) sequentially on the **exact same runner VM and core** (`mode = attempt161`, `source = uniform`), alternating order (`A0→A1` vs `A1→A0`) across odd/even seeds (`2026160001..=2026160004`):

| Seed | `A0_R0` (s) | `A1_R0` (s) | `A1` on `R0` | `A0_R1` (s) | `A1_R1` (s) | `A1` on `R1` | `R1` Only | **Actual `A1+R1`** | Naive Product | Hash Identity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `2026160001` | 285.39 | 269.44 | `1.059×` | 109.70 | 107.27 | `1.023×` | `2.602×` | **`2.660×`** | `2.756×` | `A1=OK, R1=EQ` |
| `2026160002` | 317.04 | 302.13 | `1.049×` | 137.22 | 133.97 | `1.024×` | `2.310×` | **`2.367×`** | `2.425×` | `A1=OK, R1=EQ` |
| `2026160003` | 382.39 | 357.96 | `1.068×` | 151.55 | 146.43 | `1.035×` | `2.523×` | **`2.611×`** | `2.695×` | `A1=OK, R1=diff` |
| `2026160004` | 273.55 | 258.42 | `1.059×` | 109.33 | 106.78 | `1.024×` | `2.502×` | **`2.562×`** | `2.649×` | `A1=OK, R1=EQ` |
| **Aggregate** | **1258.38** | **1187.95** | **`1.059×` (`-5.60%`)** | **507.80** | **494.45** | **`1.027×` (`-2.63%`)** | **`2.478×`** | **`2.545×` (`-60.71%`)** | `2.625×` | **All 4/4 `A1` exact** |

**Key Composition Finding:** Combined `A1 + Racing_CRN_M` is **genuinely faster than either component alone on 4/4 seeds (`2.545×` actual)**, and is **sub-multiplicative** relative to the naive product (`2.625×`): `A1`'s marginal CPU reduction drops from `-5.60%` on `R0` to **`-2.63%`** on `R1` because `Racing_CRN_M` eliminates ~60% of `(root, world)` evaluations per search, reducing per-search cache reuse and amortizing the `8192`-slot table setup over fewer nodes. Additionally, the sound `non-O` upper bound saves another `~6.5%` CPU over naive `n + r > 161` (`124.1` vs `132.4` mean stop turns).

---

## 4. 128-Attempt v3.3 Legal `<= 161` Throughput & Left-Tail Measurement (Run `49324156403`)

Panel: `128` fresh unseen v3.3 uniform first-bag seeds (`2026170001..=2026170128`) under integrated `A1_R1` + sound `non-O` early stop:

- **Total Compute:** `5.16 CPU-hours` (`18,561.4s` Thread CPU, ~`6 min` wall time across 16 shards).
- **Mean CPU per Attempt:** **`145.01s`** (`med = 147.31s`, `min = 102.83s`, `max = 199.28s`) -> **`24.83 attempts / CPU-hour`** (vs `~9.75 attempts / CPU-hour` for `A0_R0` + sound `non-O`).
- **Peak RSS:** `50.16 MiB` (4 parallel threads).
- **Outcome:** **`0 / 128`** achieved `<= 161` (`128 / 128` mathematically `EXCLUDED_161` by the sound `non-O` upper bound; stop turn mean `123.2`, med `123.0`, max `145` with `84` lines cleared on `seed = 2026170094`).
- **Honest $p_{161}$ Estimate:** Point estimate remains **`UNKNOWN`** (`0/128`); 95% one-sided Clopper–Pearson upper bound is $p_{161} \le 2.31\%$ under v3.3 uniform first-bag.

---

## 5. Artifacts & Reproducibility

- Merged 2×2 v3.3 dataset & summary: [`a1_racing_2x2_16g_v33.csv`](a1_racing_2x2_16g_v33.csv), [`a1_racing_2x2_summary.txt`](a1_racing_2x2_summary.txt), [`analyze_2x2.py`](analyze_2x2.py)
- Same-VM ABBA dataset, 128-attempt dataset & summary: [`samevm_abba_2x2_4g.csv`](samevm_abba_2x2_4g.csv), [`hunt_128g_a1r1_v33.csv`](hunt_128g_a1r1_v33.csv), [`samevm_and_128hunt_summary.txt`](samevm_and_128hunt_summary.txt), [`analyze_samevm_and_hunt.py`](analyze_samevm_and_hunt.py)
- SHA-256 manifest: [`SHA256SUMS_INTEGRATED.txt`](SHA256SUMS_INTEGRATED.txt)

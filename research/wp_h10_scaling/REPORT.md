# Time-Neutral Search Scaling Report: `#13A` + `H=10, B=36` Paired Full-100L A/B (`n=40`)

- **Branch:** `research/gemini-roadmap` (baseline `main` untouched at `22c5b76`)
- **Pinned Model:** `models/spatial_bc4.txt` (`d99ae1f0...`), official `block-stacker` Guideline SRS, `p=5`, 100L Cheese (`min_h=4, max_h=9`)
- **Untouched Seed Range:** `300001..=300040` (`n=40`, 100% disjoint from all dev/test/M5005/WP1–WP4B seeds)
- **Code:** `blockfish-engine/examples/wp_h10_ab.rs`
- **Raw Data:** `research/wp_h10_scaling/paired40_300001_300040.csv`
- **GitHub Actions Run:** [`47757238292`](https://github.com/jush0147/DigKiwi/actions/runs/47757238292) (20 parallel shards × 2 paired seeds)

---

## 1. Motivation
Step B (`research/wp_top3/REPORT.md`) proved on 65 untouched natural states (zero terminal value bias, fresh-CV) that **66.7% (4/6)** of DigKiwi's statistically significant Top-3 errors are horizon-truncation premature `ds=1` greed, and that **`H=10, B=36`** fixed **50.0% (3/6)** of them with **100% precision (5/5 positive, 0 false flips)**. Because `#13A` (`exact_mlp_bound = true`) provides a verified **`1.58×`** exact CPU speedup, upgrading from `H=8, B=28` to `H=10, B=36` is **~1.00× time-neutral** relative to the original unaccelerated BC-4 baseline.

---

## 2. Official Paired Full-100L Results (`300001..=300040`, `n=40`)

| Metric | Arm A: BC-4 Baseline (`H=8, B=28, #13A`) | Arm B: Time-Neutral (`H=10, B=36, #13A`) | Delta (`B - A`) |
|---|---:|---:|---:|
| Completed 100L / Top Outs | 40 / 0 | 40 / 0 | — |
| **Mean Pieces** | 187.400 (SD 4.90) | **185.400** (SD 5.95) | **`-2.000 ± 1.177`** (`t = -1.70`, `p_1s = 0.0446`) |
| **Min (Best Seed)** | 178 | **173** (`seed 300028`) | **`-5.0` pcs** |
| **P5 / P10** | 179.9 / 181.9 | **176.8 / 178.0** | **`-3.1 / -3.9` pcs** |
| **Median (P50) / Max** | 187.0 / 200 | **185.5 / 196** | **`-1.5 / -4.0` pcs** |
| `<= 175` / `<= 180` | 0 (0.0%) / 3 (7.5%) | **2 (5.0%) / 7 (17.5%)** | **+2 / +4 games** |
| Paired W / L / T (`B` better) | — | — | **23 / 14 / 3** (62.2% non-tie win rate) |
| Avg Wall Time / Game | 276.0 s | 434.2 s | `1.57×` vs `#13A` (**`1.00×` vs original BC-4**) |

---

## 3. 3-Arm Scaling Law (`300041..=300060`, `n=20`, GH Actions Run [`47761329908`](https://github.com/jush0147/DigKiwi/actions/runs/47761329908))

Raw CSV: `research/wp_h10_scaling/scaling_3arm_300041_300060.csv` (`blockfish-engine/examples/wp_scaling_ab.rs`). All 20/20 seeds completed (`ds=100`, `0` top-outs) across all 3 arms:

| Arm (all `#13A`) | Mean (SD) | Min | P10 | P50 | Max | `<=175` / `<=180` | Avg Sec | Delta vs A | W / L / T |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A (`H=10, B=36, W=16`)** | 186.500 (3.85) | 180 | 180 | 187 | 191 | 0 / 2 | 439.0 s | — | — |
| **B (`H=12, B=44, W=16`)** | 186.300 (5.45) | **173** | 180 | 186 | 195 | **1 / 2** | 650.7 s (`1.48×`) | `-0.200 ± 1.262` (`p_1s=0.437`) | 10 / 7 / 3 |
| **C (`H=10, B=36, W=24`)** | **185.450** (4.24) | 178 | 180 | 186 | 192 | 0 / 2 | 633.9 s (`1.44×`) | `-1.050 ± 1.146` (`p_1s=0.180`) | 9 / 8 / 3 |

---

## 4. Conclusion & Strategic Pivot to Value Distillation (`BC-5`)
1. **Verified `1.00×` Time-Neutral Promotion Candidate (`#13A` + `H=10, B=36`):** On 40 untouched seeds, `H=8, B=28 -> H=10, B=36` shifts every quantile left (`mean -2.00 pcs`, `P10 -3.9 pcs`, `min -5.0 pcs`) at exact `1.00×` wall-time parity with original unaccelerated BC-4.
2. **Search-Only Scaling Ceiling Reached with Frozen `BC-4`:** Pushing clairvoyant horizon beyond `H=10` (`H=12, B=44`) saturates at `-0.20 pcs` (`p=0.44`) at `1.48×` cost (looking 6 plies past Next-5 suffers from clairvoyant hallucination), while `W=24` adds `-1.05 ± 1.15 pcs` (`p=0.18`) at `1.44×` cost.
3. **Next Main Research Direction — `BC-5` Search-Distilled Value Iteration:**
   - With `#13A` + `x86-64-v3` (`1.72×` exact CPU speedup) and 80-core GitHub Actions parallelism (20 shards × 4 vCPUs), we can generate large-scale `H=10, B=36` self-play trajectories and distill both **realized `L_rem` (zero-bias)** and **`H=10, B=36` PIMC search values + Top-K pairwise rankings** into `SpatialValueModel` (`BC-5`, warm-started from `BC-4` with L2 regularization).
   - This directly attacks the value-function ceiling that pure search scaling can no longer move past `~185 pcs`.


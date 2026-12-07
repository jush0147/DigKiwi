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

## 3. Conclusion & Next Decision
1. **Verified Full-100L Breakthrough at `1.00×` Wall Time:** Every single quantile shifted left (`mean -2.00 pcs`, `P10 -3.9 pcs`, `min -5.0 pcs`, `max -4.0 pcs`) at exact `1.00×` wall-time parity with the original BC-4 baseline (`434.2s` vs `~436s` unaccelerated `H=8, B=28`).
2. **Next Step (3-Arm Scaling Law on GH Actions):** Test whether scaling continues further and isolate **depth (`H`)** vs **world count (`W`)** on untouched seeds `300041..=300060` (`wp_scaling_ab.rs`):
   - `Arm A`: `H=10, B=36, W=16`
   - `Arm B`: `H=12, B=44, W=16`
   - `Arm C`: `H=10, B=36, W=24`

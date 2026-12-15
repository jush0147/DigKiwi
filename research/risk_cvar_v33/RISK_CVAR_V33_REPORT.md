# Neon Experiment Report: Risk-Preference / Lower-CVaR Sweep (`cvar_pct = +25, 0, -25, -50`) on `A1_R1` (v3.3 Uniform First-Bag)

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b7696ab1fdfb134e9d421eb37961bf095b59`)
- **Commit:** `a2e1c14` | **GitHub Actions Run:** `49542198435` (`16/16` shards succeeded, `128` complete 100L games)
- **Panel:** `32` fresh unseen v3.3 uniform first-bag seeds (`2026180001..=2026180032`, `jstris_first_bag = false`, `mode = full`)
- **Engine:** Integrated `A1_R1` (`LandingCache::On` + `Racing_CRN_M(4,8,120,60)` + frozen `models/spatial_bc4.txt`)

## 1. Hypothesis & Falsification Criterion

- **Hypothesis:** `L0_Formal`'s `cvar_pct = +25` (risk-averse) optimizes average pieces by penalizing worst-25% worlds, potentially suppressing high-variance lines that could produce deeper left-tail finishes (`<= 175`, `<= 170`, `<= 161`). Testing `cvar_pct in {+25, 0, -25, -50}` on full 100L runs directly measures the complete `(mean, std, p10, p05, min)` distribution.
- **Stop / Falsification Criterion:** Stop static `cvar_pct <= 0` if it shifts the distribution right (worse mean without statistically credible left-tail improvement toward `<= 161`).

## 2. Results (32 Paired Unseen v3.3 Seeds × 4 Arms = 128 Full 100L Games)

| Arm (`cvar_pct`) | Clear | Mean | Std | Med | p10 | p05 | Min | Max | `<=180` | `<=175` | `<=170` | `<=161` | Mean Full CPU (s) | Mean `non-O` CPU (s) | Top-5 Best |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`A1_R1_C25` (`+25`)** | 32/32 | **184.88** | 4.58 | **184.0** | 179 | 176 | 176 | 196 | **4** | 0 | 0 | 0 | 230.0 | 142.4 | `[176, 179, 179, 180, 181]` |
| `A1_R1_C0` (`0`) | 32/32 | 187.03 | 4.57 | 187.0 | 181 | 177 | 177 | 198 | 2 | 0 | 0 | 0 | 312.3 | 190.8 | `[177, 179, 181, 182, 182]` |
| `A1_R1_CM25` (`-25`) | 32/32 | 187.44 | 4.30 | 188.0 | 181 | 178 | 178 | 195 | 2 | 0 | 0 | 0 | 245.1 | 150.7 | `[178, 180, 181, 182, 182]` |
| `A1_R1_CM50` (`-50`) | 32/32 | 186.50 | 5.09 | 187.0 | **178** | **173** | **173** | 197 | 3 | **2** | 0 | 0 | 267.4 | 161.4 | `[173, 174, 178, 183, 183]` |

### Paired Differences vs `A1_R1_C25` (Negative = Fewer Pieces = Better)

- `A1_R1_C0` vs `C25`: **`+2.16 ± 1.14` pcs** (`10W / 3T / 19L`)
- `A1_R1_CM25` vs `C25`: **`+2.56 ± 0.86` pcs** (`8W / 3T / 21L`, paired $t = +2.98$)
- `A1_R1_CM50` vs `C25`: **`+1.62 ± 1.20` pcs** (`8W / 2T / 22L`)

## 3. Verdict & Stop Decision

- **Static `cvar_pct <= 0` is FALSIFIED and STOPPED:**
  1. `C0` and `CM25` strictly degrade both mean (`+2.16` to `+2.56` pcs) and left-tail quantiles (`p10`, `p05`, `min`, `<=180`), without increasing variance (`std` `4.57` / `4.30` vs `4.58`). In 100L Cheese Race, `CVaR = +25%` protects against brittle boards that trigger costly recovery spirals.
  2. `CM50` produced the two lowest single runs (`173`, `174`) and slightly higher sample `std` (`5.09` vs `4.58`, within `n=32` sampling noise), while losing on `22/32` seeds (`+1.62 ± 1.20` pcs). Even taking the point estimates at face value, `(mean - 161) / std` is `5.21σ` for `C25` vs `5.01σ` for `CM50` — both remain ~5 standard deviations above `161` (`0/32` hits, $p_{161}$ remains `UNKNOWN`).
  3. **Core Takeaway:** Re-aggregating the same frozen `BC-4` 16-world scores via static `cvar_pct <= 0` cannot bridge the ~24-piece gap between `~185` mean and `<= 161`. Retained baseline remains `A1_R1` with `cvar_pct = +25`.

## 4. Artifacts
- Raw 128-game dataset: [`cvar_sweep_32g_4arms_v33.csv`](cvar_sweep_32g_4arms_v33.csv)
- Analyzer & summary: [`analyze_cvar_sweep.py`](analyze_cvar_sweep.py), [`cvar_sweep_summary.txt`](cvar_sweep_summary.txt)
- SHA-256 manifest: [`SHA256SUMS_CVAR.txt`](SHA256SUMS_CVAR.txt)

# DigKiwi First-Principles Sub-160 Research Report

**Branch**: `research/first-principles-sub160` (branched from `origin/codex/windows-v2-wide-convert` `ff9b9571`)  
**Scope**: Strict Next-5, Pure CPU offline research on Jstris 100L Cheese Race (Neon V2 audited rules).

---

## Executive Summary

Starting from first principles—and relaxing the legacy 4 PPS hard constraint—we systematically mapped the search scaling laws, information-theoretic ceiling, value-function bottleneck, risk-sensitive control theory, non-omniscient Expectimax search, and finite-time renewal-optimal stopping economics of 100L Cheese Race.

### Key Findings

1. **Information-Gap Decomposition (Why All Next-5 Bots Cluster Around 184–185 Pieces)**:
   On 32 disjoint DEV seeds (`dev_32`), we decomposed the 16.7-piece gap between `wide_v2` (`185.25`) and a horizon-24 full-information oracle (`168.53`):
   - **Holes-only oracle** (Next-5 pieces, all 100 future garbage holes known): `182.84` (**−2.41** pieces)
   - **Pieces-only oracle** (16 future pieces known, visible holes only): `178.28` (**−6.97** pieces)
   - **Full oracle (`h=16, w=512`)**: `172.31` (**−12.94** pieces, including **−3.56** super-additive piece×hole synergy)
   - **Full oracle (`h=24, w=1024`)**: `168.53` (**−16.72** pieces)
   - **6-row cap overflows**: **0 / 1,000+ games** (`fb = 0` everywhere), ruling out cap truncation as a bottleneck.

2. **Systematic Falsification of 5 Search/Objective Hypotheses**:
   - **Deeper PIMC Horizon (`h=6 → 16`)**: Exhibits a sharp U-shaped curve. Pure `flux.txt` at `h=6` scores **198.84** (severe Goodhart exploitation), `h=9–10` is optimal (`184.16–184.62`), and `h=12..16` **degrades** (`184.78 → 185.88`) due to **PIMC omniscient strategy fusion**.
   - **More PIMC Worlds (`14 → 28`)**: Flat (`184.62 → 184.56`).
   - **Wider Beam (`256 → 512 → 1024`)**: Small gain (`184.81 → 184.45` on `dev_64` at 512) and plateaus by 1024 (`183.22` vs `183.06` on `dev_32`).
   - **True Cramér Risk-Sensitive Utility** ($\max_a \frac{1}{\theta}\log \mathbb{E}_w[e^{-\theta \cdot \text{cost}/1000}]$): Cleanly falsified on `dev_64` ($\theta = 0.5 \to 2.2$: mean degrades monotonically `185.38 → 187.78`, `≤175` drops `1 → 0`) because Cheese Race has asymmetric downside—high-variance moves clog holes far more often than they accelerate digs.
   - **1-Step Exact Next-5 Expectimax** (`expectimax_k3`, enumerating all $k \le 7$ exact bag reveals on close decisions): Only `−0.19` pieces (`184.62 ± 4.30` vs `184.81 ± 5.76` on `dev_64`) at `+67%` CPU.
   - **Linear FVI Value Upgrade (`FluxV2Eval`)**: A new 16KB L1-cache-resident 25-feature table trained via 4-round stable SGD FVI (V2 landings, official `JstrisRounded` holes, 7-bag mask, Row 1 + Row 3 + `h[2]` + parity) converged monotonically (`RMSE 823 → 671`) and beat `flux.txt` by **−2.53 pieces at `h=6`** (`198.84 → 196.31`), yet at `h=10` still converged near `184.38` (`b256`) / `183.50` (`b512`).
   - **Stratified Sampling Bias Found in `kite.rs`**: With `worlds = 12`, `i % m.count_ones()` gives a **2:1 sampling bias** against `J` and `L` pieces on every full-bag turn (`12 % 7 = 5`). Fixed via exact inverse-frequency weighting (`strat_fix`) + `worlds = 14`.

3. **Fresh Paired Blind Evaluation (`n = 256` OS-Random Seeds, `pace_v2` vs `wide_v2`)**:
   - `wide_v2`: `184.812 ± 5.291` (`P50=185`, `d159=85.15`, `≥90: 13`, `≤175: 11`, `cpu=7.62s/g`)
   - `pace_v2` (`strat_fix`, `worlds=14`, dynamic `1536/512` width boost on fast-tail pace, endgame `rem≤16` boost): `184.266 ± 4.959` (`P50=184`, `d159=85.43`, `≥90: 17`, `≤175: 11`, `cpu=12.63s/g`)
   - Paired difference: **−0.547 pieces** (`95% Boot CI [-1.215, +0.117]`, `t = -1.60`, W/T/L = `118/34/104`); `d159`: **+0.285** (`95% CI [-0.059, +0.629]`). Directionally positive, not yet statistically significant at `n=256`, and insufficient on its own to transform sub-160 probability.

4. **Largest Actionable Finite-Time Lever: Renewal-Optimal Early Restart (Dinkelbach DP)**:
   - Calibrated on the historical 5,000-game blind `wide_v2` dataset (`rate = 0.5354 digs/piece`, `var/piece = 0.0410` — **6× smaller** than i.i.d. Bernoulli due to negative autocorrelation).
   - **Out-of-sample validated on `blind_256`**:
     - On observable proxy `d159 ≥ 90`, the pre-frozen Renewal-Optimal boundary improved actual hits/hour by **1.22×–1.34× vs Full Play** and **1.21×–1.32× vs Gate** (`4.62–5.13` vs `3.49–4.12` hits/hr).
     - On the **sub-162 / sub-159 target**, average attempt duration dropped from **39.3s–47.3s (Gate)** to **9.4s–19.5s (Renewal Opt)** — a **2.42×–4.19× throughput increase**, yielding **1.55×–2.44×** expected sub-160 hits/hour vs Gate (**2.91×–5.42×** vs Full Play) at 62%–87% theoretical retention.
   - **Quantitative Reality Check**: At `mean = 184.8, SD = 5.0`, unconditional $P(\le 159) \approx 10^{-8}$. Renewal-optimal restart provides an immediate 2×–4× finite-time multiplier, but making sub-160 routinely achievable in finite real play requires breaking the ~184-piece mean wall (e.g., down to ≤178–180).

---

## 1. DEV Scaling & Diagnostic Results

All DEV experiments used `research/first_principles/dev/dev_64.txt` (64 OS-random seeds disjoint from all existing repo seeds and disjoint from `blind_256.txt`).

### 1.1 Information-Gap Decomposition & Horizon/Width/Worlds Sweep (`dev_32`)

| Config | Regime / Settings | Mean (± SD) | Best / Med / Max | `d159` | CPU (s/g) |
| :--- | :--- | ---: | :---: | ---: | ---: |
| `wide_v2_base` | Next-5 (`w=768, width=256, worlds=12, h=10`) | `185.25 ± 6.26` | `173 / 185 / 195` | 84.94 | 6.83 |
| `strat_fix` | Next-5 + exact inverse-freq bag weighting | `184.50 ± 4.52` | `174 / 185 / 194` | 85.12 | 6.87 |
| `h6_prefix_only` | Next-5 (`h=6, worlds=0`, pure `flux.txt`) | `198.84 ± 7.38` | `186 / 198 / 218` | 78.03 | 2.49 |
| `h7_exact_bag` | Next-5 (`h=7, worlds=7`) | `188.25 ± 4.62` | `178 / 189 / 197` | 83.00 | 3.11 |
| `h8_w14` | Next-5 (`h=8, worlds=14`) | `186.50 ± 4.93` | `175 / 186 / 198` | 84.19 | 5.08 |
| `h9_w14` | Next-5 (`h=9, worlds=14`) | `184.16 ± 5.50` | `171 / 184 / 197` | 85.34 | 6.47 |
| `h10_w14` | Next-5 (`h=10, worlds=14`) | `184.62 ± 4.64` | `177 / 185 / 194` | 85.22 | 7.59 |
| `h12_w14` | Next-5 (`h=12, worlds=14`) | `184.78 ± 4.53` | `176 / 185 / 194` | 85.00 | 10.13 |
| `h14_w14` | Next-5 (`h=14, worlds=14`) | `184.72 ± 4.50` | `175 / 184 / 193` | 84.81 | 13.08 |
| `h16_w14` | Next-5 (`h=16, worlds=14`) | `185.88 ± 5.07` | `177 / 185 / 197` | 84.72 | 15.81 |
| `h10_w28` | Next-5 (`h=10, worlds=28`) | `184.56 ± 5.09` | `174 / 185 / 194` | 85.00 | 12.76 |
| `h10_w14_b512` | Next-5 (`w=1536, width=512, worlds=14, h=10`) | `183.06 ± 4.26` | `174 / 184 / 190` | 85.94 | 14.96 |
| `flux_h10_b1024` | Next-5 (`w=3072, width=1024, worlds=14, h=10`) | `183.22 ± 4.57` | `173 / 184 / 194` | 85.69 | 35.74 |
| `fv2_h6` | Next-5 (`h=6, worlds=0`, new `FluxV2Eval`) | `196.31 ± 6.60` | `181 / 197 / 210` | 79.34 | 3.82 |
| `fv2_h10_w14` | Next-5 (`h=10, worlds=14`, new `FluxV2Eval`) | `184.38 ± 5.10` | `172 / 185 / 192` | 85.59 | 11.80 |
| `fv2_h10_w14_b512` | Next-5 (`w=1536, width=512`, `FluxV2Eval`) | `183.50 ± 5.75` | `173 / 183 / 195` | 85.69 | 22.60 |
| **`oracle_holes_only`** | **Diagnostic**: Next-5 pieces, ALL 100 holes | **`182.84 ± 5.57`** | `173 / 183 / 197` | 86.03 | 6.88 |
| **`oracle_pieces_only`** | **Diagnostic**: 16 pieces known, visible holes | **`178.28 ± 3.35`** | `170 / 178 / 184` | 88.06 | 12.95 |
| **`oracle_h16_w512`** | **Diagnostic**: Full oracle (`h=16, w=512`) | **`172.31 ± 3.89`** | `165 / 171 / 182` | 90.94 | 2.57 |
| **`oracle_h24_w1024`** | **Diagnostic**: Full oracle (`h=24, w=1024`) | **`168.53 ± 3.30`** | `162 / 168 / 175` | 93.03 | 7.72 |

### 1.2 Full 64-Seed DEV Validation (`dev_64`)

| Config | Mean (± SD) | Best / Med / Max | `≤175` | `d159` | CPU (s/g) |
| :--- | ---: | :---: | ---: | ---: | ---: |
| `wide_v2_64` | `184.81 ± 5.76` | `173 / 184 / 195` | 4 | 85.00 | 7.31 |
| `strat_w14_64` | `184.69 ± 4.25` | `174 / 185 / 194` | 2 | 85.16 | 8.05 |
| `h10_w14_b512_64` | `184.45 ± 5.08` | `174 / 185 / 199` | 2 | 85.31 | 16.26 |
| `pace_v2_64` | `184.45 ± 4.12` | `174 / 185 / 192` | 2 | 85.09 | 12.04 |
| `expectimax_k3_64` | `184.62 ± 4.30` | `175 / 184 / 196` | 1 | 85.08 | 12.18 |
| `cramer_t0.5` | `185.38 ± 4.94` | `174 / 185 / 196` | 1 | 84.58 | 8.44 |
| `cramer_t1.0` | `186.11 ± 4.99` | `176 / 186 / 197` | 0 | 84.19 | 8.41 |
| `cramer_t1.5` | `186.14 ± 4.86` | `178 / 185 / 200` | 0 | 84.38 | 8.17 |
| `cramer_t2.2` | `187.78 ± 5.76` | `176 / 188 / 201` | 0 | 83.77 | 8.23 |

---

## 2. Fresh Paired Blind Evaluation (`blind_256`, `n = 256`)

Seeds: `research/first_principles/blind/blind_256.txt` (256 fresh OS-random seeds, strictly disjoint from `dev_64.txt` and all historical repo seeds).  
Raw CSVs: `research/first_principles/blind/wide_v2_blind256.csv`, `pace_v2_blindA.csv`, `pace_v2_blindB.csv`.

| Policy | Mean (± SD) | P05 / P50 / P95 | Best / Max | `≤175` | `d159` (`≥90` / `≥92`) | CPU (s/g) |
| :--- | ---: | :---: | :---: | ---: | :---: | ---: |
| `wide_v2` | `184.812 ± 5.291` | `176 / 185 / 195` | `171 / 199` | 11 | `85.15` (`13 / 2`) | 7.62 |
| `pace_v2` | `184.266 ± 4.959` | `176 / 184 / 193` | `171 / 204` | 11 | `85.43` (`17 / 3`) | 12.63 |

- **Paired difference (`pace_v2 − wide_v2`)**: `−0.547` pieces (`95% Boot CI [-1.215, +0.117]`, `t = −1.60`, W/T/L = `118 / 34 / 104`).
- **Paired `d159` difference**: `+0.285` lines (`95% Boot CI [-0.059, +0.629]`).
- **McNemar exact p**: `≤175` `p = 1.000` (`9 vs 9`, `2` both); `d159 ≥ 90` `p = 0.503` (`12 vs 8`, `5` both).

---

## 3. Out-of-Sample Renewal-Optimal Early Restart Validation (`blind_256`, 3.70 PPS)

The stopping boundary was derived solely by Dinkelbach fixed-point iteration (`research/first_principles/renewal_dp.py`) on the historical 5,000-game `wide_v2` calibration (`P(2, 3, 4 digs per 6p) = (0.0394, 0.7086, 0.2520)`) and evaluated out-of-sample on `wide_v2_blind256.csv`:

### 3.1 Observable Proxy Target (`d159 ≥ 90`)

| `T_setup` | Policy | Hits Retained | Avg Pieces | Avg Time / Attempt | Hits / Hour | Gain vs Full / Gate |
| ---: | :--- | :---: | ---: | ---: | ---: | :---: |
| 2.0 s | Full Play / Gate | `13/13 (100%)` | 159.0 / 156.6 | 45.0s / 44.3s | 4.06 / 4.12 | baseline |
| 2.0 s | **Renewal Opt** | `7/13 (53.8%)` | **63.5** | **19.2s** | **5.13** | **1.26× / 1.24×** |
| 5.0 s | Full Play / Gate | `13/13 (100%)` | 159.0 / 156.6 | 48.0s / 47.3s | 3.81 / 3.86 | baseline |
| 5.0 s | **Renewal Opt** | `8/13 (61.5%)` | **70.8** | **24.1s** | **4.66** | **1.22× / 1.21×** |
| 10.0 s | Full Play / Gate | `13/13 (100%)` | 159.0 / 156.6 | 53.0s / 52.3s | 3.45 / 3.49 | baseline |
| 10.0 s | **Renewal Opt** | `11/13 (84.6%)` | **86.8** | **33.5s** | **4.62** | **1.34× / 1.32×** |

### 3.2 Sub-162 / Sub-159 Target Boundary Time Compression (`blind_256`)

| `T_setup` | Gate Avg Pieces / Time | Renewal Opt Avg Pieces / Time | Throughput vs Gate | DP Retention | Net Sub-162 Rate Gain vs Gate / Full |
| ---: | :---: | :---: | ---: | ---: | :---: |
| 2.0 s | `138.0p / 39.3s` | **`27.3p / 9.4s`** | **4.19×** | 61.9% | **2.44× / 5.42×** |
| 5.0 s | `138.0p / 42.3s` | **`35.2p / 14.5s`** | **2.92×** | 86.8% | **1.86× / 3.84×** |
| 10.0 s | `138.0p / 47.3s` | **`35.2p / 19.5s`** | **2.42×** | 86.8% | **1.55× / 2.91×** |

Example optimal restart boundary for `T_setup = 5.0s` (minimum digs required to continue):  
`p18: 10, p36: 21, p54: 31, p72: 42, p90: 53, p108: 64, p126: 76, p144: 88`.

---

## 4. Next-Step Research Recommendations

1. **Immediate Real-Play Deployment Gain (Low Risk, High ROI)**:
   - Integrate **Renewal-Optimal Early Restart** (calibrated to actual F4 restart latency `T_setup`) into the Windows challenge launcher, alongside the free **`strat_fix`** (exact inverse-frequency bag weighting + `worlds = 14`). This delivers a 1.6×–2.4× finite-time multiplier over Gate with zero loss of per-game quality.
2. **Breaking the ~184-Piece Mean Wall (Where Future Breakthroughs Must Come From)**:
   - Our experiments show that further tuning of 1-stage PIMC depth/width/worlds, linear TD tables, or Cramér risk-seeking on top of `flux.txt` has exhausted its upside (~0.5 pieces).
   - To close the remaining gap toward `oracle_holes_only` (`182.8`) and `oracle_pieces_only` (`178.3`), future work should pursue **nonlinear neural value + policy networks (quantized CPU NNUE / small spatial ResNet)** trained via **true Next-5 self-play RL (not omniscient PIMC targets)**—evaluating the network at the `depth = 6` exact Next-5 frontier (where zero strategy fusion exists) rather than relying on `h=10` omniscient rollouts.

---

## 5. Reproduction

```sh
cargo build --locked --release -p blockfish --features block-stacker,convert-study,zero-profile --example fp_probe --example train_rich
# Reproduce 256-seed paired blind evaluation
target/release/examples/fp_probe --seeds research/first_principles/blind/blind_256.txt --n 256 --threads 4 --label wide_v2_blind256 --csv research/first_principles/blind/wide_v2_blind256.csv
target/release/examples/fp_probe --seeds research/first_principles/blind/blind_256_a.txt --n 128 --threads 4 --label pace_v2_blindA --strat-fix --worlds 14 --horizon 10 --pace-boost --eg-rem 16 --eg-w 1536 --eg-width 512 --eg-horizon 14 --eg-worlds 28 --csv research/first_principles/blind/pace_v2_blindA.csv
target/release/examples/fp_probe --seeds research/first_principles/blind/blind_256_b.txt --n 128 --threads 4 --label pace_v2_blindB --strat-fix --worlds 14 --horizon 10 --pace-boost --eg-rem 16 --eg-w 1536 --eg-width 512 --eg-horizon 14 --eg-worlds 28 --csv research/first_principles/blind/pace_v2_blindB.csv
# Run paired statistical & Renewal-Optimal Early Restart analysis
python3 research/first_principles/renewal_dp.py
python3 research/first_principles/analyze_blind256.py
```

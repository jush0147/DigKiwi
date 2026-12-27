# Search-Tree Meta-Feature De-Clairvoyance Audit (`search-meta-declairvoyance`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/search-meta-declairvoyance`
- **Base commit**: `f0aeb7da79b5af30c3583c7c7f73c47599aa45be` (`origin/main`, includes #233 `eg_w48_h12`)
- **Verdict**: **Negative / No-Go** — 48-world search-tree distribution meta-features (`prefix_bonus`, `clair_uplift`, `beat_rate`, `zero_rate`, credit quantiles) carry **zero OOF de-clairvoyance signal** (`r = +0.0373`, `-0.0010` rows/close-dec). Only compact **root move geometry** (`d_dug`, `d_cap_high`, `d_refills`, `d_hole0_cov`) shows a statistically nonzero signal (`r = +0.1945`, `+0.0038 [+0.0004, +0.0070]` rows/close-dec ≈ `~0.27` pieces/100L), which is below the practical 100L blind-test Go bar and consistent with Opus #219's `~0.2`-piece estimate for the dig-now / unseen-hole bias.

---

## 1. Hypothesis & Falsification Criteria

After #230 (0-step), #177/#180 (1-step), #234 (8-step weak rollout, `N=148` null), and #244 (2–3 step `V2-Lite`, 5F-OOF negative) closed all four online search-side de-clairvoyance regimes under 4-PPS pure CPU, one remaining zero-cost (`< 10 μs`) online hypothesis was untested:

> **Hypothesis**: `wide_v2_48_net` already computes 48 full clairvoyant worlds per move. Differences between the rank-0 and rank-1 root moves across those 48 worlds — specifically credit distribution quantiles (`p25/p50/p75`, `std`, `zero_rate`, `win_rate`, `beat_rate_1_over_0`, `tie_rate`), prefix vs. clairvoyant uplift (`d_prefix_bonus`, `d_clair_uplift`), and immediate root move geometry (`d_dug`, `d_refills`, `d_cap_cells`, `d_cap_high`, `d_hole0_cov`, `d_holes_cov4`, `unseen_x_ddug`) — might predict when `wide_v2_48_net`'s clairvoyant ranking disagrees with a strong strictly non-clairvoyant future-value oracle.

**Pre-registered Go / No-Go Criteria**:
- **Evaluation**: 10-fold Leave-One-Game-Out (GroupKFold by game seed) OOF on `N = 400` real mid-game close decisions (`rem > 18`, `gap < 150` milli-rows) across 10 independent games, with 4,000-draw game-level cluster bootstrap 95% CI.
- **Go bar** to proceed to a frozen 48-game 100L blind benchmark: OOF net flip gain clearly positive with lower 95% CI > 0 **and** implied 100L savings ≥ `0.5` pieces (≥ `+0.007` rows/close-dec at ~40 close decisions/game).

---

## 2. Dataset & Eval Oracle

- **Collector**: `blockfish-engine/examples/meta_collect.rs`
- **Data**: `research/search_meta/meta_400.jsonl` (`N = 400` close decisions across **10 independent games**, `rem > 18`, `gap_milli < 150`).
- **Eval Oracle (strictly non-clairvoyant)**: `V2L_w8_b64_h8_f16` (`blockfish-engine/src/ai/flux/v2lite.rs`) rolled out for `T = 6` steps + Next-5-aware 4-ply settlement (`settle_known4_milli`), averaged over `K = 24` stratified Common Random Numbers (CRN) futures per candidate move (`400 × 2 × 24 = 19,200` trajectories, **`0` overflows**).
- **Target**: `oracle_dv = m1 - m0` (rows; positive means rank-1 move beats `wide_v2_48_net`'s rank-0 choice).
  - Distribution: `mean = -0.0172`, `sd = 0.1584`, `81` positive (`20.2%`, mean `+0.1760`), `184` exact ties (`46.0%`), `135` negative (`33.8%`, mean `-0.1566`).
  - **Oracle ceiling** (flip iff `oracle_dv > 0`): **`+0.0356` rows/close-dec**.
  - Auxiliary bias target: `bias = oracle_dv + gap_milli / 1000` (signed discrepancy between non-clairvoyant oracle and `wide_v2_48_net`'s score gap).

---

## 3. Univariate Correlations (`N = 400`)

Reproduced via `python3 research/search_meta/analyze.py`:

| Feature | Category | `r(oracle_dv)` | `t(oracle_dv)` | `r(bias)` | `t(bias)` |
|---|---:|---:|---:|---:|---:|
| `d_dug` | Root geometry | **-0.1595** | **-3.22** | **-0.1753** | **-3.55** |
| `d_cap_high` | Root geometry | **+0.1500** | **+3.03** | **+0.1594** | **+3.22** |
| `d_refills` | Root geometry | **+0.1375** | **+2.77** | **+0.1493** | **+3.01** |
| `beat_rate_1_over_0` | 48-world tree | -0.1088 | -2.18 | -0.0481 | -0.96 |
| `d_hole0_cov` | Root geometry | -0.1081 | -2.17 | -0.0974 | -1.95 |
| `gap_milli` | Search score | -0.1053 | -2.11 | +0.1867 | +3.79 |
| `tie_rate` | 48-world tree | +0.1043 | +2.09 | -0.0463 | -0.93 |
| `d_zero_rate` | 48-world tree | -0.0892 | -1.79 | -0.0375 | -0.75 |
| `d_holes_cov4` | Root geometry | -0.0811 | -1.62 | -0.0590 | -1.18 |
| `d_mean_credit` | 48-world tree | +0.0745 | +1.49 | -0.1790 | -3.63 |
| `d_std_credit` | 48-world tree | -0.0734 | -1.47 | +0.1013 | +2.03 |
| `d_win_rate` | 48-world tree | +0.0570 | +1.14 | -0.1365 | -2.75 |
| `d_p75_credit` | 48-world tree | +0.0548 | +1.09 | +0.0060 | +0.12 |
| `d_prefix_bonus` | 48-world tree | +0.0512 | +1.02 | +0.0027 | +0.05 |
| `unseen_x_ddug` | Root geometry | -0.0504 | -1.01 | -0.0425 | -0.85 |
| `d_cap_cells` | Root geometry | +0.0479 | +0.96 | +0.0614 | +1.23 |
| `d_p50_credit` | 48-world tree | +0.0291 | +0.58 | -0.0966 | -1.94 |
| `d_p25_credit` | 48-world tree | +0.0262 | +0.52 | -0.1734 | -3.51 |
| `d_clair_uplift` | 48-world tree | -0.0255 | -0.51 | -0.0493 | -0.98 |
| `n_close_roots` | 48-world tree | +0.0214 | +0.43 | -0.0020 | -0.04 |
| `bag_cnt` | Board state | -0.0195 | -0.39 | +0.0184 | +0.37 |
| `g_vis` | Board state | +0.0138 | +0.27 | +0.0303 | +0.60 |

**Key univariate observations**:
1. The core hypothesized search-tree clairvoyance diagnostics — `d_clair_uplift` (`r = -0.0255`), `d_prefix_bonus` (`r = +0.0512`), `d_p25/p50/p75_credit` (`|r| <= 0.055`) — have **virtually zero correlation** with `oracle_dv`.
2. The only `|t| > 2.5` univariate signals are immediate **root geometry** features: `d_dug` (`t = -3.22`), `d_cap_high` (`t = +3.03`), and `d_refills` (`t = +2.77`). Their signs indicate that on close decisions, `wide_v2_48_net` slightly overvalues immediate digging (`d_dug < 0` favors rank-1) and undervalues keeping a clean / low-cap board — directly corroborating Opus #219's finding on unseen-hole / dig-now bias.

---

## 4. 10-Fold Leave-One-Game-Out (GroupKFold) OOF Results

All models evaluated strictly out-of-fold by game seed (`10` folds), with 4,000-draw game-level cluster bootstrap 95% CI on flip gain (`oracle_dv` when `pred > 0`, else `0`):

| Model | Features | OOF `r` (`t`) | OOF `R²` | Flips (`win%`) | OOF Gain (rows/close-dec) | 95% Cluster CI |
|---|---:|---:|---:|---:|---:|---:|
| All 22 Ridge (`λ=10`) | 22 | +0.1334 (+2.69) | -0.0053 | 134 (17.2%) | -0.0031 | `[-0.0058, -0.0003]` |
| All 22 Ridge (`λ=100`) | 22 | +0.1160 (+2.33) | +0.0013 | 123 (13.8%) | -0.0033 | `[-0.0071, +0.0009]` |
| All 22 Ridge (`λ=500`) | 22 | +0.1167 (+2.34) | +0.0126 | 89 (10.1%) | -0.0006 | `[-0.0027, +0.0016]` |
| All 22 Ridge (`λ=1500`) | 22 | +0.1161 (+2.33) | +0.0128 | 55 (7.3%) | -0.0000 | `[-0.0004, +0.0003]` |
| All 22 GBDT-Stumps (`30r, lr=0.05`) | 22 | +0.0990 (+1.98) | +0.0098 | 64 (7.8%) | -0.0029 | `[-0.0050, -0.0011]` |
| Search-tree 13f Ridge (`λ=300`) | 13 | +0.0121 (+0.24) | -0.0121 | 99 (5.1%) | -0.0016 | `[-0.0040, +0.0005]` |
| Search-tree core 5f Ridge (`λ=100`) | 5 | +0.0373 (+0.74) | -0.0079 | 130 (6.9%) | -0.0010 | `[-0.0026, +0.0005]` |
| **Geometry-only 6f Ridge (`λ=100`)** | **6** | **+0.1945 (+3.96)** | **+0.0378** | **106 (16.0%)** | **+0.0038** | **`[+0.0004, +0.0070]`** |
| Dig+Refill+Unseen 4f Ridge (`λ=100`) | 4 | +0.1682 (+3.40) | +0.0282 | 94 (11.7%) | +0.0028 | `[+0.0007, +0.0053]` |

*(Note: `46.0%` of close decisions are exact `oracle_dv == 0` ties under CRN, so `win%` counts strictly positive `oracle_dv > 0` flips out of all flips including ties.)*

Threshold sweep on the best model (`Geometry-only 6f Ridge`, `λ=100`) confirms there is no hidden high-confidence tail:
- `thr > 0.00`: `106` flips, `+0.0038 [+0.0004, +0.0070]`
- `thr > 0.01`: `79` flips, `+0.0017 [-0.0014, +0.0052]`
- `thr > 0.02`: `43` flips, `-0.0000 [-0.0021, +0.0018]`
- `thr > 0.03`: `16` flips, `+0.0008 [-0.0000, +0.0021]`

---

## 5. Decision & Synthesis

- **No-Go for 100L blind benchmark**:
  1. Pure 48-world search-tree distribution features contain **zero OOF signal** (`r = +0.012..+0.037`, net gain `-0.0016..-0.0010` rows/close-dec).
  2. The only statistically real zero-cost signal (`Geometry-only 6f Ridge`: `+0.0038 [+0.0004, +0.0070]` rows/close-dec) translates to roughly `40 close-dec/game × 0.0038 ≈ 0.15` rows ≈ **`~0.27` pieces per 100L game** — well below the practical 100L significance bar (where 48-game SE is `~0.5–0.8` pieces) and directly matching Opus #219's independent `~0.2`-piece estimate for the dig-now bias.
- **Complete closure of online search-side de-clairvoyance under 4-PPS**:
  Combined with #230 (0-step), #177/#180 (1-step), #234 (8-step weak rollout), and #244 (2–3 step `V2-Lite`), this experiment closes the final zero-cost search-meta avenue. Improving beyond `wide_v2_48_net` under strict Next-5 + 4-PPS requires **offline value-function / leaf-evaluator improvement** (changing what each world evaluates rather than post-hoc reranking the 48 worlds) or **relaxing 4-PPS** in slow/record-pace modes.

---

## 6. Reproducibility

```bash
# Re-run LOGO OOF analysis from committed dataset (pure Python 3 stdlib)
python3 research/search_meta/analyze.py

# Re-collect dataset from scratch (takes ~8 min on 4-core CPU)
cargo run --release --manifest-path blockfish-engine/Cargo.toml \
  --features "convert-study block-stacker" \
  --example meta_collect -- --games 10 --max-per-game 40 --out research/search_meta/meta_400.jsonl
```

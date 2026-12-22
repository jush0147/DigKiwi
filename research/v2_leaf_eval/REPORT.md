# `V2Eval-35`: L1-Resident Residual Leaf Evaluator for `wide_v2` (Offline 4.7× MC $R^2$ Gain, `N = 256` Paired Blind Inconclusive `Δ = -0.602 [-1.371, +0.152]`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/v2-leaf-eval`
- **Base `main` commit**: `ed5727dd34036ffb821d1933beaf31c896c5fd45`
- **Freeze commit**: `3cd8c44db3671bd2810e0c86383bb73f215f4df9`
- **Blind seeds commit**: `ba75dd97d9d96414eec080eaf379e3f867f08112`
- **Open `critical:correctness` alerts (start / pre-freeze / publish)**: 0 / 0 / 0

## 1. Research Question & Motivation
Production `wide_v2` (`blockfish-engine/src/ai/flux/kite.rs`) evaluates every beam node with `models/flux.txt` (a 4,096-entry `i16` linear table originally trained on sonic-drop `Flux`). Opus #96 showed `wide_v2` is not at ceiling (`+2.78%` single-step headroom on 1,600 boards), and Opus #97 showed direct `flux.txt` evaluation explains only 16% of reveal luck.

Auditing `blockfish-engine/src/ai/flux.rs:features()` revealed concrete structural blind spots:
1. No vertical cover profile over `h[0..3]` in rows `3..5` (only raw `count_ones` above row 2).
2. `r0` exact 10-bit lookup (`2144 + (a & ROW)`) ignores where `h[0]` is located, and `pat` only sees a 3-column window.
3. No `h[0]`–`h[1]` relative distance/alignment, no `hand × h[1]` synergy, and no `r0` gap-run / odd-run parity features.

**Question**: Can an L1-cache-resident (`8,192 × i16 = 16 KB`) regularized residual evaluator (`V2Eval`) trained directly on `wide_v2` + `kite` 100L trajectories improve offline TD-16 / MC prediction accuracy **and** strictly reduce closed-loop 100L average pieces of `wide_v2` under strict Next-5 and pure CPU (4 PPS)?

## 2. Offline Training & Validation (`511` `kite` + `160` `wide_v2` Games)
We collected `107,145` steady-state midgame rows (`rem >= 16, g >= 3`) across `511` `kite` games (`seeds 20001..=20512`, `81,675` rows) and `160` `wide_v2` games (`seeds 10001..=10160`, `25,470` rows), holding out `32` unseen `wide_v2` games (`seeds 10129..=10160`, `5,088` rows) as validation.

Using exact Conjugate Gradient Sparse Ridge regression (`blockfish-engine/examples/train_v2_eval.rs`) on centered TD-16 residual targets (`y = 1000 * (mean_dig16 - dig16) + pred16 - stock_pred`, weighting `wide_v2` rows 3× vs `kite` 1×):

| Model | Features | Val TD-16 RMSE | Val TD-16 $R^2$ | Val MC Rem-Locks $R^2$ (`corr²`) |
|---|---|---:|---:|---:|
| Stock `flux.txt` | 4,096 orig | `1417.63` | `-0.13941` | `0.00797` |
| Retuned `orig-only` (`λ=100`) | `[0..4096)` | `1253.20` | `+0.10957` | `0.03785` |
| `extra-only` (`λ=300`) | `[4096..8192)` | `1262.62` | `+0.09614` | `0.03427` |
| **`V2Eval` full (`λ=300`)** | **`[0..8192)`** | **`1248.32`** | **`+0.11650`** | **`0.03772` (4.7×)** |

## 3. Closed-Loop Dev Diagnostics (`N = 32` / `N = 64`, Fixed Seeds `1..=64`)
Plugging the trained residual directly into `wide_v2` revealed a sharp U-curve in blend scale `scale_pct`:

| Dev Arm (`seeds 1..=32`) | Mean Pieces | Δ vs `stock` | W/T/L | Notes |
|---|---:|---:|---:|---|
| `stock` (`wide_v2`) | `184.938` | `0.000` | - | Baseline |
| `orig_100` (orig-only 100%) | `191.219` | `+6.281 ± 2.741` | `7/2/23` | Severe dynamic-range shrinkage |
| `full_100` (full 100%) | `187.594` | `+2.656 ± 2.435` | `11/2/19` | New features recover `-3.63` pcs vs `orig_100`, still overshrunk |
| `full_50` (full 50%) | `183.406` | `-1.531 ± 2.058` | `19/2/11` | Improved |
| **`full_35` (full 35%)** | **`182.906`** | **`-2.031 ± 2.080`** | **`19/1/12`** | Best on `1..=32` |
| `full_20` (full 20%) | `184.781` | `-0.156 ± 2.075` | `13/3/16` | Under-weighted |
| `extra_50` (extra-only 50%) | `183.812` | `-1.125 ± 2.568` | `14/1/17` | Extra features alone help |

On a second independent dev half (`seeds 33..=64`), `full_35` replicated directionally (`184.094` vs `184.656`, `Δ = -0.562`, `16/5/11`; combined `N = 64` dev: `183.500` vs `184.797`, `Δ = -1.297`, `35/6/23`). Gating `V2Eval` strictly to its training domain (`rem > 12`, using exact stock `flux.txt` in the `rem <= 12` `w=1152, worlds=28` endgame) also eliminated `>250 ms` endgame latency spikes.

## 4. Formal Pre-Registered Paired Blind Evaluation (`N = 256` OS-Random Seeds)
Code, weights (`research/v2_leaf_eval/v2_eval_full.txt`), and plan (`BLIND_PLAN.md`) were frozen at `3cd8c44d` before drawing 256 unique OS-random `u64` seeds (`ba75dd97`, 0 overlap with all train/dev seeds). Both arms played all 256 seeds in Latin-square rotated order (`idx % 2`) under official Jstris 100L rules (9/3, Jstris rounded holes, 7-bag with first-bag SZ/ZS rejection, SRS+180°, strict Next-5, pure CPU).

### Overall Results (`512` Full Games, `0` Topouts, `0` Timeouts)

| Metric | `stock` (`wide_v2`) | `v2eval_35` (`rem > 12`) | Paired Diff (`v2 - stock`) |
|---|---:|---:|---:|
| Finishes | `256 / 256` | `256 / 256` | `0` |
| **Mean Pieces** | `184.7109` (`SD 4.902`) | `184.1094` (`SD 5.096`) | **`-0.6016`** (`SE 0.3946`) |
| **95% Bootstrap CI** | — | — | **`[-1.3711, +0.1523]`** |
| **t-stat / p-value** | — | — | `t = -1.524`, `p_one = 0.0637`, `p_two = 0.1274` |
| **Win / Tie / Loss** | — | — | `116 / 32 / 108` |
| Min / P10 / Median / P90 / Max | `170 / 179 / 185 / 191 / 198` | `168 / 178 / 184 / 191 / 200` | `-2 / -1 / -1 / 0 / +2` |
| Low-tail `≤ 170` / `≤ 175` / `≤ 180` | `1 / 10 / 49` | `3 / 9 / 61` | `+2 / -1 / +12` |
| Mean Lock CPU (`ms/lock`) | `43.736 ms` | `74.849 ms` | `+31.113 ms` (`+71.1%`) |
| Mean Game P99 / Global Max (`ms`) | `122.83 / 215.55 ms` | `132.77 / 223.34 ms` | `+9.94 / +7.79 ms` |
| Locks `> 250 ms` (4 PPS budget) | `0 / 47,286` | `0 / 47,132` | `0` |

### Per-Shard Breakdown (64 Seeds Each)
- Shard 0 (`0..64`): `stock = 184.547`, `v2eval_35 = 185.109` (`Δ = +0.562 ± 1.510`, `26/6/32`)
- Shard 1 (`64..128`): `stock = 184.422`, `v2eval_35 = 183.531` (`Δ = -0.891 ± 1.389`, `30/8/26`)
- Shard 2 (`128..192`): `stock = 185.562`, `v2eval_35 = 183.500` (`Δ = -2.062 ± 1.793`, `33/11/20`)
- Shard 3 (`192..256`): `stock = 184.312`, `v2eval_35 = 184.297` (`Δ = -0.016 ± 1.421`, `27/7/30`)

## 5. Verdict & Key Scientific Takeaways
1. **Pre-registered verdict: Inconclusive (not statistically proven at `N = 256`)**. Although `v2eval_35` achieved a favorable point estimate (`-0.602` pieces, `184.109` vs `184.711`, `min = 168`, `≤ 180` up from `49` to `61`, `0 / 47,132` locks over `250 ms`), the 95% paired bootstrap CI `[-1.3711, +0.1523]` crosses zero (`p_two = 0.1274`), failing the pre-registered criterion (`CI upper < 0.0`).
2. **Offline value-regression gain does not translate 1-to-1 into closed-loop beam-search gain**: Cutting TD-16 RMSE from `1417.6` to `1248.3` and raising MC remaining-locks $R^2$ by **4.7×** (`0.0080 -> 0.0377`) produced severe dynamic-range shrinkage at `100%` weight (`orig_100: +6.28`, `full_100: +2.66` on dev) and only a modest, unproven `-0.60` piece shift at `35%` weight while adding `+31.1 ms/lock` CPU.
3. **Why & Next Direction**: On-policy MSE regression shrinks extreme penalties toward the mean, which a `width = 256/768` beam search immediately exploits on off-policy messy boards. Together with Opus #90 (negative TDLeaf 30-weight table) and #97 (50% luck explanation), this suggests that breaking through `185` pieces by `2+` pieces likely requires **search-aware pairwise/ranking or TDLeaf training on actual beam leaves** with a compact neural/nonlinear evaluator (and/or distilling strong multi-step rollout rankings) rather than on-policy linear MSE regression.

## 6. Reproduction
```bash
git checkout research/neon/v2-leaf-eval
cd blockfish-engine
cargo build --release --features v2-eval-study --example blind_v2_eval
../target/release/examples/blind_v2_eval \
  --seeds-file ../research/v2_leaf_eval/blind_seeds_256.txt \
  --weights ../research/v2_leaf_eval/v2_eval_full.txt \
  --start 0 --count 256 --threads 4 --out /tmp/repro_blind_256.csv
python3 ../research/v2_leaf_eval/analyze_v2_eval.py
```

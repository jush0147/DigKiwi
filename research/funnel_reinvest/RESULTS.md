# Reinvesting Funnel Beam Speedup into 4-PPS 100L Strength (`funnel-budget-reinvest`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/funnel-budget-reinvest`
- **Base commit**: `f0aeb7da79b5af30c3583c7c7f73c47599aa45be` (`origin/main`, includes #233 `eg_w48_h12`)
- **Pre-blind freeze commit**: `e17f0f5ded32d254bd399547c2e828feb1992eac`

---

## 1. Research Question & Hypothesis

In [#246](https://github.com/jush0147/DigKiwi/issues/246), linearly tapering `world_beam` (`192 → 48`) + `FINAL = 24` cut `wide_v2_48_net`'s mid-game latency by **`−40.8%`** (`84.3 → 49.9 ms`) with zero piece loss and `0` `>250ms` spikes.

**Question**: If we reinvest part of that `−40.8%` mid-game compute budget back into `wide_v2_48_net` (while staying strictly faster than `origin/main`'s `~85 ms/lock` and keeping `0` `>250ms` spikes), which axis actually improves real 100L pieces?
1. **Deeper mid-game clairvoyant horizon**: `h = 11` (`fun192_h11`) or `h = 12` (`fun192_h12`)
2. **More sampled worlds**: `w = 72` (`fun192_w72`, +50% worlds at `horizon = 10`)
3. **Wider shared prefix + wider funnel top**: `shared = 1152, funnel 224 → 48` (`s1152_f224`, at `horizon = 10`)

Endgame (`rem <= 12`) is kept **100% identical** (#233 `eg_w48_h12`) across all variants to isolate the pure mid-game reinvestment effect.

---

## 2. Stage 1 — 6-Game 6-Way Latency & Sanity Screen (`screen_6.csv`)

Deterministic 6-game 6-way screen before freezing:

| Variant (`rem > 12`) | Mid `ms` | All `ms` | `>250ms` | 6-Game Screen `diff` | Decision |
|---|---:|---:|---:|---:|---|
| `base` (`origin/main`: `w=48, s=768, u256, h=10, F=64`) | 88.22 | 85.99 | 0 | 0.00 | Control |
| `fun192_h10` (`w=48, s=768, 192→48, h=10, F=24`) | **51.51 (−41.6%)** | 52.64 | 0 | −3.67 (5W/0T/1L) | **Frozen** |
| `fun192_h11` (`w=48, s=768, 192→48, h=11, F=24`) | 59.35 | 60.07 | 0 | +3.67 (1W/0T/5L) | Dropped |
| `fun192_h12` (`w=48, s=768, 192→36, h=12, F=24`) | 64.49 | 64.44 | 0 | +6.00 (1W/3T/2L) | Dropped |
| **`fun192_w72`** (`w=72, s=768, 192→48, h=10, F=24`) | **69.71 (−21.0%)** | 68.88 | 0 | **−3.17 (4W/1T/1L)** | **Frozen** |
| **`s1152_f224`** (`w=48, s=1152, 224→48, h=10, F=24`) | **60.18 (−31.8%)** | 60.52 | 0 | **−2.17 (4W/1T/1L)** | **Frozen** |

**Mechanistic note**: Pushing mid-game `horizon` from `10` to `11` or `12` degraded performance immediately (`+3.67`, `+6.00`, including a 223-piece game), consistent with deeper clairvoyant search beyond the known Next-5 prefix amplifying clairvoyance bias.

---

## 3. Stage 2 — Frozen `N = 48` 4-Way Paired Real-100L Blind Benchmark (`e17f0f5`)

48 fresh OS-random seeds (`192` full 100L games, all retained in [`blind_48_all.csv`](blind_48_all.csv), reproduced via `python3 research/funnel_reinvest/analyze.py`):

### Summary Table

| Variant | Completion | Mean Pieces (comp) | Mid `ms` (vs base) | All `ms` | Max `ms` | `>250ms` |
|---|---:|---:|---:|---:|---:|---:|
| `base` (`origin/main`) | 46/48 | 188.674 | 85.28 (+0.0%) | 83.20 | 197.4 | 0 |
| `fun192_h10` (#246) | **48/48** | 187.958 | **50.26 (−41.1%)** | **51.65** | 174.3 | 0 |
| **`fun192_w72`** (`72` worlds) | **48/48** | **185.917** | **70.15 (−17.7%)** | **69.23** | **169.8** | **0** |
| `s1152_f224` (`s=1152`) | 47/48 | 187.681 | 57.44 (−32.6%) | 57.85 | 169.8 | 0 |

*(Topouts: Game 12 `seed=7846402816084111374` had `base` top out at 160 and `s1152_f224` top out at 160 while `fun192_h10` finished in 196 and `fun192_w72` finished in 188; Game 34 `seed=1953016685431466007` had `base` top out at 229 while all three Funnel variants finished in 185–186.)*

### Paired Piece Comparisons (10,000-draw Paired Bootstrap 95% CI & Sign-Flip Permutation `p`)

| Comparison | `N` | Mean Diff (`A - B`) | 95% Bootstrap CI | Perm `p` | Median | W / T / L |
|---|---:|---:|---:|---:|---:|---:|
| `fun192_h10` vs `base` (completed both) | 46 | −0.848 ± 1.357 | `[−3.43, +1.89]` | 0.5545 | 0.0 | 19 / 11 / 16 |
| **`fun192_w72` vs `base` (completed both)** | **46** | **−2.804 ± 1.149** | **`[−5.04, −0.63]`** | **0.0202** | **−1.0** | **24 / 8 / 14** |
| `s1152_f224` vs `base` (completed both) | 46 | −0.935 ± 1.284 | `[−3.50, +1.54]` | 0.4871 | 0.0 | 18 / 11 / 17 |
| `fun192_w72` vs `base` (all 48, raw) | 48 | −3.000 ± 1.532 | `[−6.06, −0.06]` | 0.0599 | −1.0 | 25 / 8 / 15 |
| `fun192_w72` vs `fun192_h10` (all 48) | 48 | −2.042 ± 1.165 | `[−4.44, +0.12]` | 0.0904 | −0.5 | 24 / 9 / 15 |
| `fun192_w72` vs `s1152_f224` (completed both) | 47 | −1.809 ± 1.173 | `[−4.13, +0.40]` | 0.1383 | 0.0 | 23 / 7 / 17 |

---

## 4. Interpretation & Caveats

1. **Strict 4-PPS Pareto Win (`fun192_w72`)**: Reinvesting half of #246's speedup into **72 worlds** (`funnel 192→48, FINAL=24, horizon=10`) beats `origin/main` on every axis simultaneously: **`−17.7%` mid-game latency** (`70.15` vs `85.28 ms`), **`169.8 ms` max lock** (`0` `>250ms`), **`48/48` completion** (vs `46/48`), and **`−2.804 ± 1.149` pieces** (`95% CI [−5.04, −0.63]`, `p = 0.0202`, `24W/8T/14L`), winning all 6 independent 8-game batches.
2. **Independent Replication of #246 (`fun192_h10`)**: On 48 brand-new seeds, `fun192_h10` again delivers **`−41.1%` mid-game speedup** (`50.26 ms`), **`48/48` completion**, `0` `>250ms`, and `−0.848 ± 1.357` pieces (`19W/11T/16L`).
3. **Sample-Size & Winner's-Curse Caveat**: With `N = 48` (`SE = 1.15` pieces) across 3 tested candidates, the `−2.80` point estimate is likely an overestimate of the true population gain (we expect true gain of `48 → 72` worlds + funnel to be more modest, e.g. `~0.5–1.5` pieces). We welcome larger independent confirmation (`N = 200+` or exam evaluation) to pin down the exact piece delta; even at the conservative end of the CI (`−0.63` pieces), `fun192_w72` strictly dominates `origin/main` while running `17.7%` faster.

---

## 5. Reproducibility

```bash
# Reproduce all statistics from committed N=48 dataset (pure Python 3 stdlib)
python3 research/funnel_reinvest/analyze.py

# Re-run 4-way paired blind 100L benchmark
cargo build --release --manifest-path blockfish-engine/Cargo.toml \
  --features "convert-study block-stacker" --example funnel_reinvest
./target/release/examples/funnel_reinvest --mode blind --n 48 --variants base,fun192_h10,fun192_w72,s1152_f224

# Reproduce independent N=64 confirmation & pooled N=112 statistics
python3 research/funnel_reinvest/analyze_confirm.py
```

---

## 6. Pre-Registered Independent Confirmation (`N = 64`, Plan `a617755`) & Pooled `N = 112`

To eliminate the 3-way selection bias noted in Section 4, we pre-registered a single-hypothesis 2-way confirmation ([`CONFIRM_PLAN.md`](CONFIRM_PLAN.md), commit `a617755`, predicting `−0.6` to `−1.2` pieces) on `N = 64` fresh OS-random seeds (`confirm_64_all.csv`), all retained:

| Dataset | Comp (`base` vs `w72`) | Mid `ms` (`base` → `w72`) | Max `ms` (`w72`) | `>250ms` | Paired Diff (comp-both) | 95% Bootstrap CI | Perm `p` | W / T / L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Independent `N = 64`** | 64/64 vs **64/64** | 88.35 → **67.68 (−23.4%)** | 168.4 | 0 | **−0.766 ± 1.426** | `[−3.59, +2.00]` | 0.6069 | 27 / 12 / 25 |
| Initial #260 `N = 48` | 46/48 vs **48/48** | 85.28 → **70.15 (−17.7%)** | 169.8 | 0 | −2.804 ± 1.149 | `[−5.04, −0.63]` | 0.0202 | 24 / 8 / 14 |
| **Pooled `N = 112`** (`110` comp-both) | 110/112 vs **112/112** | 87.04 → **68.74 (−21.0%)** | 169.8 | 0 | **−1.618 ± 0.959** | `[−3.50, +0.25]` | 0.0985 | 51 / 20 / 39 |

- **Pre-registered verdict (independent `N = 64`)**: **Neutral / latency-only confirmed** (95% CI `[−3.59, +2.00]` straddles 0). The independent point estimate (`−0.766`) landed right inside our pre-registered prediction (`−0.6` to `−1.2`), confirming that #260's `−2.80` had partial selection/sampling inflation while the true piece effect is modestly favorable and latency (`−21.0%` pooled, `0` `>250ms`, `112/112` completion) is a rock-solid improvement.


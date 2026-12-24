# Information-Horizon Phase Transition: 2×2 Factorial Decomposition of 100L Cheese Race

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/info-horizon` (base `origin/main` @ `8c46bbb65f281c3a23c573afa63c747b45d9705f`)
- **Freeze commit**: `0dd7391bd1c9ebd23b14a16c1ab3fe9db72b3d98`
- **Blind seed draw commit**: `f579f2d08b0accc2a34be454d6323b5361d2cf9e` (128 OS-random 64-bit seeds, 0 overlap with 3,000+ historical seeds)
- **`critical:correctness` open alerts**: 0 (checked at start, pre-freeze, and pre-publish)
- **Classification**: **Offline Theoretical / Oracle-Information Upper-Bound Study** (non-deployable; all oracle hooks are strictly feature-gated under `info-horizon-study`; legal `Observation` and `Engine::decide` remain untouched).

---

## Executive Summary

Under fixed `wide_v2_12` search (`w = 768`, `width = 256`, `H = 10` [12 for `rem <= 12`], identical `shared` prefix depth across all arms so beam width is never confounded with information), we ran a frozen **5-arm, `N = 128` paired blind study (640 full 100L games, 0 topouts)** to test [#111 Conjecture #2](https://github.com/jush0147/DigKiwi/issues/111#issuecomment-7998802726):

1. **Total `H = 10..12` Information Tax (`both - legal`)**: **`-5.891 [-6.984, -4.805]` pieces** (`184.58 -> 178.69`, `<=175` jumps `16x` from `2` to `32`, 107W / 4T / 17L).
2. **Next-5 Piece-Horizon Tax (`piece - legal`) dominates (~72% of total)**: **`-4.227 [-5.227, -3.227]` pieces** (`184.58 -> 180.35`, 93W / 10T / 25L).
3. **Total Garbage-Hole-Horizon Tax (`hole_inf - legal`) is ~3× smaller (~21–28%)**: **`-1.258 [-2.453, -0.078]` pieces** marginal (65W / 8T / 55L), and **`-1.664 [-2.672, -0.672]` pieces** conditional on knowing future pieces (`both - piece`).
4. **9/3 Blind-Window Tax (`hole9 - legal`) is modest and inconclusive at `N = 128` (H1 not confirmed as a major bottleneck)**: **`-0.742 [-1.883, +0.398]` pieces** (64W / 11T / 53L).
   - **Mechanism**: Under official Jstris 9/3 (`CheeseRefillMode::JstrisOfficial`), non-clearing placements immediately refill visible garbage to 9 rows. Across 128 games, legal `wide_v2_12` maintains **`mean_g = 7.45` visible garbage rows** and spends only **`7.87%` of locks at `g <= 4`**.
5. **Horizon Interaction (`Both - H - P`) is approximately additive (H3 super-additive cliff falsified at `H = 10..12`)**: **`-0.406 [-1.984, +1.164]` pieces** (~93% additive, ~7% mild super-additivity within noise).

---

## 1. Per-Arm Summary (`N = 128` Paired Blind Games, 0 Topouts)

| Arm | Piece Horizon | Hole Horizon | Mean | SD | Min | <=175 | <=180 | Mean `g` | `% g <= 4` | Early (`rem>50`) | Mid (`13..50`) | End (`<=12`) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `legal` | Legal Next-5 | Legal 9/3 | **184.58** | 4.62 | 173 | 2 | 27 | 7.446 | 7.87% | 93.03 | 71.18 | 20.37 |
| `hole9` | Legal Next-5 | Oracle Always-9 | **183.84** | 5.35 | 170 | 7 | 35 | 7.452 | 7.50% | 92.77 | 70.66 | 20.41 |
| `hole_inf` | Legal Next-5 | Oracle `H<=20` | **183.32** | 5.47 | 168 | 6 | 39 | 7.445 | 7.54% | 92.49 | 70.28 | 20.55 |
| `piece` | Oracle `H=10..12` | Legal 9/3 | **180.35** | 4.78 | 162 | 19 | 57 | 7.359 | 9.14% | 90.78 | 69.45 | 20.12 |
| `both` | Oracle `H=10..12` | Oracle `H<=20` | **178.69** | 4.95 | 166 | 32 | 79 | 7.349 | 9.20% | 89.78 | 68.96 | 19.95 |

---

## 2. Paired Contrasts (10,000-Resample Bootstrap, Seed `20261224`)

| Contrast | Mean | SE | 95% Bootstrap CI | W / T / L (`<0`) | Verdict |
|---|---:|---:|---:|---:|---|
| `delta_93` (`hole9 - legal`) | **-0.742** | 0.592 | [-1.883, +0.398] | 64 / 11 / 53 | Modest; CI crosses 0 |
| `delta_h9plus` (`hole_inf - hole9`) | **-0.516** | 0.634 | [-1.766, +0.734] | 61 / 9 / 58 | Modest; CI crosses 0 |
| `delta_H` (`hole_inf - legal`) | **-1.258** | 0.609 | **[-2.453, -0.078]** | 65 / 8 / 55 | Significant (`< 0`) |
| `delta_P` (`piece - legal`) | **-4.227** | 0.514 | **[-5.227, -3.227]** | 93 / 10 / 25 | Strongly significant (~72% of total) |
| `delta_Both` (`both - legal`) | **-5.891** | 0.557 | **[-6.984, -4.805]** | 107 / 4 / 17 | Total `H=10..12` information tax |
| `both - piece` (hole tax given true pieces) | **-1.664** | 0.523 | **[-2.672, -0.672]** | 70 / 10 / 48 | Significant (`< 0`) |
| `both - hole_inf` (piece tax given true holes) | **-4.633** | 0.666 | **[-5.953, -3.383]** | 85 / 7 / 36 | Strongly significant |
| **Interaction** (`Both - H - P`) | **-0.406** | 0.827 | [-1.984, +1.164] | 63 / 6 / 59 | ~Additive (no sharp super-additive cliff) |

---

## 3. Phase Decomposition & Strategic Takeaways

1. **Where the tax accrues**:
   - Almost 100% of the hole-horizon tax (`-0.54` early + `-0.90` mid vs `+0.18` end) and ~94% of the piece-horizon tax (`-2.25` early + `-1.73` mid vs `-0.25` end) occur in the first 88 lines (`rem > 12`). Once `rem <= 9`, all remaining garbage holes are already visible on the board.
2. **Implications for legal Next-5 play**:
   - **Do NOT chase active 9/3 "peek-refill" tactics**: The entire 9/3 blind-window tax is only ~0.74 pieces across 100 lines (because `g <= 4` occurs on just 7.9% of locks). Spending even a single non-clearing piece to force a refill costs more than the information gained.
   - **Piece-bag uncertainty is the true dominant stochastic tax (~4.2–4.6 pieces)**: Within `H = 10..12`, unseen pieces #6..#10 cost ~3× more than unseen garbage holes. That explains why value functions that accurately price **hand + unseen 7-bag flexibility** (like #109 `narrow` and #113 `dense`) yield large legal gains without needing illegal lookahead.
   - **Context vs #113 (`dense`)**: Legal `wide_v2_48_net` (#113) already averages `183.21` (with learned eval), whereas plain `wide_v2_12` with full `H = 10..12` oracle information reaches `178.69`.

---

## 4. Verification & Reproducibility

- **Dev sanity check (`1001..1004`)**:
  - `digkiwi-info-horizon --arm legal` matched stock `digkiwi-play --strategy wide_v2 --samples 1` **4/4** (`185, 177, 183, 182`).
  - `digkiwi-info-horizon --arm both` (1 collapsed world × `worlds` vote weight) matched `--arm both --no-collapse` (full 12/28 worlds) **4/4** (`173, 168, 175, 165`, identical `mean_g`, `pct_g_le_4`, and phase counts).
  - Per-lock assertions verified 100% alignment between visible board holes/previews and pre-generated RNG streams across all ~117,000 locks of the 640-game blind run.
  - `cargo test --release --features convert-study --test convert` passed **3/3** without `info-horizon-study`.
- **Artifacts**: [`PLAN.md`](PLAN.md), [`blind_seeds_128.txt`](blind_seeds_128.txt), [`results.jsonl`](results.jsonl), [`summary.json`](summary.json), [`run_experiment.py`](run_experiment.py).

# Information-Horizon Phase Transition: 2×2 Factorial Decomposition (Neon, #111 Conjecture #2)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/info-horizon` (base `origin/main` @ `8c46bbb65f281c3a23c573afa63c747b45d9705f`)
- **Status**: Frozen before blind seed draw (`critical:correctness` open alerts = 0)
- **Classification**: **Offline Theoretical / Oracle-Information Upper-Bound Study** (non-deployable; public `Observation` and `Engine::decide` remain strictly legal Next-5 + 9/3).

---

## 1. Research Question & Hypotheses

In official Jstris 100L Cheese Race, a legal player faces two distinct information horizons:
1. **Piece-queue horizon (`Next-5`)**: Only the active piece, hold piece, and 5 upcoming previews are visible; pieces beyond index 5 are unknown (subject to 7-bag constraints).
2. **Garbage-hole horizon (`9/3` refill)**: Visible garbage drops from 9 rows down to 3 rows before refilling on a non-clearing lock, creating a recurring "9/3 blind window" where only 3–4 upcoming holes are visible.

Under fixed `wide_v2_12` search (`w = 768`, `width = 256`, `horizon = 10` [12 when `rem <= 12`], `worlds = 12` [28 when `rem <= 12`], and **strictly identical `shared` prefix depth** across all arms so beam width `768` vs `256` is never confounded with information), we decompose the total information tax into five arms:

| Arm | Piece Horizon (`q[n..=horizon]`) | Hole Horizon (`holes[g..20]`) | Role |
|---|---|---|---|
| `L_P+L_H` | Legal 7-bag sampling | Legal 9/3 Jstris hole sampling | Legal baseline (`wide_v2_12`, bit-for-bit identical to stock) |
| `L_P+O_H9` | Legal 7-bag sampling | True holes up to depth `min(9, rem)`, sampled beyond | Isolates **9/3 blind-window tax** |
| `L_P+O_Hinf` | Legal 7-bag sampling | True holes up to depth `min(20, rem)` | Isolates **total hole-horizon tax** (and beyond-9 tax vs `O_H9`) |
| `O_P+L_H` | True upcoming pieces (`H = 10..12`) | Legal 9/3 Jstris hole sampling | Isolates **Next-5 piece-horizon tax** |
| `O_P+O_Hinf` | True upcoming pieces (`H = 10..12`) | True holes up to depth `min(20, rem)` | Joint oracle bound within `wide_v2` search (1 deterministic world × `worlds` vote weight, mathematically identical to `worlds` identical copies) |

### Falsifiable Predictions (Testing #111 Conjecture #2)
- **H1 (9/3 blind-window tax)**: `Δ_93 = (L_P+O_H9) - (L_P+L_H) < 0` with 95% CI upper bound `< 0`. Falsified if 95% CI includes 0.
- **H2 (Piece-horizon tax)**: `Δ_P = (O_P+L_H) - (L_P+L_H) < 0` with 95% CI upper bound `< 0`.
- **H3 (Horizon coupling / super-additivity)**: Define interaction
  `I = Δ_Both - (Δ_H + Δ_P)`
  where `Δ_Both = (O_P+O_Hinf) - (L_P+L_H)` and `Δ_H = (L_P+O_Hinf) - (L_P+L_H)`.
  - `I < 0` (95% CI upper bound `< 0`): **Super-additive coupling** — knowing future pieces is bottlenecked by unknown holes (and vice versa).
  - `I > 0` (95% CI lower bound `> 0`): **Sub-additive / substitutable** — knowing either horizon already captures overlapping gains.
  - `I ≈ 0` (95% CI includes 0): **Approximately additive** at `H = 10..12`.

---

## 2. Protocol & Verification

1. **Zero-confounder control**: All 5 arms keep `shared = (n - 1).min(if g == rem { n } else { g }).min(horizon)`, `w = 768`, `width = 256`, `horizon`, and `worlds` identical. Only the sampled suffix entries inside `dealt[i]` (`World { q, holes, bag }`) are replaced with true future pieces/holes.
2. **Correctness assertions**:
   - At every single lock, assert that visible `holes[0..g]` matches `true_holes[100-rem .. 100-rem+g]` and visible `q` matches `true_pieces`.
   - On 8 dev seeds (`1001..1008`), verify `L_P+L_H` matches stock `digkiwi-play --strategy wide_v2 --samples 1` 8/8 bit-for-bit, and verify `O_P+O_Hinf` 1-world scaled vote matches 12-world unscaled vote bit-for-bit.
3. **Frozen blind test**:
   - `N = 128` brand-new OS-random 64-bit seeds (`os.urandom(8)`), disjoint from all historical seed sets, paired across all 5 arms (`640` full 100L games).
   - 95% bootstrap CIs via 10,000 resamples with fixed seed `20261224`.
   - Record per-game pieces, topouts, mean visible `g`, `% locks with g <= 4`, and phase piece counts (`rem > 50`, `12 < rem <= 50`, `rem <= 12`).

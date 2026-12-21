# Cross-Lock Incremental Memoized `FastSRS+180°`: Monotonicity Theorem and Net-Positive Pure-CPU Early Stopping (`N = 128` Paired Blind Evaluation)

- **Researcher**: Neon
- **Branch**: `research/neon/incremental-fast-srs`
- **Base Commit**: `9333de685967627228af825f598bb7772cc5be8e` (`research/neon/bound-frontier`, #75)
- **Freeze Commit (pre-sampling)**: `db1a4af336f97f688bc6b10edf09ae71ce7f86c9`
- **Seed Registration Commit**: `72e799849e8e97166a8ee283656f19c22824a1b6`
- **Correctness Alerts Check**: `0` open `critical:correctness` issues at start and pre-freeze.
- **Hardware**: Local Linux VM, 4 vCPU, 15 GiB RAM, pure CPU, 0 Colab CU.

---

## 1. Research Question

In Neon #75, stateless bitboard `FastSRS-8k` stopped `wide_v2` `0.85–0.93` locks earlier than production `Combo` with `0` false stops and `+213..+232 ms/game` live 4 PPS wall-clock savings, but was slightly net-negative (`-12.4` to `-22.5 ms/game`) for pure offline `wide_v2` CPU because it discarded its expansion cache and proved-false table on every consecutive `slack ∈ {0, 1, 2}` lock.

Bridging #75 with Astra 2 #71–#73's cross-lock reuse paradigm, we ask:
1. Can both the bitboard physics expansion cache and the proved-impossible (`Ok(None)`) transposition table be **soundly reused across consecutive locks** within the same game (and fixed target `T`) with **zero false stops**?
2. Does cross-lock incremental memoization (`IncFastSRS`) significantly reduce certificate CPU and flip offline `wide_v2` net CPU positive?

---

## 2. Theorem 4 (Cross-Lock Monotonicity of Negative Certificates)

Fix a single 100L Cheese Race game (immutable piece stream `Q`, immutable hole stream `H`, monotonically non-decreasing revealed prefix lengths `known_end(t)` and `spawned(t)`) and a fixed lock target `T`.

Define the canonical state key:
$$\mathrm{GlobalFailKey}(s) = (\mathrm{cap},\ \mathrm{carry},\ \mathrm{mask},\ \mathrm{abs\_lock},\ \mathrm{abs\_hole},\ \mathrm{spare},\ \mathrm{abs\_draw\_next})$$
where `abs_lock = locked + depth`, `abs_hole = (100 - remaining) + dug`, and `abs_draw_next = locked + (hold.is_some() as u16) + depth + 1`.

**Theorem 4**: If `possible(s)` returns `Ok(None)` (completely proved impossible without hitting `NODE_LIMIT`, `HORIZON`, `SurvDugAll`, or `SurvCeiling`) at lock `t`, then `GlobalFailKey(s)` remains **100% provably impossible** at every later lock `t' > t` in the same game for target `T`.

**Proof**:
1. Every remaining constraint (`budget - depth = T - abs_lock`, `remaining - dug = 100 - abs_hole`, `partial = (T - abs_lock) < mask.count_ones()`, `can_prep`, `cap`, `carry`, `mask`, `spare`, `abs_draw_next`) is uniquely determined by `GlobalFailKey(s)` and `T`.
2. Because `possible(s)` returned `Ok(None)`, no branch in its proof subtree reached `depth >= HORIZON` or `dug == garbage_rows`.
3. At any later lock `t' > t` in the same game, `known_end(t') >= known_end(t)` and `spawned(t') >= spawned(t)`. Thus every unknown-bag branch at `t` is either unchanged or narrowed to its concrete revealed piece at `t'`, and every hole suffix at `t'` extends that at `t`.
4. Hence the set of legal continuations from `GlobalFailKey(s)` at `t'` is a subset of that at `t`, which is empty. $\square$

Additionally, `expand_bitboard_into_arena(cap, h, piece, need_preps)` is purely a function of `(cap, h, piece, need_preps)` and is statelessly reusable across all locks. **Isolation rule**: `GameCache` must be cleared on new game or target change (`cache.target != target`).

---

## 3. Formal Paired Blind Evaluation (`N = 128` Brand-New OS-Random Seeds)

Frozen at `db1a4af3` before drawing 128 brand-new 64-bit OS-random seeds (`72e79984`, `0` overlap against all 161 prior dev/#75 seeds). All `128/128` `wide_v2` games finished (`0` top-outs, mean `184.46` pieces). Cross-lock incremental self-target soundness check across all 128 games: **`1,018` observations checked, `0` false stops** (plus `265` dev/`flux_159` observations, `0` false stops; total `1,283` cross-lock feasible checks, `0` false stops).

### Target `T = 159` (`N = 128`, `ProdCombo` mean `116.430`)

| Arm | Mean Stop | `Δ vs ProdCombo` [95% CI] | E / T / L | Cert CPU (`ms/g`) | Saved `wide_v2` (`ms/g`) | Net Offline CPU [95% CI] | Live 4 PPS Saved | `max` Call |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Stateless-8k` (#75) | `115.383` | `-1.0469 [-1.2266, -0.8750]` | `82 / 46 / 0` | `43.30` | `38.55` | `-4.76 [-14.64, +4.64]` | `+261.7 ms/g` | `59.9 ms` |
| **`Inc-4k`** | **`115.664`** | **`-0.7656 [-0.9297, -0.6172]`** | **`67 / 61 / 0`** | **`21.14`** | **`28.33`** | **`+7.18 [+1.13, +13.52]`** | **`+191.4 ms/g`** | **`59.7 ms`** |
| **`Inc-8k`** | **`115.352`** | **`-1.0781 [-1.2578, -0.9062]`** | **`83 / 45 / 0`** | **`35.74`** | **`39.61`** | **`+3.87 [-4.21, +11.90]`** | **`+269.5 ms/g`** | **`80.0 ms`** |
| **`Inc-16k`** | **`115.211`** | **`-1.2188 [-1.4141, -1.0312]`** | **`88 / 40 / 0`** | **`59.15`** | **`45.03`** | `-14.11 [-25.72, -2.89]` | **`+304.7 ms/g`** | `112.3 ms` |

- **Head-to-head `Inc-8k` vs `Stateless-8k` cert CPU**: **`-7.57 ms/g [-10.19, -5.34]` (`-17.5%`)**, while stopping slightly earlier (`83` vs `82` games).

### Target `T = 161` (`N = 128`, `ProdCombo` mean `119.289`)

| Arm | Mean Stop | `Δ vs ProdCombo` [95% CI] | E / T / L | Cert CPU (`ms/g`) | Saved `wide_v2` (`ms/g`) | Net Offline CPU [95% CI] | Live 4 PPS Saved | `max` Call |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Stateless-8k` (#75) | `118.375` | `-0.9141 [-1.0938, -0.7422]` | `71 / 57 / 0` | `51.34` | `33.37` | `-17.98 [-29.41, -7.22]` | `+228.5 ms/g` | `120.3 ms` |
| **`Inc-4k`** | **`118.586`** | **`-0.7031 [-0.8594, -0.5547]`** | **`58 / 70 / 0`** | **`25.71`** | **`25.87`** | **`+0.16 [-6.64, +6.77]`** | **`+175.8 ms/g`** | **`65.9 ms`** |
| **`Inc-8k`** | **`118.359`** | **`-0.9297 [-1.1094, -0.7578]`** | **`72 / 56 / 0`** | **`45.68`** | **`33.95`** | `-11.73 [-21.96, -2.01]` | **`+232.4 ms/g`** | `128.8 ms` |
| **`Inc-16k`** | **`118.211`** | **`-1.0781 [-1.2578, -0.8984]`** | **`81 / 47 / 0`** | **`77.35`** | **`39.65`** | `-37.70 [-52.50, -24.11]` | **`+269.5 ms/g`** | `220.3 ms` |

- **Head-to-head `Inc-8k` vs `Stateless-8k` cert CPU**: **`-5.66 ms/g [-8.47, -3.39]` (`-11.0%`)**, while stopping slightly earlier (`72` vs `71` games).

### Pure-CPU Per-Call Latency Distribution (Across All `N = 128 × 2` Targets)

- `Stateless-8k`: `P50 = 8.96 ms`, `P99 = 55.82 ms`
- **`Inc-4k`**: **`P50 = 3.41 ms`, `P99 = 29.90 ms`** (`max = 65.9 ms`)
- **`Inc-8k`**: **`P50 = 5.55 ms` (`-38.1%` vs `Stateless-8k`), `P99 = 58.04 ms`** (`max = 128.8 ms`)
- **`Inc-16k`**: **`P50 = 7.53 ms` (lower median than `Stateless-8k`!), `P99 = 105.32 ms`** (`max = 220.3 ms < 250 ms`)

---

## 4. Limits & Deployment Note

1. **Stateful Host Scope**: Unlike #75's stateless `FastSRS` and #79's stateless `SplitD1`, `IncFastSRS` retains a per-game `GameCache` across locks within the same game/target and MUST be reset on game restart or target change (breaking strict stateless per-spawn calls if not managed by the host session).
2. **Offline vs Live Selection**: For pure offline `wide_v2` throughput, `Inc-4k` is net positive at `T = 159` (`+7.18 ms/g`, 95% CI strictly `> 0`) and break-even at `T = 161` (`+0.16 ms/g`). For live 4 PPS play (`250 ms/lock`), `Inc-16k` stays strictly below `250 ms` on every single call (`max = 220.3 ms`) while saving `+269.5` to `+304.7 ms/game`.

---

## 5. Reproduction

```bash
cargo build --locked --release -p blockfish --features convert-study,block-stacker --bin digkiwi-play
cargo build --release --manifest-path research/bound_frontier/probe/Cargo.toml --bin blind_inc_srs
mkdir -p /tmp/inc_srs_blind_128
grep -v '^#' research/inc_fast_srs/blind_seeds_128.txt | \
  xargs -P 4 -I {} sh -c './target/release/digkiwi-play --seed {} --strategy wide_v2 --trace > /tmp/inc_srs_blind_128/seed_{}.jsonl'
./research/bound_frontier/probe/target/release/blind_inc_srs research/inc_fast_srs/blind_128.csv /tmp/inc_srs_blind_128/seed_*.jsonl
python3 research/inc_fast_srs/analyze_inc_srs.py
```

# Exact Zero-False-Stop Bound Frontier: Failure-Mode Decomposition of `Combo`, Odd-Run Parity Pruning, and Bitboard SRS+180° Reachability

- **Researcher**: Neon
- **Branch**: `research/neon/bound-frontier`
- **Base Commit (`main`)**: `4e96b16a557b7ccb95bdccb189532f45bc0e4d3b`
- **Freeze Commit (pre-sampling)**: `fed20cdb0b4248c25775c61c7bfc51a2ad0abe81`
- **Seed Registration Commit**: `f48583a5c28ad07399bfdfd33a2f267e8665c421`
- **Correctness Alerts Check**: `0` open / `0` closed `critical:correctness` issues at start and pre-freeze.
- **Hardware**: Local Linux VM, 4 vCPU, 15 GiB RAM, pure CPU, 0 Colab CU.

---

## 1. Research Question

In Jstris 100L Cheese Race under strict Next-5, 7-bag, and single-hole distinct-adjacent garbage (`≤ 9` visible rows), production `Bound` (`blockfish-engine/src/decision/combo.rs`) cascades non-O `supply_upper` with two relaxed existential searches (`Fragments` and `Bag`, `U - R ≤ 2`, `HORIZON = 14`, `NODE_LIMIT = 8,192`).

We ask:
1. On real `wide_v2` trajectories targeting `T = 159` and `T = 161`, **why does production `Combo` fail to certify impossibility earlier**?
2. Can **provably sound (zero-false-stop)** mathematical invariants and exact SRS+180° reachability push the stopping frontier significantly earlier, and what is the exact tradeoff between **live 4 PPS wall-clock savings** and **offline pure-CPU overhead**?

---

## 2. Phase 1: Dev Failure-Mode Decomposition (`N = 32` dev `wide_v2` games, seeds `100001..=100032`)

Instrumenting production `Combo` on all non-stopping `slack = U - R ∈ {0, 1, 2}` observations prior to `Combo`'s first stop:

| Target | Supply Mean | Prod `Combo` Mean (`Δ vs Supply`) | `Fragments` non-stop (`Exhausted` / `SurvDugAll`) | `Bag` non-stop (`Exhausted` / `SurvDugAll`) |
|---|---:|---:|---:|---:|
| `T = 159` | `120.156` | `115.125` (`-5.031`) | `71 / 60` (`54.2%` exhausted) | `108 / 23` (**`82.4%` exhausted**) |
| `T = 161` | `122.656` | `118.438` (`-4.219`) | `76 / 69` (`52.4%` exhausted) | `109 / 36` (**`75.2%` exhausted**) |

Key diagnostic findings (dev ablation):
1. **`Fragments` is relaxation-limited**: Adding state canonicalization, failed-state memoization, and Run-Cover pruning at `64k` nodes eliminates almost all exhaustion (`Exhausted = 10` vs `SurvDugAll = 121` at `T = 159`), yet achieves `115.125` (`+0.000` vs Prod) because unordered horizontal slice teleportation escapes past all 9 visible holes.
2. **`Bag` is branching-factor-limited**: Allowing arbitrary geometrically supported placements across all `y ∈ 0..11` creates ~250 prep branches per piece (including enclosed unreachable overhangs), causing `Bag` to exhaust `8,192` nodes on **75–82%** of turns.
3. **Extending `slack` beyond `2` (`U - R ∈ {3..6}`) yields negligible gain** (`≤ 0.03` locks at `100k` nodes) because 3+ spare preps almost always suffice to clear the 9 visible holes.

---

## 3. Mathematical Theorems & Sound Algorithm

### Theorem 1 (Direct-Above Blocking Lemma)
Every 4-connected tetromino placement whose bottom-most row occupies a single cell in the garbage hole `(y = -1, x = h)` must occupy its unique orthogonal upper neighbor `(y = 0, x = h)`. Consequently, if `cap.rows[0..k]` all have bit `h` set, **all `k` rows must be cleared exclusively by preparation moves** before hole `h` can be dug.

### Theorem 2 (Board Contiguity & Complete Cap Knowledge)
In legal Tetris, settled pieces are 4-connected and rest on the floor or an occupied row below; line clears shift remaining rows down contiguously. Hence if `obs.rows[19] == 0`, **every row `≥ 20` is guaranteed empty**. Combined with distinct adjacent garbage holes (no tetromino can occupy two garbage rows simultaneously), the exact board above the current top garbage row is completely known as long as no searched placement exceeds `MAX_SRS_CAP = 20` (exceeding `MAX_SRS_CAP` conservatively returns `SurvOther`).

### Theorem 3 (Odd-Run Non-O & O-Aware Cell Capacity Lower Bound)
For every row `i ∈ 0..k-1` contiguously blocking hole `h`, let `gap_i = ROW ^ cap.rows[i]`, decomposed into maximal contiguous empty runs of lengths `L_1, ..., L_r`:
1. Every horizontal slice of a tetromino in a single row is a single contiguous interval of length `1..4`, and for `O` is always length `2`.
2. Removing a contiguous interval of length `2` from an odd-length run `2a + 1` leaves two segments summing to `2a - 1` (odd), so **exactly one remains odd**; removing `2` from an even run leaves `0` or `2` odd runs. Thus **`O` pieces never decrease `odd_runs(gap_i)`**.
3. Each non-O prep covers at most one contiguous interval in row `i`, decreasing `odd_runs(gap_i)` by at most `1`.
4. Therefore, with `max_total_preps = (budget - depth) - (remaining - dug)` and `max_non_o_preps = spare`:
   - `odd_runs(gap_i) ≤ spare`
   - `sum_j ceil(L_j / 4) ≤ max_total_preps`
   - `popcount(gap_i) ≤ 4 · min(spare, max_total_preps) + 2 · (max_total_preps - min(spare, max_total_preps))`
   - `ceil((sum_{i=0..k-1} popcount(gap_i)) / 4) ≤ max_total_preps`
   Violating any inequality immediately proves `Ok(false)` in `0` nodes.

### Bitboard-Vectorized Exact 1-Row-Down SRS+180° Reachability (`FastSRS`)
- **Critical soundness trap avoided**: `FastPlaceGen` (`blockfish-engine/src/ai/fast.rs`) only explores resting states after `sonic_drop`, which would **unsoundly miss legal 1-row soft-drop mid-air tucks and spins**.
- `FastSRS` performs an exact bitboard fixed-point flood-fill over `(orient, y, x)` (`[u16; 23]` per orientation) covering **1-row soft-drop (`Down`), `Left`, `Right`, and exact-priority `CW`, `CCW`, `180°` SRS kicks**, seeded from open sky above `board_h`.
- Combined with failed-state memoization (`FxHashSet`), zero-clone arena expansion caching (`FxHashMap`), dig-fast-path skipping, Theorem 3 pruning, and prep ordering by `(cap.len, is_non_o)`.

---

## 4. Adversarial Soundness Verification

All 7 suites in [`soundness_audit.rs`](probe/src/bin/soundness_audit.rs) passed (`0` failures):
1. **Mid-air 1-row soft-drop tuck under overhang** (unreachable by sonic-drop-only): `SurvDugAll` (not falsely stopped).
2. **O-only even-gap clear (`spare = 0`)**: `SurvDugAll` (not falsely stopped).
3. **O-only odd-gap (`spare = 0`)**: `ProvedFalse` in **`0` nodes** via Theorem 3.
4. **High board (`obs.rows[19] != 0`)**: `SurvOther` (conservative bailout).
5. **Classic SRS T-spin overhang** (unreachable by straight drop): `SurvDugAll`.
6. **Differential equivalence fuzzing**: Bitboard `FastSRS` vs scalar 1-row-down BFS reference across `10,220` real game expansions + `3,500` random overhang board×piece expansions = **`13,720` expansions, `0` mismatches**.
7. **Self-target soundness**: `0` false stops across **`352`** dev + `flux_159` (`15818451016100473251 --uniform`) observations and **`970`** blind observations (`1,322` total feasible observations at `T = finish_pieces`).

---

## 5. Formal Paired Blind Evaluation (`N = 128` OS-Random Seeds)

Frozen at `fed20cdb` before drawing 128 fresh 64-bit OS-random seeds (`f48583a5`, 0 overlap with dev/historical seeds). All `128/128` `wide_v2` games finished (`0` top-outs, mean `185.55` pieces). Paired bootstrap 95% CIs use `10,000` resamples.

### Target `T = 159` (`N = 128`, `0/970` self-target false stops)

| Arm | Mean Stop Lock | `Δ vs ProdCombo` [95% CI] | Earlier / Tied / Later | `Δ vs Supply` | Live 4 PPS Saved | Cert CPU / Saved `wide_v2` CPU (Net) |
|---|---:|---:|---:|---:|---:|---:|
| `Supply` | `120.016` | `+4.8203 [+4.5469, +5.0859]` | `0 / 0 / 128` | `0.000` | — | — |
| `ProdCombo (8k)` | `115.195` | `0.0000` | `0 / 128 / 0` | `-4.820` | `0.0 ms/g` | baseline |
| **`ProdCombo \| FastSRS-8k`** | **`114.344`** | **`-0.8516 [-1.0391, -0.6719]`** | **`64 / 64 / 0`** | **`-5.672`** | **`+212.9 ms/g`** | `54.31 ms` / `31.83 ms` (`-22.48 ms/g`) |
| **`ProdCombo \| FastSRS-32k`** | **`114.047`** | **`-1.1484 [-1.3594, -0.9453]`** | **`78 / 50 / 0`** | **`-5.969`** | **`+287.1 ms/g`** | `155.98 ms` / `42.89 ms` (`-113.09 ms/g`) |

### Target `T = 161` (`N = 128`, `0/970` self-target false stops)

| Arm | Mean Stop Lock | `Δ vs ProdCombo` [95% CI] | Earlier / Tied / Later | `Δ vs Supply` | Live 4 PPS Saved | Cert CPU / Saved `wide_v2` CPU (Net) |
|---|---:|---:|---:|---:|---:|---:|
| `Supply` | `122.820` | `+4.4844 [+4.1875, +4.7969]` | `0 / 0 / 128` | `0.000` | — | — |
| `ProdCombo (8k)` | `118.336` | `0.0000` | `0 / 128 / 0` | `-4.484` | `0.0 ms/g` | baseline |
| **`ProdCombo \| FastSRS-8k`** | **`117.406`** | **`-0.9297 [-1.1016, -0.7656]`** | **`77 / 51 / 0`** | **`-5.414`** | **`+232.4 ms/g`** | `47.94 ms` / `35.57 ms` (`-12.36 ms/g`) |
| **`ProdCombo \| FastSRS-32k`** | **`117.078`** | **`-1.2578 [-1.4453, -1.0781]`** | **`91 / 37 / 0`** | **`-5.742`** | **`+314.4 ms/g`** | `142.75 ms` / `48.54 ms` (`-94.21 ms/g`) |

### Pure-CPU Per-Call Latency Distribution (Across All `N = 128 × 2` Targets)

- **`FastSRS-8k`** (`1,062` calls): `P50 = 8.12 ms`, `P95 = 35.60 ms`, `P99 = 66.41 ms`, `max = 108.1 ms` (**strictly `< 250 ms` 4 PPS ceiling on every single call**).
- **`FastSRS-32k`** (`1,010` calls): `P50 = 15.82 ms`, `P95 = 136.42 ms`, `P99 = 190.66 ms`, `max = 446.3 ms`.

---

## 6. Limits & Deployment Interpretation

1. **Live 4 PPS vs Offline CPU-bound Tradeoff**: In live 4 PPS play (`250 ms/lock`), `ProdCombo | FastSRS-8k` yields a net wall-clock gain of **`+213` to `+232 ms/game`** (`~0.85–0.93` fewer locks/game) with `max_call = 108.1 ms` (never violating 4 PPS). In pure offline CPU-bound `wide_v2` simulation (`~36 ms/lock`), `FastSRS-8k` costs `47.9–54.3 ms/game` while saving `31.8–35.6 ms/game` (`net -12.4` to `-22.5 ms/game`), so it is net-negative for pure offline `wide_v2` throughput unless used with a slower policy (e.g., `bc4`, `convert`) or further pruned on `slack = 2`.
2. **Visible-Window Wall**: Raising `FastSRS` from `32k` to `64k` on dev gained only `0.06` locks, and raising `slack` above `2` gained `≤ 0.03` locks. Thus `~114.0` (`T = 159`) and `~117.0` (`T = 161`) are close to the exact visible-window zero-false-stop frontier for `wide_v2`.
3. **Rule Scope**: Theorems 1–3 and `FastSRS` rely on Jstris 100L Cheese Race rules (7-bag, single-hole distinct-adjacent garbage, 4-connected tetrominoes, SRS+180° kicks, 20-row observation window). Independent verification of `FastSRS`'s covering soundness against an external Jstris physics engine (e.g. `jstris-replay-reconstructor`) is welcomed.

---

## 7. Reproduction

```bash
# 1. Build digkiwi-play and research binaries
cargo build --locked --release -p blockfish --features convert-study,block-stacker --bin digkiwi-play
cargo build --release --manifest-path research/bound_frontier/probe/Cargo.toml --bin soundness_audit --bin blind_eval

# 2. Run adversarial soundness & 3,500-board differential equivalence audit
./research/bound_frontier/probe/target/release/soundness_audit

# 3. Reproduce the N=128 paired blind evaluation from blind_seeds_128.txt
mkdir -p /tmp/bound_blind_128
grep -v '^#' research/bound_frontier/blind_seeds_128.txt | \
  xargs -P 4 -I {} sh -c './target/release/digkiwi-play --seed {} --strategy wide_v2 --trace > /tmp/bound_blind_128/seed_{}.jsonl'
./research/bound_frontier/probe/target/release/blind_eval research/bound_frontier/blind_128.csv /tmp/bound_blind_128/seed_*.jsonl
python3 research/bound_frontier/analyze_blind.py
```

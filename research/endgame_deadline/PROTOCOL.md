# Endgame Deadline Chasing Upgrades — Pre-Registration & Freeze Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/endgame-deadline-nc`
- **Base Commit**: `80c9f57a94ba6cb16e5a27436a9f6639163487f6` (`origin/main`)
- **Correctness Check**: Checked open `critical:correctness` issues prior to freeze (only `#146`, unrelated).
- **Shipped Parity Check (`#265`)**: `shipped(7846402816084111374) == 184 locks (dug=100, top_out=false)` verified; `cargo test --release --lib` 66/66 passed.

## 1. Structural Hypothesis

Building on Opus `#331` (which fixed the hardcoded `161` target in `kite.rs:508`), we identified a deeper structural bug in `kite.rs`'s endgame deadline-chasing search (`target = left <= horizon && rem <= left`):

1. **`kite.rs:292` (`dedup_into`)**: `if dst.len() == w || x.cost == GOAL { cutoff = x.cost }` immediately drops all non-`GOAL` states from the beam as soon as ANY root finishes.
2. **`kite.rs:785` (`Pilot::plan` world loop)**: `if layer[0].cost == GOAL { break; }` immediately terminates the world search at the earliest depth `d < left` any root reaches `GOAL`.

Consequently, if Root A finishes at depth `d = 10 <= 12` and Root B finishes at depth `d = 11 <= 12`, Root B is starved of beam expansion and denied its `finishes[B] += 1` credit. Thus `base_331` maximizes `P(finish FIRST and <= left)` rather than `P(finish <= left)`.

## 2. Frozen Arms

All arms use `Strategy::WideV2` + `learn()` with `set_target_locks(Some(target_locks))` and official `Bound { target: target_locks }`:

1. **`base_331`**: `sample(4, 4)` (`48` worlds), stock early-`GOAL` break (reproduces `#331`).
2. **`fix_all_48w`**: `sample(4, 4)` (`48` worlds) + `set_deadline_all_roots(true)`. Never inserts `GOAL` into `Scratch::buf`; accumulates `goal_roots` across all depths `<= horizon`, prunes parents whose roots already all won (`(parent.roots & !goal_roots) == 0`), breaks early once all available roots win, credits `finishes[idx] += 1` for every root in `goal_roots`, and uses earliest-depth slack `(GOAL + (d - min_d) * 50)` for tie-breaking. Zero extra CPU.
3. **`fix_all_192w`**: `sample(16, 4)` (`192` worlds) + `set_deadline_all_roots(true)`. Tests Monte Carlo world-sampling headroom during endgame (`~480 ms/lock`, within legal Jstris gravity).
4. **`nc_deadline`**: `fix_all_48w` + gravity-bounded non-clairvoyant CRN endgame verifier (`top_k=4`, `rollouts=24`, fast `6w (128, 36)` Leaf-only follower, triggered only when `target && has_success && horizon > shared && prefix[0].cost != GOAL`). Tests whether eliminating endgame strategy-fusion bias improves finish rate over clairvoyant beam search.

## 3. Pre-Registered Blind Evaluation Plan

- **Board Generation**: Fresh OS-random 64-bit seeds (`os.urandom(8)`) drawn AFTER this freeze commit. Each seed plays official Jstris 30L (`locked` offset `+70 ≡ 0 mod 7`) with shipped `V2 Wide 48 Net` (`target_locks = 0`) until reaching `rem ∈ {10, 9, 8, 7}` (`16` independent boards per `rem`, total `N = 64` independent boards). Deadline set to `target_locks = base_locks + 12` (`left = 12`).
- **CRN Continuation Evaluation**: For each board, resample `M = 8` independent unseen continuations via `Stacker::resample_unseen` (preserving exact visible board, Hold, Next-5, and bag phase). All arms play the exact same `(board, future)` pairs under full official Jstris rules.
- **Primary Test (`N = 64` boards, `512` CRN continuations)**: `fix_all_48w` vs `base_331`. Primary metrics: paired finish-rate difference `ΔP`, win-rate ratio `R = P(fix) / P(base)`, 10,000-resample board-clustered 95% bootstrap CI, per-`rem` breakdown, and latency/gravity audit.
- **Secondary Tests (nested subsets of the same blind seeds)**:
  - `fix_all_192w` vs `fix_all_48w` vs `base_331` on the first `N = 32` boards (`8` per `rem`, `256` CRN continuations).
  - `nc_deadline` vs `fix_all_48w` vs `fix_all_192w` on the first `N = 16` boards (`4` per `rem`, `128` CRN continuations).
- **Falsification / Stop Rule**: All boards and continuations retained unconditionally. If `fix_all_48w` fails to beat `base_331` (or CI strongly favors negative), report honestly as a negative/null result.

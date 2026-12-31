# Real-Game `flux.rs` Landing Omission & Value Audit (`#397` + `#398` Part B Follow-Up) — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/flux-omission-audit`
- **Base Commit**: `bdc25a21ac91a601e7bd4c1c9f7bb83489745df5` (`origin/main`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2026-12-30: `#146` (unrelated) and `#397` (directly motivates this study: `flux.rs` 60-bit `u64` landing generator omits horizontal `I` on cap row 5 and transient `cap > 6` kicks).

## 1. Research Questions

In `#398` Part B, shipped `WideV2 (48w)` reached root `cap_height >= 5` on `6.965%` of locks, `cap_height >= 6` on `1.332%`, and `2.7138%` of surviving prefix leaves occupied row 5. That measured **ceiling proximity**, not whether `flux.rs` actually misses *useful* legal moves in real 4 PPS play.

Across **`N = 32` fresh OS-random full 100L games (~5,850 locks)** played by shipped `WideV2 (48w)` (strict Next-5, pure CPU, 4 threads), at **every lock** we compare `FastPlaceGen` (exact Jstris 180° legal moves, unit-tested against `PlaceFinder`) against `flux.rs` (`V2` landings) and classify every omitted legal root move into 4 mutually exclusive classes:

1. **`horiz_I_y5`**: Horizontal `I` resting on cap row 5 (`cap_i == 5, cap_top == 6` — all cells fit inside the 60-bit `u64` cap!).
2. **`transient_gt6_to_le6`**: Resting cells fit in `cap <= 6` (`-1 <= cap_i <= 4, cap_top <= 6`), missed by `flux.rs` because reaching it requires a transient `cap > 6` kick/spin.
3. **`lands_gt6_clears_to_le6`**: Resting cells touch cap row `>= 6` (`cap_top > 6`), but locking clears lines so the **resulting** cap after lock fits in `<= 6` rows (`cap_h_after <= 6`).
4. **`stays_gt6`**: Resulting cap after lock still exceeds 6 rows (`cap_h_after > 6`).

For **every** omitted move in Classes 1, 2, and 3 (all of which produce a valid 60-bit `u64` `(next_cap, next_hand, delta_d)` state) whenever `hold.is_some()` and `last_top2()` is available, we immediately evaluate it head-to-head against shipped `WideV2`'s chosen move `m0` using `Engine::eval_rollout_pair` (`FROZEN_V2_SPEC`: 16 CRN futures, 2 strict Next-5 steps + settle, `mean_diff_milli = E[cost(m_omit) - cost(m0)]`, negative = omitted move beats `m0`).

We also assert `flux_false_positives == 0` across all locks as a live parity check on `flux.rs` V2 landings.

## 2. Pre-Registered Interpretation Criteria

- **Class 1/2/3 (`cap_after <= 6`) Practical Value**:
  - **Go (worth patching `flux.rs` for 4 PPS)**: If omitted Class 1–3 moves beat `m0` by `> 50 mr` (`mean_diff_milli < -50.0` AND `mean_diff_milli + 2*se < 0`) on `>= 0.20%` of locks (`>= 12` locks across ~5,850 locks), OR total expected gain `sum(max(0, -mean_diff_milli)) / total_locks >= 1.0 mr/lock` (~`0.18` pieces/game).
  - **No-Go (negligible in real 4 PPS play)**: If statistically significant (`mean + 2*se < 0`) beats occur on `< 0.05%` of locks (`<= 2` locks across ~5,850 locks) AND total expected gain `< 0.25 mr/lock` (`< 0.05` pieces/game).
  - Anything in between is reported as **Inconclusive / Borderline**.
- **Class 4 (`stays_gt6`) Exposure**: Report exact rate of locks where at least one `stays_gt6` move exists, both overall and conditional on `cap_height >= 5`.

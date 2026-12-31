# Ultra-Selective `gap <= 100 mr` CRN Tie-Breaker (`usel100`) — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/ultra-selective-100mr`
- **Base Commit**: `4a4f2182b024ce1286acc2cdd4bdcf0f5cdbc085` (`research/neon/next5-bayes-gap`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2026-12-30; only `#146` is open (unrelated).

## 1. Hypothesis & Motivation

In `#393` (`N = 64` fresh blind games), 100% of confirmed `WideV2 (48w)` blunders occurred at `wide_gap < 100 mr` (`0 / 64` above `100 mr`), and restricting 4-step CRN verification strictly to `gap <= 100 mr` doubled unbiased split-half gain (`+0.574% -> +1.208%`) while cutting trigger rate to `18.8%` of choice boards.

We test 4 pre-registered arms on the completely independent **2,422-choice-board (3,206-board) exam**:
1. **`usel100_4pps_p00`** (`gap <= 100 mr`, Top-4 within `100 mr`, `FROZEN_V2_SPEC` 2-step 16w, prior `0.0`)
2. **`usel100_4pps_p05`** (same, with `0.5 * wide_gap` prior)
3. **`usel100_deep_p00`** (`gap <= 100 mr`, Top-6 within `100 mr`, `DEEP_SPEC` 4-step 24w + 10-ply 16w settle, prior `0.0` — gravity-safe God-Seed Deep-Think)
4. **`usel100_deep_p05`** (same, with `0.5 * wide_gap` prior)

## 2. Pass / Falsification Gates

- **Stage 1 Exam Gate**: An arm clears Stage 1 if Mean-Pace gain `>= +0.20%` with seed-clustered 95% bootstrap lower CI `> 0%` (and Tail-156 LSE `θ=1.67` non-negative).
- **Stage 2 Anti-Winner's-Curse Gate (`#367`)**: Any Stage 1 winner must be independently validated on unseen OS-random games before claiming a real-game gain.

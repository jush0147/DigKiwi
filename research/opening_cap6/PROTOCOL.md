# Opening (`locked = 1..11`) Decision Audit & `cap > 6` Real-Player Ceiling Audit — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/opening-and-cap6-audit`
- **Base Commit**: `bdc25a21ac91a601e7bd4c1c9f7bb83489745df5` (`origin/main`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2026-12-30; `#146` (unrelated) and `#397` (directly relevant: `flux.rs` misses 6th-row horizontal `I` and `cap > 6` transient kicks on `2 / 12,329` omniscient 1–6 hole paths).

## 1. Research Questions

1. **Part A — Opening (`locked = 1..11`) Decision Quality vs Midgame (`#393`)**:
   - Under the new 5-second restart floor at 4 PPS (`#396`), locks `0..12` are the exact screening window that decides whether a game is kept or aborted.
   - Using the exact same unbiased split-half CRN protocol as `#393` (`48` CRN futures = `24A + 24B`, 4 strict non-clairvoyant Next-5 steps + 10-ply `16w` `net.bin` settle) across **`N = 64` fresh OS-random 100L openings**, we measure the unbiased single-step Strict Next-5 gain (`r/choice`), confirmed blunder rate (both splits agree same non-0 move beats 0 by `> 0.05` rows), and `wide_gap` distribution.
2. **Part B — Real-Player `cap > 6` Ceiling Exposure (`N = 16` fresh OS-random full 100L games, `~2,930` locks)**:
   - Directly answers Opus `#386`'s open question for real players (complementing `#397`'s omniscient `2/12,329` audit): how often does shipped `WideV2 (48w)` reach root `cap_height >= 5`, `>= 6`, or `> 6` (fallback), and what fraction of surviving prefix leaves occupy row 5 (`(cap >> 50) != 0`)?

## 2. Interpretation Criteria

- **Opening Blunder Concentration**: If opening unbiased Strict Next-5 gain `>= +0.015` rows/choice (with 95% lower CI `> 0`) or confirmed blunder rate `>= 10%` (`>= 7 / 64`), then opening locks `1..11` represent a distinct, higher-error regime than midgame (`#393`: `+0.0037r`, `2/64 = 3.1%`).
- **`cap > 6` Real-Player Ceiling**: If root `cap_height >= 6` occurs on `< 0.5%` of locks AND prefix-leaf row-5 occupancy is `< 1.0%`, then building a `u128` 12-row `flux.rs` is classified as **No-Go** for real-game 4 PPS play.

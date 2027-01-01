# Independent Verification of `#411` Cheap Trials & 3-Way 4 PPS Head-to-Head (`WideV2` vs `Trial` vs `#411 Cheap Trials`) — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/verify-cheap-trials`
- **Base Commit**: `661300a3870f15e0c282a8612dd17988ed071d43` (`origin/research/opus/cheap-trials`, `#411`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2027-01-01 (`[]`, zero open alerts).
- **Pre-Freeze Parity & Determinism Checks (Already Verified)**:
  - `#265` parity: `plain(7846402816084111374) = 184 locks (0 topouts)`.
  - Bit-for-bit reproduction of `#411` archived seed `1836670648219193985`: `plain` (`175`, hash `14aa2035a082762c`, luck `-0.232, 0.754, -0.297`) and `48:4:80:0.000001:0:18:100:1` (`185`, `3060,21,118`, hash `179b492c6dbd0bae`, luck `-2.294, 1.681, 0.514`).
  - Thread determinism: `THREADS=1` and `THREADS=4` produce identical hash `179b492c6dbd0bae` on `48:4:80:0.000001:0:18:100:1`.

## 1. Research Questions

Opus's `#411` reported that `cheap` (`48:4:80:0.000001:0:18:100:1`) saves `−0.742 [−1.028, −0.458]` pieces/game over `WideV2 48 Net` (`plain`) on 1,000 games at ~70 ms/lock (4-core Xeon), while flagging three open gaps:
1. No independent fresh-seed verification (`−0.742` may be somewhat high relative to `#417`'s `−0.56` strong-follower estimate).
2. Never compared head-to-head against Console `Trial` (`selective_v2`) on full 100L games.
3. No 4-thread latency test of a clocked budget (`ms = 140`) vs unclocked `cheap` vs Console `Trial`.

## 2. Experimental Design (Frozen Before Drawing Seeds)

1. **Part A — 3-Way Paired Full-100L Blind Benchmark (`N = 64` fresh OS-random seeds, `LUCK=1`, `THREADS=1` x 4 parallel workers)**:
   - Arms:
     - `plain`: shipped `WideV2 48 Net`
     - `trial`: Console `Trial` (`WideV2 48 Net + selective_v2`)
     - `cheap`: `#411` Cheap Trials (`48:4:80:0.000001:0:18:100:1`)
   - Primary metric: paired difference in pieces adjusted by `#411`'s exact `0.7 * luck` control variate (`pieces_A - pieces_B + 0.7 * (luck_A - luck_B)`), with 10,000-resample paired bootstrap 95% CI, plus unadjusted paired differences and tail counts (`<= 170`, `<= 175`, `<= 180`).
2. **Part B — 4-Thread Wall-Clock Latency & Clocked-Budget Benchmark (`N = 16` fresh OS-random seeds, `LUCK=0`, `THREADS=4`, exclusive CPU)**:
   - Arms: `plain`, `trial`, `cheap` (`ms=0`), `cheap_140ms` (`48:4:80:0.000001:140:18:100:1`).
   - Metrics: mean ms/lock, max lock ms across all 16 games, fraction of locks `> 250 ms` (4 PPS budget), and exact decision agreement / piece delta between `cheap` and `cheap_140ms`.

## 3. Pre-Registered Interpretation Criteria

- **Independent Verification of `#411` (`cheap - plain`)**: Directionally replicated if `0.7*luck`-adjusted `cheap - plain < 0` and its 95% CI overlaps `#411`'s `[−1.028, −0.458]` (noting `N = 64` has expected SE `~0.57` pcs, so this is a directional & consistency check plus head-to-head baseline, not a high-precision re-estimation).
- **Head-to-Head (`cheap - trial`)**: Report exact point estimate and 95% CI (adjusted & unadjusted); declare clear superiority only if 95% CI excludes 0.
- **4 PPS Latency (`THREADS=4` on this 2.0 GHz Xeon VM)**: Compare `> 250 ms` lock rates of `trial`, `cheap`, and `cheap_140ms` side by side on the identical hardware.

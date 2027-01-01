# Large-Sample (`N = 256`) Fresh Blind Confirmation of `skip20_c36` vs `skip0_c36` — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/skip20-large-256`
- **Base Commit**: `7edd387339543d9cd93ff5e36edfc8c30f21c895` (`research/neon/opening-skip-steady`, `#434`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2027-01-01 (`[]`, zero open alerts).

## 1. Research Question

In `#434` (`N = 64` fresh full-100L seeds), skipping `steady` trials during opening locks `0..19` (`skip20_c36`, `min_locked = 20, cap = 36`) beat `skip0_c36` (`min_locked = 0, cap = 36`) by **`−1.016 [−1.969, −0.141]` pcs** (`W/T/L = 16 / 42 / 6`, `<= 175: 4 -> 7`, `<= 180: 17 -> 24`), while also cutting `56.4%` of steady plays in 5-second record-hunting early-leave rounds.

Does `skip20_c36` actually save pieces — or at least incur **zero** piece penalty — on a **4× larger, completely fresh blind set of `N = 256` OS-random 100L seeds** (expected `SE ≈ 0.23` pcs, 95% CI half-width `±0.46` pcs)?

## 2. Exact Coupled Evaluation Method

Both `skip0_c36` and `skip20_c36` are bit-identical on every lock `>= 20` (zero cross-lock mutable state). Therefore:
- If `skip0_c36` executes `0` steady switches (`Steady::other` returns `None`) across locks `0..19`, both games are mathematically identical (`diff = 0`, short-circuited at lock 20).
- Otherwise, both arms share the exact prefix `0..diverged_at` and play independently to 100L completion from `diverged_at`.
- Coupled bit-exactness is verified by `--verify` against full uncoupled runs before freezing.

## 3. Pre-Registered Interpretation Criteria (`N = 256` Fresh Seeds, Primary)

- **Confirmed Piece Gain**: Mean `skip20_c36 - skip0_c36 < 0` with **95% bootstrap CI strictly `< 0`**.
- **Confirmed Zero-Penalty Free Speedup**: 95% CI spans `0` AND upper 95% CI bound `<= +0.35` pcs (meaning `skip20` is at worst negligible while saving `56.4%` of 5s-leave steady plays).
- **Falsified / Penalty**: Lower 95% CI bound `> 0` (statistically significant piece penalty from skipping locks `0..19`).

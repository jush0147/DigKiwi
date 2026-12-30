# Single-Step Exam → Full-Game Transfer Diagnosis — Pre-Registration Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/exam-transfer-diagnosis` (from `9b4d58a`)
- **Correctness Check**: Checked open `critical:correctness` issues prior to freeze (only `#146`, unrelated).
- **Shipped Parity Check (`#265`)**: `shipped(7846402816084111374) == 184 locks (dug=100, top_out=false)` verified; `cargo test --release --lib` 66/66 passed.

## 1. Scientific Question

Across three recent studies (`#284`, `#332` full-100L follow-up, and Opus `#353`), policies that beat `V2 Wide 48 Net` on short-horizon (`H = 4..8`) `net.bin`-graded single-step exams failed to confirm their predicted gains on full 90–185 lock games.

We directly dissect **why** by measuring the exact CRN paired advantage `Δ(H) = progress(mv_mp, H) - progress(mv_shipped, H)` on **real disagreement boards** (`mp108_g25` vs `shipped`) across:
1. **`12w (128, 44) @ H = 4`** (`MeanPatient`'s internal rollout objective)
2. **Exact shipped `48w` @ `H = 4`** (isolates **Follower Mismatch**: `Δ(4, 12w) - Δ(4, 48w)`)
3. **Exact shipped `48w` @ `H = 8, 12, 20`** and **raw `dug_20` (zero `net.bin`)** (isolates **`net.bin` Goodharting / Horizon Decay**: `Δ(4, 48w) → Δ(20, 48w)` past `#351`'s 9-row mixing time!)

## 2. Frozen Blind Plan

- **Boards**: `N = 32` fresh OS-random 64-bit seeds drawn AFTER this freeze commit. Each seed plays official Jstris 100L to `dug >= 30`, then finds the **first** disagreement lock (`dug <= 65`) between `shipped` (`48w`) and `mp108_g25`.
- **CRN Evaluation**: On every disagreement board, resample `M = 16` independent unseen continuations via `Stacker::resample_unseen` (`512` paired ground-truth 20-lock `48w` trajectories total).
- **Statistics**: Board-clustered 10,000-resample bootstrap 95% CIs for every horizon `Δ(H)`, plus direct paired differences `Follower Mismatch = Δ(4, 12w) - Δ(4, 48w)` and `Horizon Decay = Δ(4, 48w) - Δ(20, 48w)`.

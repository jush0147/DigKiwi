# Full-100L Blind Verification of Gravity-Bounded `MeanPatient` (`#332`) — Pre-Registration Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/gravity-mean-full100l` (branched from `#332` commit `9c1de52e`)
- **Correctness Check**: Checked open `critical:correctness` issues prior to freeze (only `#146`, unrelated).
- **Shipped Parity Check (`#265`)**: `shipped(7846402816084111374) == 184 locks (dug=100, top_out=false)` verified; `cargo test --release --lib` 66/66 passed.

## 1. Scientific Question

In `#332`, lifting 4-PPS to legal Jstris natural-fall gravity (`MeanPatient mp108`, pure Mean-Pace `θ = 0`, 4-step `(128, 44)` 12w CV-rollouts with 1D conjugate Normal-Normal KG) achieved **`+0.682% [+0.113%, +1.235%]`** (`-1.25` locks equivalent) on 1,200 single-step choice boards with `0/1,200` gravity violations.

However, Opus `#353` subsequently showed that single-step exam gains (`+0.285%`) can vanish (`0.993x`) when played continuously across full trajectories. Here we directly test whether `#332`'s `MeanPatient mp108` — equipped with `#335`'s selective `gap <= 0.25` rows trigger (capturing `~90%` of the ceiling on `~35%` of locks) and an automatic per-lock Jstris gravity deadline — **transfers to real, unmodified, full official Jstris 100L games**.

## 2. Frozen Arms & Blind Plan

- **Seeds**: `N = 32` fresh OS-random 64-bit seeds drawn AFTER this freeze commit.
- **Arms** (paired CRN on exact same 32 seeds, official Jstris 100L rules, strict Next-5, 4 CPU threads):
  1. `shipped`: `V2 Wide 48 Net` (`Strategy::WideV2`, `sample(4, 4)`, `learn()`).
  2. `mp108_g25`: `shipped` + `set_mean_patience(108, 0.25, 4)` (`max_plays = 108`, `most_worlds = 48`, triggers only when `rem >= 18`, `hold.is_some()`, and `#2` distinct move gap `<= 0.25` rows; per-lock dynamic time budget `clamp(500*(19 - top_y) - 400, 200, 3500) - elapsed - 150 ms`).
- **Primary Endpoints** (10,000-resample paired bootstrap 95% CI, all 32 games retained unconditionally):
  - Paired mean lock difference `ΔMean = E[L_mp108 - L_shipped]` (and transfer ratio vs `#332`'s `-1.25`-lock single-step prediction).
  - Lower-tail metrics (`ΔTail(0.25)`, `ΔTail(0.40)`, `<= 175`, `<= 170`, `W/L/T`).
  - Real-time Jstris gravity compliance (`grav_viol_strict` against `800*(19 - top_y) + 500 ms` and `grav_viol_safe` against `500*(19 - top_y) - 400 ms`), mean/max latency, and trigger/switch rates.

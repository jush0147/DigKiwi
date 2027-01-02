# Cheap Patient (`lite.bin` 15× Faster Trials + `#285` Exponential-Tilt Tail Objective) at 4 PPS — Pre-Registered Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/cheap-patient-4pps`
- **Base Commit**: `d90f72106879a15cc060dbc02ee67b06df063602` (`origin/research/opus/all-in`, `#430`)
- **Pre-Freeze Correctness Check**: Checked open `critical:correctness` issues on 2027-01-02 (`[]`, zero open alerts).

## 1. Motivation & Hypothesis

In `#411` and `#430`, Opus accelerated `Steady` (mean-minimizing trials, `tilt = 0`) by 15× using `lite.bin` (`CHEAP`, `5.6 ms/trial`), bringing it within 4 PPS, while noting it improves the **mean** (`−0.58` pcs) and `<= 175` (`5.6% -> 6.8%`) without clearly shifting the extreme record tail (`<= 165 / 156`). Meanwhile, `#285` (`Patient` / `Luck`, optimizing the exponential tail `−ln E[exp(−tilt * rows)] / tilt` for `1.84×` on `<= 156`) still uses `USUAL` (`net.bin`, `87 ms/trial`, 15× slower), forcing it to stay off until `near(175)` and still spiking to `479 ms` on i5-1135G7.

By Jensen's inequality, homoscedastic single-board noise from `lite.bin` multiplies both `E[exp(-tilt * X_i)]` and `E[exp(-tilt * X_0)]` by the same factor `M_eps(-tilt)`, canceling in their ratio `a / b`. Therefore **`Cheap Patient`** (`Seat::new(..., &lite, steady::CHEAP)` + `Patient`'s `tilt = 1.35` [`NEAR`] objective) can run **always-on across the entire 100L game at 4 PPS** (`cap = 36`, `~90 ms/lock`)!

*(Scope note: this initial test uses `#285`'s existing `NEAR` 14-parameter prior without refitting to `lite.bin`; `Patient::choose` adapts `noise[i]` online from observed futures.)*

## 2. Experimental Design (Frozen Before Drawing Seeds)

1. **Part A — Equal-Budget 4 PPS Head-to-Head (`N = 128` fresh OS-random blind seeds, `THREADS=1` × 4 workers)**:
   - Arms:
     - `steady_36`: `#430` `all-in` (`--even --fill --steady cap=36`, optimizes **mean** `tilt = 0`)
     - `cheap_tilt135_36`: `--even --fill` + always-on **`Cheap Patient`** (`line=999, target=165 [tilt=1.35], step=4, cap=36`)
   - Metrics (all 20,000-resample paired bootstrap 95% CIs):
     - **Primary (Tail)**: Exact Cramér/entropic tail score $\text{Tail}_{0.72} = -\frac{1}{0.72}\ln\!\left(\frac{1}{N}\sum e^{-0.72(L_i - 180)}\right)$ (where $\alpha = 0.72 \approx 1.35 \times 0.535$ is the `165`-piece saddle-point tilt), plus `<= 175`, `<= 170`, `p10`, `std(L)`.
     - **Secondary (Mean)**: Paired mean pieces `cheap_tilt135_36 - steady_36` and W/T/L.
2. **Part B — 4-Thread Exclusive-CPU Latency Audit (`N = 16` fresh OS-random seeds, `THREADS=4`)**:
   - Arms: `steady_36`, `cheap_tilt135_36`, `cheap_tilt135_100ms`, `usual_luck_180` (`USUAL` `Patient` at `line=180`), `cheap_luck_180` (`CHEAP` `Patient` at `line=180, ms=100`).
   - Directly measures 4 PPS compliance (`mean_ms`, `max_ms`, `> 250 ms` rate) and the speedup of `Cheap Patient` over `USUAL` `Patient`.

## 3. Pre-Registered Interpretation Criteria

- **Go (4 PPS Always-On Tail Upgrade)**: `cheap_tilt135_36` improves $\text{Tail}_{0.72}$ over `steady_36` with 95% CI strictly `< 0` (lower = better tail), while staying within 4 PPS latency (`<= 1.0% > 250 ms` at `ms=100`).
- **No-Go**: If `cheap_tilt135_36` degrades **both** mean pieces (95% CI `> 0`) AND $\text{Tail}_{0.72}$ (point estimate `>= 0`).
- Otherwise report as **Inconclusive / Borderline** (including exact mean-vs-variance tradeoff if `std(L)` increases).

# Frozen Protocol: Zero-Extra-Cost Full-Net SOFT Tail-Spread + Linear Steady (`soft_spread_96`) vs `#430 all-in` at 4 PPS (`<=165`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/soft-steady-4pps`
- **Base Commit**: `1c57d4a4b33322d4212a559ba7dd59fc7385a22c` (after `#455`)
- **Date (UTC)**: 2027-01-02
- **Open `critical:correctness` alerts checked pre-freeze**: `[]` (0 open)

## 1. Research Question & Hypothesis

In `#455`, unbiased Guided SMC showed that `#430 all-in` (`WideV2 + even + fill + Steady(cap=80) + aim(165)`) already achieves `P(<=165) = 1.829e-4 (±21%)` purely through linear mean optimization (`T=0`), while replacing `Steady` with nonlinear `Cheap Luck` (`lite.bin + exp(-1.35 * c)`) degraded `P(<=165)` to `0.603× [0.357, 1.050]` because exponential tilting amplifies `lite.bin` approximation errors.

**Hypothesis**: Decomposing lucky price into (1) **linear luck-subtracted mean** estimated by `#411 Steady` on `lite.bin` (robust, no nonlinear distortion) PLUS (2) **pure full-`net.bin` tail-spread** $\Delta S_i = 0.5 \cdot \gamma_c \big[(\text{price}_{1.35,\text{96w}}(i) - \text{mean}_{\text{96w}}(i)) - (\text{price}_{1.35,\text{96w}}(0) - \text{mean}_{\text{96w}}(0))\big]$ extracted at zero extra wall-clock cost from 96 Funnel worlds (`192->128->96->64->48`, `FINAL=24`, `#285/5ebffe45` `COEF_135[c][3]`) after `expected <= 177` (`soft_spread_96`) will increase real 100L `P(<=165)` over `#430 all-in` at identical 4-PPS latency, and strictly outperform standalone `SOFT` without `Steady` (`soft_only_96`).

## 2. Pre-Freeze Verification & Dev Evidence (24 Dev Seeds `2027010200..2027010223` Only)

1. **Rule & Determinism Checks**:
   - `cargo test --release -p blockfish --features convert-study --lib`: `85 / 85` passed.
   - `tail_cheap_luck --verify`: `#265` parity `plain(7846402816084111374) == 184` locks; bit-exact `1t == 4t` SMC determinism verified for both `soft_spread_96` and `soft_only_96`.
2. **Dev Calibration (325 aligned midgame boards, independent 16-future `USUAL` `T=1.35` truth, `research/soft_steady_4pps/dev_wishes_422.tsv`)**:
   - Search speed (4t midgame): `48w_wide = 102.3 ms`, `96w_funnel = 103.8 ms` (`+1.5 ms`), `192w_funnel = 194.8 ms`.
   - Pure tail-spread correlation with true independent `USUAL` spread across `1,002` candidate pairs: `r = +0.234` (`96w`), `corr(price_96w, true_price) = +0.739`.
   - Dev lucky (`T=1.35`) & mean (`T=0`) gains over `48w_base`:
     - `allin (48w + Steady c80)`: Lucky `+0.98% [+0.25, +1.78]`, Mean `+0.91%`, Plays `21.3`.
     - `soft_only_96 (96w COEF_135, 0 trials)`: Lucky `+0.61% [-1.03, +2.06]`, Mean `+0.34%`, vs `allin`: `-0.37%`.
     - `soft_spread_96 (96w PureSpread s=0.5 + Steady c80)`: Lucky **`+2.02% [+0.62, +3.56]`**, Mean **`+1.02%`**, vs `allin`: **`+1.04% [+0.04, +2.16]`**, Plays `22.2` (broad flat plateau across `scale ∈ [0.40, 0.75]`).
3. **Exclusive-CPU 4-Thread Latency (`research/soft_steady_4pps/dev_latency_4g.csv`, 4 dev games)**:
   - `allin`: `105.4 ms/lock`, `p95 = 242.6 ms`, `>250ms = 33/742 (4.4%)`.
   - `spread_96_s05_c80_all` (worst-case always on): `106.5 ms/lock`, `p95 = 238.5 ms`, `>250ms = 32/734 (4.4%)`, `-10%` Steady plays.
   - `spread_96_s05_c36_all` (strict 4 PPS cap=36): `87.4 ms/lock`, `p99 = 184.6 ms`, `max = 214.7 ms`, **`0/741 (0.00%) >250ms`** (5.3% faster than `allin_c36`).
   - `soft_only_96_all`: `77.6 ms/lock`, `p99 = 113.7 ms`, `max = 127.0 ms`, **`0/727 (0.00%) >250ms`**.
   - Note: standalone `SoftGate::near` adds `~12.8 ms/lock` when evaluated independently of `Leave`; in live console deployment with `Leave` (`#330`) enabled, both share the exact same `Eye::plan(0.525, 32, 32)` evaluation (0 ms additional gate overhead).

## 3. Frozen Blind Experiment Design

- **Harness**: `blockfish-engine/examples/tail_cheap_luck.rs` (`GUIDE_LITE=1 GUIDE_W=16:8`, `FIT=-8.92,1.8660,1.363,0.7540,0.5299`, exact unbiased Guided SMC with Jstris 100L reject + 180° + strict Next-5).
- **Geometry**: `TARGET = 165`, `SPEC = 12:177:12`, `THREADS = 4`, `START_ARM = allin`.
- **Sample Size**: **`N = 20` brand-new OS-random blind group seeds** (drawn from `os.urandom` ONLY AFTER this freeze commit, strictly disjoint from `#455` and all dev seeds). All 20 groups will be retained and reported with zero exclusions.
- **3 Frozen Arms** (all `WideV2 + learn + even + fill + aim(165)`, sharing identical `start_arm = allin` prefix up to `line = 177`):
  1. `allin` (Baseline, `#430`): `48w Wide + Even + Fill + Steady(cap=80, ms=0) + aim(165)`.
  2. `soft_spread_96` (Primary Candidate): identical to `allin` when `expected > 177` or `rem < 18` or `hold.is_none()`; when `expected <= 177 && rem >= 18 && hold.is_some()`, switches `Pilot` to `96w Funnel (192->128->96->64->48, FINAL=24)` with `record_wishes = true` and adds pure tail-spread `0.5 * COEF_135[c][3] * (dp_96w - dm_96w)` to `Steady(cap=80)`'s linear prior & posterior.
  3. `soft_only_96` (Ablation): same `line = 177` gate and `96w Funnel` search, selects directly via `#285/5ebffe45` `COEF_135` (`scale = 1.0`) and skips `Steady` trials after `line = 177`.

## 4. Pre-Registered Primary Metric, Predictions & Go/No-Go Criteria

- **Primary Metric**: Unbiased paired ratio `R_primary = P(soft_spread_96 <= 165) / P(allin <= 165)` across all 20 frozen groups, with 20,000-draw group-level paired bootstrap 95% CI.
- **Secondary Metrics**:
  - `R_ablation = P(soft_only_96 <= 165) / P(allin <= 165)` and `P(soft_spread_96 <= 165) / P(soft_only_96 <= 165)`.
  - Deeper thresholds `<=164`, `<=163`, `<=162`.
  - Sensitivity checks: first-10 vs last-10 halves, LOO range, drop-top-3 sensitivity, group ESS, post-line `s/lock`, switch/call/play rates, noise, and `boxed` topout count.
- **Pre-Registered Predictions**:
  - `allin`: `P(<=165) ≈ 1.8e-4` (replicating `#455`'s `1.83e-4`).
  - `soft_spread_96 / allin`: point estimate **`~1.25×`** (expected range `1.10×–1.40×`).
  - `soft_only_96 / allin`: point estimate **`~0.95×`** (expected range `0.80×–1.10×`, weaker than `soft_spread_96` because dropping `Steady` loses linear mean accuracy).
- **Decision Criteria**:
  - **Go (Confirmed 4-PPS Tail Gain)**: 95% CI lower bound of `R_primary > 1.00`, positive in both halves, and LOO min `> 1.00`.
  - **Promising / Expand Sample**: `R_primary >= 1.15` with CI crossing `1.00` and consistent halves/LOO (may pre-register an expansion wave or report honestly as promising-but-inconclusive).
  - **No-Go / Null**: 95% CI upper bound `< 1.00`, OR `R_primary < 1.05` (no meaningful gain over `#430 all-in`).

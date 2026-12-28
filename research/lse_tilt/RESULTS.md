# Zero-Cost 4-PPS Exact Log-Sum-Exp Risk-Tilting (`lse-risk-tilting`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/lse-risk-tilting`
- **Base commit**: `f0aeb7da79b5af30c3583c7c7f73c47599aa45be` (`origin/main`, includes #233 `eg_w48_h12`)
- **Pre-blind freeze commit**: `f55e64740eaf92efd8226215b9f28048ef66580d`
- **Correctness verification (#265)**: Runs exclusively via shipped `Engine::new(Strategy::WideV2)` + `sample(4, 4)` + `learn()` + `decide(&obs, None)` (official Jstris-180 rules). Mandatory runtime assertion verified `shipped(7846402816084111374) == 184` (`0` topouts) and `fun_base == fun_T0 == 184`.

---

## 1. Motivation & Method

Motivated by Opus's [#271](https://github.com/jush0147/DigKiwi/issues/271) finding that god-run optimal moves minimize the exponential risk-seeking price $-\frac{1}{T}\ln\mathbb{E}[e^{-Tc}]$ ($T = 1.67$) rather than the mean $\mathbb{E}[c]$, we test whether **exact Log-Sum-Exp (LSE) aggregation directly over `wide_v2_48_net`'s 48 post-`net.bin` world costs** can capture part of this left-tail gain at **zero extra compute cost** inside 4-PPS:

$$U_T(i) = \frac{1}{T}\ln\left(\frac{1}{W}\sum_{w=1}^{W} e^{-T \cdot \Delta_{w, i}}\right), \qquad \Delta_{w, i} = \frac{c_{w, i} - \text{anchor}}{1000.0}$$

- Unlike #114 (`self.tilted`, tested before `leaf.bin`/`net.bin` and weighting truncated regret by `exp(-1.1 * top_w)`), $U_T(i)$ applies exact exponential certainty-equivalent pricing directly to each root move's own post-`net.bin` cost $c_{w, i}$ (capped at `top_w + MARGIN` for pruned roots, matching stock `kite.rs`).
- At $T \to 0$, $U_0(i)$ reduces algebraically to stock `wide_v2_48_net`'s linear regret mean (verified identical on seed `7846402816084111374`: `184 == 184`).
- Active only in mid-game (`rem > 12`); endgame (`rem <= 12`) remains identical #233 `eg_w48_h12`. All variants share `#246 funnel (192→48, F=24)` for fast `~52 ms/lock` throughput.

---

## 2. Stage 1 — 10-Game 5-Way Temperature Screen (`screen_10.csv`)

| Variant | $T$ | Mean $\mu$ | SD $\sigma$ | Min | `≤175` | `ms/lock` | `>250ms` | Topouts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `fun_Tm05` | −0.50 | 185.100 | 3.48 | 180 | 0 | 52.3 | 0 | 0 |
| `fun_base` | 0.00 | 183.100 | 3.98 | 177 | 0 | 51.8 | 0 | 0 |
| `fun_T05` | +0.50 | 184.600 | 4.88 | 177 | 0 | 50.8 | 0 | 0 |
| `fun_T10` | +1.00 | 183.600 | 6.13 | 175 | 1 | 52.5 | 0 | 0 |
| `fun_T167` | +1.67 | 182.800 | 4.57 | 176 | 0 | 50.4 | 0 | 0 |

Selected `fun_T10` ($T = +1.00$) and `fun_T167` ($T = +1.67$) against `fun_base` ($T = 0$) for frozen `N = 96` 3-way blind testing (`f55e647`).

---

## 3. Stage 2 — Frozen `N = 96` 3-Way Paired Real-100L Blind Benchmark (`f55e647`, 288 Games)

All 96 fresh OS-random seeds retained in [`blind_96_all.csv`](blind_96_all.csv), reproduced via `python3 research/lse_tilt/analyze.py`:

| Variant | Comp | Mean $\mu$ | SD $\sigma$ | Min | `p10` | `≤175` | `≤172` | `≤170` | `ms/lock` | `>250ms` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `fun_base` ($T=0$) | 96/96 | 183.458 | 5.22 | 169 | 176.0 | 8 | 1 | 1 | 52.5 | 0 |
| **`fun_T10`** ($T=1.00$) | **96/96** | **183.021** | **5.68** | **167** | **175.0** | **10** | **2** | **2** | **51.4** | **0** |
| **`fun_T167`** ($T=1.67$) | **96/96** | **183.208** | 5.30 | **167** | 176.0 | **9** | **2** | **2** | 52.9 | **0** |

### Paired Comparisons vs `fun_base` (`N = 96`)

| Variant | Mean Diff (`tilt - base`) | 95% Bootstrap CI | Perm `p` | W / T / L | SD Diff (`95% CI`) |
|---|---:|---:|---:|---:|---:|
| `fun_T10` | **−0.438 ± 0.619** | `[−1.69, +0.77]` | 0.4863 | **45 / 14 / 37** | `+0.46 [−0.50, +1.46]` |
| `fun_T167` | **−0.250 ± 0.653** | `[−1.53, +1.03]` | 0.7194 | **50 / 4 / 42** | `+0.08 [−1.04, +1.28]` |

### Empirical Exponential God-Run Ratio $\mathbb{E}[e^{-\theta P_{\text{tilt}}}] / \mathbb{E}[e^{-\theta P_{\text{base}}}]$

| $\theta$ | `fun_T10` (`95% CI`) | `fun_T167` (`95% CI`) |
|---:|---:|---:|
| 0.25 | `1.37× [0.92, 2.19]` | `1.30× [0.67, 2.40]` |
| 0.50 | `2.71× [0.95, 12.47]` | `2.96× [0.27, 15.99]` |
| 0.80 | `5.48× [1.00, 138.42]` | `6.53× [0.06, 172.92]` |
| 1.07 | `9.28× [1.00, 1128.93]` | `11.12× [0.01, 1387.54]` |

*(Note: at $\theta \ge 0.80$ on `N = 96`, empirical $e^{-\theta P}$ is dominated by the 1–2 minimum games `167` vs `169`; treat as exploratory only.)*

---

## 4. Verdict & Next Step

- **Verdict**: **Zero-cost, zero-regression, directionally favorable left-tail signal — not yet statistically confirmed at `N = 96`**.
  - Every indicator for `fun_T10` ($T = 1.00$) leans favorable (`mean −0.44`, `45W/14T/37L`, `SD +0.46`, `p10 176→175`, `min 169→167`, `≤175: 8→10`, `≤170: 1→2`, `0` topouts, `0` `>250ms`, `51.4 ms/lock`), with zero mean penalty.
  - However, all 95% CIs at `N = 96` still touch/straddle 0 (or 1.0×), so a larger evaluation (e.g., Opus's #271 6,456-board god-run exam or `N = 1,000+` cloud real-100L games) is needed to confirm whether 4-PPS exact LSE tilting captures a real god-run edge without slow rollouts.

---

## 5. Reproducibility

```bash
# Reproduce all N=96 statistics (pure Python 3 stdlib)
python3 research/lse_tilt/analyze.py

# Verify shipped Engine parity & re-run 3-way paired real-100L blind benchmark
cargo build --release --manifest-path blockfish-engine/Cargo.toml \
  --features "convert-study block-stacker" --example lse_tilt_bench
./target/release/examples/lse_tilt_bench --verify --mode blind --n 96 --variants fun_base,fun_T10,fun_T167
```

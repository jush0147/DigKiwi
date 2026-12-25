# Auditing Legacy Voting & Horizon Constants (`PRIOR`, `MARGIN`, `horizon`) under `leaf.bin + net.bin`

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/vote-audit` (base `origin/main` @ `6e063dc6666e70b3d832d9a09db8944c9f7381cf`)
- **Status**: Frozen before blind seed draw (`critical:correctness` alerts affecting engine/eval: 0; #146 is scoped strictly to #134's omniscient bag-composition claim)
- **Scope**: Pure CPU, strict legal Next-5 + 9/3, zero weight-file changes, zero runtime overhead.

---

## 1. Dev Screening (`1001..1024`, `N = 24`, `wide_v2_12_net`)

All three legacy constants (`PRIOR = 15`, `MARGIN = 1100`, `horizon = 10`) in `kite.rs` were tuned before `leaf.bin + net.bin` (#113). Single-axis dev screening on 24 seeds (`dev_24.jsonl`):

| Arm | Mean | vs `base` | W / T / L | 1t Wall (s) |
|---|---:|---:|---:|---:|
| `base` (`PRIOR=15, MARGIN=1100, H=10`) | 182.625 | — | — | 19.83 |
| **`prior_5`** (`PRIOR=5`) | **182.083** | **−0.542** | **13 / 4 / 7** | 18.71 |
| `margin_2000` (`MARGIN=2000`) | 182.500 | −0.125 | 7 / 12 / 5 | 20.02 |
| `margin_3500` (`MARGIN=3500`) | 182.875 | +0.250 | 10 / 6 / 8 | 20.97 |
| `prior_0` (`PRIOR=0`) | 183.458 | +0.833 | 9 / 3 / 12 | 19.22 |
| `horizon_12` (`H=12`) | 183.667 | +1.042 | 11 / 2 / 11 | 24.76 |

Only `prior_5` (`PRIOR = 5` instead of `15`, reducing the `depth == shared` non-`net` prefix prior weight from 13.0% to 4.8% while retaining regularization) showed a clear dev signal at zero runtime cost.

---

## 2. Frozen Blind Test (`N = 128` Brand-New OS-Random 64-Bit Seeds)

- **Arms**: `base` (`PRIOR = 15`) vs `prior_5` (`PRIOR = 5`), `wide_v2_12_net` (`samples = 1`, 256 full 100L games).
- **Primary metric**: Paired mean diff `prior_5 - base` with 95% bootstrap CI (10,000 resamples, fixed seed `20261224`).
- **Decision criterion**:
  - **Positive**: 95% CI upper bound `< 0` -> warrants `samples = 4` (`wide_v2_48_net`) large-batch confirmation.
  - **Negative / Null**: 95% CI includes 0 (or lower bound `> 0`) -> conclude legacy `{PRIOR=15, MARGIN=1100, H=10}` remain well-calibrated under `leaf.bin + net.bin`.

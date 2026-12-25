# Auditing Legacy Voting & Horizon Constants (`PRIOR`, `MARGIN`, `horizon`) under `leaf.bin + net.bin`

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/vote-audit` (base `origin/main` @ `6e063dc6666e70b3d832d9a09db8944c9f7381cf`)
- **Freeze commit**: `770f9ac2d94bbe91b6f22f6bfa58560ffd179a4b` (`PLAN.md`, `run_vote_audit.py`, `dev_24.jsonl`)
- **Blind seed draw commit**: `2d5950d30231a199e669abf869390bcff002ef2a` (`blind_seeds_128.txt`, 128 fresh OS-random 64-bit seeds)
- **Correctness alerts checked**: Start, pre-freeze, and pre-publish (`critical:correctness`: only #146 open, scoped strictly to #134's omniscient bag-composition claim; 0 alerts affecting engine or evaluation).
- **Verdict**: **Negative / Null (`result:negative`)** — legacy constants `{PRIOR = 15, MARGIN = 1100, horizon = 10}` remain well-calibrated under `leaf.bin + net.bin`.

---

## 1. Motivation & Hypothesis

In `src/ai/kite.rs`, three core search/voting constants were originally tuned before `leaf.bin + net.bin` (#113):
- `PRIOR = 15` (weight of the non-`net` `depth == shared` prefix score in root voting, i.e., `15 / (100 + 15) = 13.0%` prior weight)
- `MARGIN = 1100` (world-level score margin for counting a move as near-optimal)
- `horizon = 10` (imagination depth; `shared = 5` legal Next-5 + `5` imagined pieces)

We hypothesized that because `net.bin` substantially improves world-end leaf evaluation, the legacy `PRIOR = 15` regularization (which relies on the `leaf.bin`-only shared prefix) might now dilute `net.bin`'s signal, or `MARGIN` / `horizon` might be miscalibrated.

---

## 2. Dev Screening (`1001..1024`, `N = 24`, `wide_v2_12_net`)

Single-axis sweep on 24 dev seeds (`dev_24.jsonl`, `samples = 1`, 1 thread/game):

| Arm | Mean | SD | Min | `<=175` | vs `base` | W / T / L | 1t Wall (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base` (`PRIOR=15, MARGIN=1100, H=10`) | 182.625 | 5.830 | 169 | 4 | — | — | 19.83 |
| **`prior_5`** (`PRIOR=5`) | **182.083** | 6.358 | **166** | 4 | **−0.542** | **13 / 4 / 7** | 18.71 |
| `margin_2000` (`MARGIN=2000`) | 182.500 | 6.528 | 167 | 6 | −0.125 | 7 / 12 / 5 | 20.02 |
| `margin_3500` (`MARGIN=3500`) | 182.875 | 6.271 | 171 | 6 | +0.250 | 10 / 6 / 8 | 20.97 |
| `prior_0` (`PRIOR=0`) | 183.458 | 5.993 | 174 | 3 | +0.833 | 9 / 3 / 12 | 19.22 |
| `horizon_12` (`H=12`) | 183.667 | 6.552 | 170 | 4 | +1.042 | 11 / 2 / 11 | 24.76 |

Dev screening ruled out `prior_0` (`+0.833`), `horizon_12` (`+1.042`, +25% wall time), and higher `MARGIN` (`-0.125` / `+0.250`). Only `prior_5` (`PRIOR = 5`, reducing prefix prior weight from 13.0% to 4.8%) showed a dev improvement (`−0.542`, 13W/4T/7L) at zero CPU cost and was frozen for blind testing.

---

## 3. Frozen Blind Generalization (`N = 128` Fresh OS-Random Seeds, 256 Games)

Evaluated `base` (`PRIOR = 15`) vs `prior_5` (`PRIOR = 5`) on `blind_seeds_128.txt` (`wide_v2_12_net`, `samples = 1`, 4 parallel single-threaded workers, `blind_128.jsonl`, `blind_summary.json`):

| Arm | Mean | SD | Min | `<=175` | vs `base` (95% Bootstrap CI) | W / T / L | 1t Wall (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base` (`PRIOR=15`) | **183.8281** | 4.5681 | 175 | 5 | — | — | 19.85 |
| `prior_5` (`PRIOR=5`) | 184.4531 | 4.8487 | 173 | 5 | **+0.6250 [−0.2188, +1.4766]** | 44 / 28 / 56 | 20.11 |

- **Paired difference (`prior_5 - base`)**: `+0.6250` pieces (`SE = 0.4320`, 95% bootstrap CI `[−0.2188, +1.4766]`, 10,000 resamples with seed `20261224`).
- **Per-seed record**: `prior_5` won 44, tied 28, and lost 56 seeds (44W / 28T / 56L).

---

## 4. Conclusions

1. **Dev signal did not generalize**: `prior_5`'s `−0.542` gain on 24 dev seeds reversed to `+0.625 [−0.219, +1.477]` (44W/28T/56L) on 128 fresh blind seeds.
2. **`PRIOR = 15` regularization is still load-bearing**: Combined with `prior_0` (`+0.833` on dev), lowering or removing the `depth == shared` prefix prior degrades piece count. With `12` sampled worlds (`samples = 1`), the 13.0% prefix prior actively stabilizes voting against finite-world sampling variance rather than diluting `net.bin`.
3. **No change to `main` warranted**: Legacy `{PRIOR = 15, MARGIN = 1100, horizon = 10}` remain well-calibrated under `leaf.bin + net.bin`; no `samples = 4` follow-up is warranted.

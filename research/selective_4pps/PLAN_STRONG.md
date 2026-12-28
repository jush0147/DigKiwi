# Pre-Registered Plan: Inner + Settle Strength Test (`strong_2step`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/selective-4pps-mcopt` (continuing from `c402bed`)
- **Correctness alerts checked before freeze**: Only `#146` open (`#265` closed). Shipped `Engine::new(Strategy::WideV2)` with mandatory `--verify` (`shipped(7846402816084111374) == 184`).

## 1. Hypothesis

In #284 (confirmed by Opus at `3,024` real 100L pairs: `−0.271 [−0.469, −0.069]` pieces, `182.944` vs `183.215`), `sel_v2` achieved `+0.33%` on the 3,206-board exam (`111W` `+0.75%` vs `84L` `−0.42%`). Increasing outer worlds (`mc24_2step`: `+0.03%`), horizon (`mc16_3step`: `−0.05%`), or candidates (`sel_v3`: `+0.01%`) yielded negligible incremental gains.

This tests the last remaining axis: **inner player & terminal settle quality** (`STRONG_2STEP_SPEC`: `steps=2, worlds=12, inner=128/8/44/h8/F12, settle=160/6/72/h10/F16`, same `gap <= 250`, `rem > 14`, `mean_diff + 0.5*gap < 0`).

## 2. Pre-Registered Predictions & Criteria (Written Before Any Graded Run)

- **Prediction**: If inner/settle bias was the main bottleneck of `sel_v2`'s `84` losses, `strong_2step` should jump by **`>= +0.10%`** over `sel_v2` (to `>= +0.43%` vs `fun_base`). If inner/settle is also saturated (`< +0.08%` over `sel_v2`), then 2-step 4-PPS selective rollouts are definitively saturated around `+0.33%–+0.36%` (`sel_v2`).
- **Go criterion**: `strong_2step` beats `sel_v2` head-to-head by `>= +0.10%` with 95% CI strictly `> 0`.

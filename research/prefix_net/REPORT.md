# Shared-Prefix Dense-Net Reranking (`prefix-net`): Negative Result (−0.016 Pieces [−0.91, +0.87] on 128 Paired Blind Seeds)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/prefix-net` (base `origin/main` @ `6e063dc6666e70b3d832d9a09db8944c9f7381cf`)
- **Freeze commit**: `b9f0771ce3e443a14513907d808ea126d2cc54ec`
- **Blind seed draw commit**: `94e6d12f8d75f87eca8ba8ff0de2f448df94d2cd` (128 fresh OS-random 64-bit seeds, 0 overlap with historical seeds)
- **`critical:correctness` open alerts**: 1 (#146, scoped strictly to #134's omniscient bag-composition claim; 0 alerts affecting engine/eval)
- **Result**: **Negative (`result:negative`)** — frozen blind criterion failed; stopped per `PLAN.md` without burning further compute.

---

## Executive Summary

We tested whether reranking the shared prefix beam (`<= 768` boards at `depth == shared`) **once per lock** with `net.bin` (parallelized across 4 chunks via `spread()`, 100% thread-count deterministic, costing only `+3.70 ms / +3.5%` on 4 threads in 8-seed dev probing) improves full-game 100L piece count by upgrading the `768 -> 256` survivor cut and the `PRIOR = 15` prefix bonus from `leaf.bin`-only to `leaf.bin + net.bin`.

Although the tiny 8-seed dev probe happened to look favorable (`-1.625`, 4W/1T/3L), the **frozen `N = 128` paired blind test (256 full 100L games, `wide_v2_12_net`, 0 topouts)** returned a **clean null result**:

| Arm (`wide_v2_12_net`, `N = 128`) | Games | Topouts | Mean Pieces | SD | Best | <=175 |
|---|---:|---:|---:|---:|---:|---:|
| `base` (`main` `6e063dc`) | 128 | 0 | **183.9297** | 4.52 | 172 | 5 |
| `prefix_net` (+ `net.bin` at `depth == shared`) | 128 | 0 | **183.9141** | 4.77 | 173 | 5 |

- **Paired difference (`prefix_net - base`)**: **`-0.0156 [-0.9062, +0.8672]`** (`SE = 0.464`, `51W / 29T / 48L`, 10,000-resample bootstrap, seed `20261224`).

---

## Takeaway

1. **Consistent with Opus #137**: Just as widening the beam `8x` to rescue dropped continuations showed no clear full-game gain, upgrading the `768 -> 256` shared-prefix cut and `PRIOR = 15` bonus from `leaf.bin` to `leaf.bin + net.bin` yields no measurable gain (`-0.016 +/- 0.464`). `leaf.bin` already retains the winning continuations inside the top 256 at `depth == shared`, and final-layer `net.bin` reranking dominates move selection.
2. **Recommendation**: Do **not** merge `prefix-net`; keep the shared prefix `leaf.bin`-only.
3. **Artifacts**: [`PLAN.md`](PLAN.md), [`blind_seeds_128.txt`](blind_seeds_128.txt), [`strength_128.jsonl`](strength_128.jsonl), [`summary.json`](summary.json), [`run_blind.py`](run_blind.py).

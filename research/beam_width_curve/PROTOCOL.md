# Beam-Width & Leaf `FINAL` Saturation Map on `V2 Wide 48 Net` — Pre-Registration Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/beam-width-final-curve` (`origin/main` `80c9f57a`)
- **Correctness Check**: Checked open `critical:correctness` issues prior to freeze (only `#146`, unrelated).
- **Shipped Parity Check (`#265`)**: `shipped(7846402816084111374) == 184 locks (dug=100, top_out=false)` verified; `cargo test --release --lib` 66/66 passed.

## 1. Scientific Question

Completing the 4-axis clairvoyant search saturation map of `V2 Wide 48 Net` (alongside `#324` worlds `48→96` and `#325` horizon `H=6..14`):
1. **Leaf `net.bin` Truncation (`FINAL = 64 → 256`)**: Does `layer.truncate(64)` before `net.bin` discard valuable moves ranked `#65..#256` by `predict + leaf`, or is `FINAL = 64` already saturated?
2. **Beam Width Scaling (`(w, width, FINAL) = 0.5× → 1.0× → 2.0×`)**: Is `V2 Wide 48 Net` (`768 / 256 / 64`) already beam-width saturated, or does doubling beam width to `(1536, 512, 128)` (feasible within Jstris gravity budget) gain Mean-Pace or `T = 156` LSE tail?

## 2. Frozen Arms & Evaluation

All 3 arms evaluated on ALL `2,422` choice boards of the frozen exam (`decisions.tsv.gz` + `main.csv`, graded via `grade_exam_ref.py` for Mean-Pace `%`, `T=1.67` LSE Tail `%`, and seed-clustered 95% bootstrap CIs):
- `narrow_half`: `(w=384, width=128, FINAL=32)` (`0.5×`)
- `shipped`: `(w=768, width=256, FINAL=64)` (`1.0×` baseline)
- `final_256`: `(w=768, width=256, FINAL=256)` (zero pre-`net.bin` truncation)
- `wide_2x`: `(w=1536, width=512, FINAL=128)` (`2.0×`)

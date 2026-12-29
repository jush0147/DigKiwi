# Board Tail-Value Heterogeneity & `net.bin` Reducible Error Audit — Pre-Registration Protocol

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/tail-value-heterogeneity`
- **Base Commit**: `80c9f57a94ba6cb16e5a27436a9f6639163487f6` (`origin/main`)
- **Correctness Check**: Checked open `critical:correctness` issues prior to freeze (only `#146`, unrelated).
- **Shipped Parity Check (`#265`)**: `shipped(7846402816084111374) == 184 locks (dug=100, top_out=false)` verified; `cargo test --release --lib` 66/66 passed.

## 1. Scientific Question

Opus `#351` proved that board value mixes out within ~9 rows (`r = +0.003`), while explicitly noting:
> *"盤面好壞用的是 V2 Wide 的平均價錢，看不出『特別接得住好運』這類差別。"*

Meanwhile, `#335` and `#341` showed that heuristic board shaping and wider single-step shortlists cannot break `V2 Wide 48 Net`'s `T = 156` ceiling. Before investing GPU/Colab compute into training a dedicated **Tail-Value Neural Network (`Tail-Net`)** vs a stronger **Mean-Value Neural Network (`Mean-Net`)**, we directly measure two fundamental quantities on real steady-state boards `s`:

1. **Pure Tail-Catching Heterogeneity (`Δ_tail(s; θ) = V_tail(s; θ) - V_mean(s)`)**:
   Does the conditional lucky-streak upside of a board (`V_tail(s; θ) = (1/θ) ln E[exp(θ · G) | s]` at `θ = 1.35` and `θ = 1.67`, minus `V_mean(s) = E[G | s]`) actually vary meaningfully across real steady-state boards `s`? Or is `V_tail(s) ≈ V_mean(s) + const` (`ρ_true(V_mean, V_tail) ≈ 1`)?
2. **`net.bin` (`predict + cap + leaf + net`) Reducible Bayes Error on Real 10-Lock Play**:
   What is the exact de-noised `R²_true` and reducible Bayes MSE of `V2 Wide`'s static board evaluation on 10-lock real non-clairvoyant play (`V_mean` and `V_tail`), and do visible board features — especially deeper visible holes `holes[4..g]` that `net.bin` never reads — predict the residual?

## 2. Pre-Registered Blind Protocol

- **Boards**: `N = 128` fresh OS-random 64-bit seeds drawn AFTER this freeze commit. Each seed plays official Jstris 100L with `V2 Wide 12w (256, 88)` until `dug == 50` (`rem == 50`).
- **Continuations**: For each board `s`, resample `M = 64` independent unseen futures via `Stacker::resample_unseen` (preserving exact visible board, Hold, Next-5, bag phase, and all visible garbage holes) and play `H = 10` real non-clairvoyant locks using `V2 Wide 12w (128, 44)` (`#285`/`#332` follower). Terminal progress `G_f = dug_delta - eval_full_cost(end_obs)`.
- **Unbiased Split-Half De-noising**: Partition the 64 independent futures into disjoint halves `A (0..32)` and `B (32..64)`. Compute unbiased signal variance `Var_true(X) = Cov(X_A, X_B)`, signal SD `SD_true(X)`, de-noised correlation `ρ_true(V_mean, V_tail)`, and de-noised `R²_true` / reducible Bayes MSE with 10,000-resample board bootstrap 95% CIs.
- **Decision Criterion**:
  - If `SD_true(Δ_tail(s; 1.67)) >= 0.15` rows (with lower 95% CI > 0) and `ρ_true(V_mean, V_tail) < 0.97`, a dedicated **Tail-Net** has real, exploitable signal beyond `Mean-Net`.
  - If `SD_true(Δ_tail(s; 1.67)) < 0.10` rows or `ρ_true(V_mean, V_tail) > 0.98`, board-level tail-catching heterogeneity is negligible and leaf-level value learning should focus on **Mean-Net** (or multi-step search), not a separate Tail-Net.

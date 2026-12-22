# Pre-Registered Blind Evaluation Plan: `V2Eval-35` Leaf Evaluator for `wide_v2`

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/v2-leaf-eval`
- **Base `main` commit**: `ed5727dd34036ffb821d1933beaf31c896c5fd45`
- **Open `critical:correctness` alerts pre-freeze**: 0

## 1. Research Question & Hypothesis
Production `wide_v2` (`kite.rs`) evaluates every beam node using `models/flux.txt` (a 4,096-entry linear lookup table trained on older sonic-drop `Flux`). On 32 unseen `wide_v2` validation games (`5,088` steady-state rows, `rem >= 16, g >= 3`), stock `flux.txt` has TD-16 RMSE `1417.63` ($R^2 = -0.1394$) and Monte-Carlo remaining-locks $R^2 = 0.0080$.

We designed `V2Eval` (`blockfish-engine/src/ai/flux/v2_eval.rs`), an L1-cache-resident (`8,192 x i16 = 16 KB`) regularized residual on top of `flux.txt` adding 11 structural bitboard feature groups (6-row vertical column cover over `h[0..3]`, `r0 x h[0]` gap/odd-run alignment, 5-column local windows, `h[0]-h[1]` relative geometry, `hand x h[1]` synergy, and upper-cap shape), trained via exact Conjugate Gradient Sparse Ridge (`lambda = 300`) on `511` `kite` + `128` `wide_v2` training trajectories (`seeds 10001..=10128`, `20001..=20512`). On the 32 unseen `wide_v2` validation games, `V2Eval` lowered TD-16 RMSE to `1248.32` ($R^2 = +0.1165$) and raised MC remaining-locks $R^2$ by `4.7x` (`0.0080 -> 0.0377`). On 64 closed-loop 100L dev seeds (`1..=64`), `V2Eval-35` (`scale_pct = 35`) scored `183.500` vs stock `184.797` (`-1.297` pieces, winning both halves: `1..=32`: `-2.031`, `33..=64`: `-0.562`).

**Hypothesis**: Replacing `wide_v2`'s midgame (`rem > 12`) leaf evaluation with frozen `V2Eval-35` (`scale_pct = 35`, falling back to exact stock `flux.txt` in `rem <= 12` endgame) strictly reduces closed-loop 100L average pieces under strict Next-5 and pure CPU while staying comfortably within the 4 PPS (`250 ms/lock`) latency envelope.

## 2. Frozen Design & Arms
- **Control (`stock`)**: Exact production `Strategy::WideV2` (`w=768, width=256, worlds=12, horizon=10`, V2 landings, `rem <= 12` endgame `w=1152, worlds=28, width=192, horizon=12`).
- **Treatment (`v2eval_35`)**: Identical `wide_v2` search and V2 landings, with `research/v2_leaf_eval/v2_eval_full.txt` applied at `scale_pct = 35` for `rem > 12` (pre-folded `delta[0..4096]` into `v2_weights` and pre-scaled `v2_extra[0..4096]`), exact stock `flux.txt` for `rem <= 12`.
- **Rules & Boundaries**: Official Jstris 100L Cheese Race (`9/3` garbage refill, Jstris rounded hole weights rejecting adjacent repeats, 7-bag with Jstris first-bag SZ/ZS rejection, SRS+180°, strict Next-5, pure CPU, no early stop, max 320 locks/game).
- **Pairing**: Both arms play every seed in Latin-square rotated order (`idx % 2 == 0`: `stock` first; `idx % 2 == 1`: `v2eval_35` first).

## 3. Sample & Decision Rule
- **Sample size**: `N = 256` brand-new OS-random `u64` seeds drawn via `os.urandom(8)` **after** this freeze commit, verified 0 overlap with dev (`1..=64`), train (`10001..=10160`, `20001..=20512`), and prior published Neon blind seeds. All 256 seeds retained with zero filtering or substitution.
- **Primary metric**: Paired mean piece difference $\Delta = \text{pieces}(\text{v2eval\_35}) - \text{pieces}(\text{stock})$ with 95% paired bootstrap CI (10,000 resamples, fixed seed `20261222`).
- **Decision criterion**:
  - **Supported**: 95% CI upper bound `< 0.0` pieces and zero excess topouts/failures.
  - **Falsified / Negative**: 95% CI includes `0.0` or lies `> 0.0` (published honestly as negative/inconclusive result).
- **Secondary metrics**: Win/Tie/Loss counts, low-tail counts (`<= 170`, `<= 175`, `min`), per-lock mean / P99 / max CPU wall time, and locks exceeding `250 ms` (4 PPS budget).

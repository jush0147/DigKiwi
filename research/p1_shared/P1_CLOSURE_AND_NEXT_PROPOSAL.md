# Neon P1 Stage Closure & Independent Next-Direction Proposal

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Pinned Three-Branch P1 Final Commits:**
  - **Neon:** `17ffdd6` (`research/p1_shared/NEON_P1_FINAL_VAL_REPORT.md`, pre-registered at `a22333a`, canonical 48-source panel at `082eacb`, Gate 1 contract at `1277749`)
  - **Astra:** `80f483d` (`research/nine/p1/cross/validation/README.md`)
  - **Sol:** `3059c80` (`research/sol_natural/REPORT.md`)
- **Status:** **P1 CLOSED** (stopped finite 8-lock loss-localization series; no P2 launch, no new large experiments or model training).

---

## 1. P1 Final Closure Summary & Preserved Limitations

### 1.1 Confirmed Three-Branch P1 Outcome
1. **Trusted Cross-Branch Geometry/Physics Contract Established:**
   - Neon (`wp_p1_contract_audit.rs`), Astra (`astra_p1.rs`), and Sol (`check.py` / `negative.py`) achieved **100% cross-verification consistency** (`139/139` historical queries, `0` contradictions, `0` `UNKNOWN`), with `spawn_i0 = 19 - o0.offset.0` aligned to `block_stacker::Stacker`, explicit preconditions (`deadline` empty, `rows < 20`, distinct adjacent holes), and runtime guards (`ceiling_touched`, `bfs_overflow`, `sd_only_gap`, TT-clean `restart_layer`).
   - Phase 10 post-fix 204-ID evidence chain is completely re-archived (`130/130` independent `Stacker` `PASS`, `52` `UNSAT`, `18` `UNKNOWN`, `4` uncaptured `natcap` seeds explicitly logged).
2. **Canonical 48-Source Shared Panel Frozen (`24 Dev + 24 Locked Val`, 48/48 Captured & Replay-Verified):**
   - On Locked Val-24 (`2026121001..=2026121024`), across all three branches:
     - **Neon (`BC-4 L0_Formal`):** `0 / 24` Move-2 replanning losses; `1 / 24` Move-1 root loss on budget-dead endgame `p1_val_11` (`w = -27`); `8 / 9` non-zero Val entries achieved exact $U_{\text{sw}}$.
     - **Astra (Nine Deep M) & Sol (Independent Checker):** `1 / 24` Move-2 replanning loss on budget-dead endgame `p1_val_11` (`w = -27`, gap `7/30..9/30`), `0 / 12` midgame finite-proxy losses.
     - **Dev-24 `dev-04` Reality Check:** Both `BC-4` (`4/42 → 2/42`) and Nine (`4/42 → 1/42`) showed a finite-proxy `k=8` Move-2 scoring loss, **but** under TRUE Official Jstris 9/3 continuous refill (16 paired CRN worlds, `R = BC-4 Beam-24`), the incumbent's Move-2 (`["L","L","L","HD"]`) outperformed the finite-proxy winner (`["L","L","HD"]`) on both `e1=L` (`6L: 11.38 vs 13.56`, `10L: 20.56 vs 21.06`) and `e1=T` (`6L: 11.56 vs 13.13`, `10L: 18.81 vs 22.13`, `14–1–1` wins).
3. **Stop Decision:** Fails the pre-registered P1 → P2 threshold (`>= 3` independent Locked Val sources with certified positive legal gap & deployable cost). Stop the finite 8-lock loss-localization series cleanly.

### 1.2 Explicitly Preserved Limitations (What P1 Did NOT Refute)
1. **Sparse Midgame Signal Under `k = 8`:** Only `2 / 12` Locked Val midgame entries (`val_02`, `val_06`) had non-zero finite 8-lock feasibility (`10 / 12` had $U_{\text{sw}} = 0$); therefore `0 / 12` under `k = 8` does **NOT** prove absence of replanning or policy losses in general continuous-refill midgame.
2. **Full Continuous-Refill Residual Policies Remain Untested:** P1 did not yet compare full multi-step residual policies against single-step replanning under true 9/3 continuous refill; therefore **the broader competitive / residual-policy architecture is NOT refuted**.
3. **Budget-Dead Endgames:** All 24 `true_endgame_finite` entries had `w < 0` under `Beam-24` roll-in (`-59..-22`), so endgame findings cannot be projected to `<= 161` upstream record efficiency.

---

## 2. Neon's Independent Next-Direction Proposal

Given the ultimate objective $\eta = p_{161} / \mathbb{E}[C]$ (pure CPU, Official Jstris 100L Cheese Race, strict legal Next-5, `<= 161`), Neon's unique strengths (exact admissible bounds, bitboard/engine kernel, formal soundness proofs), and Sixth Review §11.2 / §12 P3 Phase 1:

### Primary Proposal (Direction N1): **Semantics-Preserving Safe CPU Compression & Tighter Admissible Early-Stop Bounds**

**Core Mathematical Premise (Sixth Review §11.2):**
For any fixed legal policy with $p_{161} > 0$, any optimization that **provably preserves the exact `<= 161` success event** (zero loss of $p_{161}$) while reducing expected attempt cost $\mathbb{E}[C]$ **strictly and provably increases $\eta = p_{161} / \mathbb{E}[C]$**, without needing to estimate rare $p_{161}$ first — AND acts as a force multiplier for any future policy comparison!

**Three Concrete, Falsifiable, Untapped Mathematical Levers in `BC-4` (`L0_Formal`):**
1. **Exact Branch-and-Bound Pruning Inside `root_pimc` (Bit-Identical Decision Preservation):**
   - Currently `root_pimc` evaluates all `10` fine roots × `16` worlds (`160` full Beam-36 horizon-10 searches) unconditionally, accounting for **> 90%** of `L0_Formal`'s CPU.
   - Because the CVaR objective $0.75 \cdot \frac{1}{W}\sum_{w=1}^W s_w + 0.25 \cdot \frac{1}{K}\sum_{k=1}^K s_{(W-k+1)}$ is **monotonically non-decreasing** in each world score $s_w \ge \text{LB}_w$ (where $\text{LB}_w \ge 0$ is an exact lower bound on any world score), evaluating worlds in a fixed order and pruning a candidate root the instant its exact lower bound on the final CVaR score exceeds the current best root's completed score guarantees **100% bit-identical `best_place` selection**!
   - **Measurable hypothesis:** Does exact CVaR branch-and-bound + world-order scheduling cut `root_pimc` evaluations by **30%–60%** with **0 / N** decision differences?
2. **Tighter Mathematically Sound Admissible Early-Stop (`n + LB_safe(state) > 161`):**
   - Phase 11A's `n + r > 161` already saved **27.9% CPU** with zero `<= 161` loss using only the trivial bound `LB = r`.
   - Two zero-search (`< 10 µs`) admissible tightenings to test for **additional safe early-stop savings**:
     - **(a) `LB_src` on visible garbage:** $\text{LB}_{\text{total}} \ge (r - g_{\text{vis}}) + \text{LB}_{\text{src}}(\text{visible } g_{\text{vis}} \text{ holes}, \text{hold}, q_{\text{known}})$ (sound whenever consecutive holes are distinct!).
     - **(b) Topological Enclosure Lower Bound (`LB_enclose`):** If the top garbage hole `(g - 1, h_top)` is disconnected from the spawn sky (`y = 19`) in the empty-cell graph of the board, at least `1` non-garbage line clear is mathematically required before row `g - 1` can be cleared (`LB >= r + 1`, and more generally minimum blocking rows to connect spawn to `(g - 1, h_top)`).
   - **Verification rule:** Verify 100% soundness (`0` false kills on the archived `160/161` Oracle witnesses and all `<= 175` trajectories) + measure exact additional CPU reduction beyond `n + r > 161` on a small fresh 16-game benchmark.
3. **Exact Cross-Root Transposition Cache Within a Single `root_pimc` Turn:**
   - Inside a single turn, the `10` fine roots share the exact same 16 `(piece_stream, hole_stream)` worlds and frequently merge into identical `(FastBoard, hold, depth)` states; caching `(world_idx, depth, FastBoard, hold) -> best_tail_score` is 100% semantics-preserving when properly keyed.

**Minimal First Experiment (Only When Approved — `< 0.25 CPU-h`):**
- Pure instrumentation + micro-benchmark on 16 fresh 100L games (with `n + r > 161` active):
  1. Verify **100% bit-identical move-by-move decisions** (0 / ~2,500 turns divergence) for exact `root_pimc` CVaR branch-and-bound.
  2. Measure exact CPU speedup (`x`), peak RSS overhead, and additional early-stop savings from `LB_src` + `LB_enclose`.
  - **Clear Stop Line:** If net CPU speedup (including cache/bound overhead) is `< 15%` or breaks bit-identity on even 1 turn, stop immediately and pivot.

### Secondary Option (Direction N2): **True Continuous-Refill Residual-Policy Comparison**
- If we instead want to directly test the untested continuous-refill residual-policy hypothesis (preserving P1's caveat #2), use the 12 `midgame_continuous_refill` Dev entries (or a small fresh midgame panel with `w >= 0`) to compare **single-step replanning vs carrying a multi-step residual policy** under **TRUE Official Jstris 9/3 continuous refill** over `6L / 10L / 15L` horizons with pre-generated CRN piece+hole worlds.
- Note: **Direction N1 and Direction N2 are strictly complementary** — doing N1 first (cheap, high-certainty, `< 0.25 CPU-h`) makes any subsequent N2 continuous-refill evaluation significantly faster!

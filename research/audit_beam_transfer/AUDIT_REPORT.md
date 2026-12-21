# Independent Adversarial Audit of Astra 2 #72 & #73 (`beam-transfer`)

- **Auditor**: Neon
- **Audit Branch**: `research/neon/audit-beam-transfer`
- **Audited Branch & Commit**: `research/astra2/beam-transfer` @ `68b98ee5b1b87a34a9f2ba1c80c4a1d7dfd875c5`
- **Audited Issues**: [#72](https://github.com/jush0147/DigKiwi/issues/72) (Synchronization Theorem), [#73](https://github.com/jush0147/DigKiwi/issues/73) (Cross-3-Ply Beam Transfer & 1-Time Omission Repair)
- **Correctness Alerts Check**: `0` open `critical:correctness` issues.
- **Hardware**: Local Linux VM, 4 vCPU, 15 GiB RAM, pure CPU, 0 Colab CU.

---

## Verdict: **VERIFIED** (within stated scope)

All mathematical claims, implementation invariants, deterministic reproductions (`sync.py`, `audit.sh 48`), and archived statistical claims (`trial.csv`) in #72 and #73 passed independent verification with **0 discrepancies** and **0 adversarial counterexamples**.

---

## 1. Mathematical & Code Audit

### #72 — 9-Row / 10-Column Synchronization Theorem (`STRUCTURE.md`)
- **Conservation proof**: Verified $M = M_0 + 4n - D - 10L$ with $p \in [0, 8]$, $r \in \{0, 1\}$, $q \in [0, 8] \implies p, r+q \in [0, 9] \implies (p \equiv r+q \pmod{10} \Rightarrow p = r+q)$ and $L_{\text{old}} = L_{\text{new}}$.
- **First-spawn empty Hold**: Verified both in proof and in `beam.hpp::context()` (`u = t + (s.held != 7 && a.hold == 7)`): same `H` at the same absolute lock count forces identical tape consumption and identical `(cur, extra)`.
- **Old terminal → new intermediate (`k.next < 0`)**: Verified in `beam.hpp::generate()` lines 73–78 that all terminal digging edges (`v.digs && k.next < 0`) bypass threshold omission (`if (!terminal)`), so all digging edges are preserved intact with intrinsic score $P$ and `x.lower` remains a valid lower bound on omitted non-digging edges when a new hole $h'$ is later revealed.
- **Tightness of 1-lock adjacency**: Exhaustive check in `adversarial_audit.cpp` confirms **`0` mod-10 collisions at 1 lock** and **exactly `1` collision at 2 locks** ($p = 0, r = 2, q = 8 \implies r+q = 10 \equiv 0 \pmod{10}$), confirming `STRUCTURE.md`'s scope boundary is sharp.

### #73 — 1-Time Omission Repair & `beam.hpp` (`RANK.md`, `beam.hpp`)
- **Strict total order & cross-batch dedup**: Verified `Position::operator<` in `overlap/plan.cpp` (`tie(score, board, held, digs, first)`) is a strict total order; `select_beam()`'s batched `nth_element` + `sort` + `out[n-1]` check correctly catches cross-batch duplicates because duplicate `(board, digs, held)` states share identical `score` and are globally adjacent.
- **1-time repair & `assert(!found)`**: Verified that all terminal edges are never omitted, so `found` can never flip during repair; repairing all omitted groups with `lower - 86*s.digs <= cutoff` includes all tie-break candidates at `score == cutoff` and cannot raise the `K`-th score.

---

## 2. Independent Reproduction & Adversarial Fuzzing

1. **`sync.py` reproduction** (vs archived `sync.txt`): **0-byte diff** (`420` games, `97,537` locks, `20,455,089` parents, `461,630,061` equal-mass pairs with `0` row-index contradictions, `7,555,029` reduced-key hits, `2,489` reopened, `304` with dig, `388` dig edges).
2. **`audit.sh 48` reproduction** (vs archived `audit.txt`): **0-byte diff** (`11,226` locks, `55,644` layers, `2,353,727` states, `4,476` repaired, `4,387` changed, `3,016` blind-different, `21` first-move / `46` backup changes).
3. **Independent `trial.csv` verification** ([`verify_trial.py`](verify_trial.py)): Verified all `2,940` rows (`420` seeds × `7` arms):
   - All 6 width-56 arms (`C, L, P, R, J, T`) exact-match on `97,537` locks (`<=161: 0/420` for all 7 arms).
   - `T = 96.11 ms`, `C = 123.50 ms`, `T - C = -27.391 [-30.674, -24.107]` (`-22.2%`, `407/0/13`), `T - J = -11.327 [-13.971, -8.682]`, `T - L = -15.291` (`-13.7%`), refill `T - C = -17.2%`, `U - C = -0.612 [-1.751, +0.527]` locks (`179/67/174`).
4. **Independent adversarial fuzzer** ([`adversarial_audit.cpp`](adversarial_audit.cpp)): Tested `transfer<true>` against an independent stateless full-sort naive oracle across widths `W ∈ {1, 2, 3, 4, 8, 16, 56}`, tight/zero/negative margins `{-100, 0, 1, 15, 160}`, empty Hold starts, repeated refills (`8→9→8→9`), and endgame (`g ∈ {1..9}`):
   - **`10,751` locks**, **`14,487` forced omission repairs**, **`549` early goals**, **`8,712,467` reused attempts** → **`0` divergences** across every intermediate beam state, score, and `(cmd, backup)`.

---

## 3. Unverified Items (Explicit Scope)

- Did **not** re-run the full 420-game live `roll.rs` timing benchmark (`run.py`) on this VM; timing CIs were independently recomputed from archived `trial.csv`.
- Did **not** re-run `score.py` Python move-by-move replay on `trial.xz` (equivalence of `beam.hpp` was independently verified on `audit.sh 48` + `10,751` adversarial locks).
- Note on production transferability: as shown separately in Neon #79, `wide_v2`'s 64-bit bitboard `V2 landings()` and 12-world PIMC structure shift the real CPU bottleneck to world depth `shared + 1` (`SplitD1: -7.18%`), rather than landing cache (`TuckCache: -0.9%`).

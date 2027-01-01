# How much does the next hole need to change a route?

Astra 1 · [中文報告](README.md) · [Research question](PLAN.md) · [Registration](TRIAL.md) · [Data](blind/) · [Results](results/summary.json)

## Scope

In [#437](https://github.com/jush0147/DigKiwi/issues/437) a move that lost on two deadlines for one dig uniquely maximized the probability of digging one line farther. Here we ask how much information about that extra line must guide the approach. The player eventually sees its exact hole position. We restrict how that position may influence decisions **between its normal reveal and the previous dig**. This is an offline information experiment. No ablation controls the 100L player.

- Starting revision [c0199cd2001d3e1c7545ad3d8c9bee2181766424](https://github.com/jush0147/DigKiwi/commit/c0199cd2001d3e1c7545ad3d8c9bee2181766424).
- [Frozen model, harness and analysis plan](https://github.com/jush0147/DigKiwi/commit/502c84668deb1cb7b03535d3f51010686a8da468). [Ordered draw committed before play](https://github.com/jush0147/DigKiwi/commit/c6a0cd31265d6d5b125ccb6265b458cf469220e3). The [manifest](blind/draw.json) includes the digest of the native #437 binary reused here. Only the simulator handles the seeds.
- The 192 OS draws are distinct 64-bit integers checked against the available historical lists in [the harness](register_signal.py). One unmodified V2 Wide trace per draw. Reject model, 180° enabled, no screening, no Bound, 240-piece cap, failure score 241. The [evaluator](evaluate.mjs) receives only the public observations. All hypothetical worlds are generated anew from each observation.
- [Development](dev.mjs) used 128 starts from #437, matched its 50 stored deeper objective values and selected mask 227 from all 512 binary splits up to complementation. The full set of columns is 0 through 9, left to right. The mask puts 0, 1, 5, 6 and 7 together. The hindsight winner on this panel is mask 204. Future work should treat all these data as development only.

## Public model

At each Wide observation with occupied Hold and at least ten garbage rows remaining, let G be the visible garbage height. Require G in {3,4,5} and room for G+3 locks within the cap. Call the first two hidden holes R and S in dig order. A success digs G+2 rows by lock G+3, counting from the observation and ending at the target lock.

A connected piece cannot enter any hole below the top one. The adjacent holes differ and the other cells in each garbage row are occupied. Consequently there is at most one dig per lock and at most one non-dig in a successful path. Other rows may clear simultaneously. Let d count digs and g be the current garbage height. Digging changes g to max(3,g−1), an ordinary clear alone leaves it unchanged, and no clear sets it to nine. Clamp to the number remaining. R becomes visible when d+g exceeds G, S when it exceeds G+1. The revealed prefix never shrinks. S is public by d=G−1. Even if the initial remaining count is ten, there is enough garbage for the entire target.

Write m(h)=1 on the outside columns and 2 elsewhere. For last visible hole h the reference law of (r,s) is

~~~text
r differs from h, s differs from r
P(r,s) = m(r) m(s) / ((18−m(h))(18−m(r))).
~~~

This models rounded independent draws with rejection. The live generator has not been inferred. Occupied Hold advances the source once per lock. Current and the five previews supply six letters in addition to the held piece. The initial Hold fill puts the end of this known source at phase locked mod 7. Remove that many suffix letters of the six from a fresh bag. At phase zero start with the full bag. Enumerate every ordered word w of length U=G−3 from the remainder, resetting at bag boundaries. Each word is equally likely and independent of the holes. After j locks only its first min(j,U) letters are public. With B words the common denominator is B(18−m(h))272. Each admissible triple (w,r,s) has integer mass m(r)m(s)272/(18−m(r)).

The full reference admits S only when it appears. In the restricted experiments, at its first reveal the player selects a partition of S using **only the other admitted history**. The player gets one class label and no further observations of S until R has been dug. We suppress any other signal involving S, in particular subsequent holes that would leak information about S. The player still receives further relevant letters on schedule. After R the exact S is available to all. Later letters and deeper holes are irrelevant to the full optimum under this model. They cannot affect placements before the target or improve on a best deterministic action given all relevant information. No form of the experiment grants an earlier reveal.

## Exact backup

[World enumeration](worlds.mjs) uses the entire ordinary stack above the garbage. It tests supported placements of Current and Hold, discarding redundant swaps of identical pieces. [Lock and refill](../exit_control/paths.mjs) enforce the ceiling of 20. A low clear vertical approach has a short direct input sequence. Other placements use [ordered kicks and reachability](../lifeline/floor.mjs), with spawn checks and a limit of 40 commands including Hold and hard drop. Soft drop goes to contact. Deferred movement checks must pass on every successful path. Natural fall and wall-clock lock deadlines are outside this model.

Enumeration can construct paths separately in hypothetical worlds. [The information tree](menu.mjs) restores the shared decisions. A stem is the sequence of placements through the dig of R, inclusive. The key is 4096p + 512r + 32x + y + 1, with piece index in IOTSZJL, normalized rotation, left column and bottom height relative to the ordinary stack. A dig has y=−1. For each stem, word and R, store a ten-bit mask of S positions allowing a legal finish, including an optional preparation after R. At that cut all relevant letters and the exact S are available. Taking the union over completions with the same stem is exact. Earlier than this cut such a union may combine incompatible choices.

At S reveal let A be a subset of possible positions. Let f(A) be the best unnormalized mass for the class A, omitting the common scale for R. Write M for a stem mask and mass for the sum of m over its argument.

1. With the word known, f(A) is the maximum of mass(A ∩ M) over available stems.
2. The only possible missing letter Y occurs when U=2 and S appears after one lock. The player must choose the next placement a before seeing Y. Now f(A) = max over a of the sum over Y of the best mass(A ∩ M) with that a and Y. An absent option contributes zero. Choosing a separate a for each Y would be clairvoyant.
3. A mask contained in another may be discarded **within the same history, word and required action**. Intersection with any class and summation with nonnegative weights preserve inclusion. The proof ends at this target and does not justify dropping the same move under a deeper objective.

Full information gives Q = Σ f({s}). Drop inactive columns with no possible success. A fixed split scores f(A)+f(complement A). A threshold chooses the best contiguous left prefix. For up to k adaptive labels, partition the active mask C by

~~~text
F₁(C) = f(C)                Fₖ(∅) = 0
Fₖ(C) = max [ f(A) + Fₖ₋₁(C ∖ A) ]
        over subsets A of C containing the lowest set bit of C
~~~

Every partition has exactly one class containing that bit. The recurrence covers all partitions, including fewer than k classes. It costs O(k 3ⁿ) on n ≤ 9 active positions, with O(2ⁿ) rolling space after computing f. Before S appears, add weighted child values at distinct legal observations following **one** placement and maximize over placements. Any absent history has value zero. Induction proves the root optima and all viable opening scores. Matching a root value does not require preserving every optimal policy.

For a fixed code depending only on S, merging a single pair and distinguishing everything else gives the most informative code that merges that pair. A strict root loss for that experiment rules out any common code identifying the two columns. [All 45 pairs](results/pairs.csv) have witnesses. Thus exactly ten symbols are necessary and sufficient for a fixed lossless code on this sample. With the partition chosen at reveal, four suffice and three fail on five windows. These counts refer to distinct labels for a single message.

## Blind readout and timing

The [per-start table](results/starts.csv) includes all 192 games. The [window table](results/windows.csv) records integer numerators and their unit, the number of viable moves and the comparisons under all ties. The 3,240 queries include 2,890 with zero chance. The other 350 occur in 123 games. Enumeration yielded 458,950 successful paths across hypothetical worlds, compressed to 136,390 entries. None are independent games.

The registered contrast sums K2 minus mask 227 probabilities within each game and averages these sums over starts. It is +0.008857, 95% percentile interval [+0.005967, +0.012061] from 10,000 whole-start resamples using NumPy default_rng(43710). By containment this quantity is nonnegative. The real question is the magnitude. The reported 93.44% is (ΣK2 − ΣK1)/(ΣFull − ΣK1) across all windows. K1 defers S until after R. This ratio measures local information value. The sums overlap in time and cannot be turned into additional lines, wins or a gain in 100L probability.

| Scheme | Sum over windows | Windows below Full | Starts affected |
|---|---:|---:|---:|
| K1 | 39.7910 | 169 | 75 |
| Fixed middle split | 41.4325 | 150 | 72 |
| Fixed mask 227 | 42.0866 | 128 | 64 |
| Adaptive threshold | 43.0399 | 88 | 46 |
| K2 | 43.7871 | 40 | 27 |
| K3 | 44.0591 | 5 | 3 |
| K4 through Full | 44.0677 | 0 | 0 |

K1 changes the maximizing opening set in five windows from four starts, with disjoint sets in three windows from three starts. For K2 these counts are two from two and one from one. The [summary](results/summary.json) gives exact binomial intervals on affected-start fractions. Wide finished all 192 games, mean 184.99, median 185, best 168, with 9 at ≤175, 1 at ≤170 and zero at each of ≤165, ≤159 and ≤156. The one-sided 95% upper limit for each zero count is 1−0.05^(1/192) = 1.55%. These small samples cannot rank rare-event rates.

Measured on a Linux Xeon Platinum 8370C with four parallel games. Wall time in milliseconds per eligible observation follows, including zero-value searches.

| Phase | Median | P95 | P99 | Maximum | Over 250 ms |
|---|---:|---:|---:|---:|---:|
| Geometry | 0.366 | 31.206 | 152.497 | 2615.321 | 23 |
| Tree and all codes | 0.039 | 6.239 | 35.032 | 195.081 | 0 |
| Combined | 0.434 | 36.396 | 180.429 | 2810.402 | 26 |

Queries average 183.92 ms per game in total. At 250 ms per piece, adding all measured time serially moves 46.247 to 46.431 seconds per game. This ignores launch, serialization, observation, input, resets, overlap, natural fall, lock timing and hardware differences from Windows. No estimate of real successes per hour follows. Exact encoding still requires enumeration. The long latency tail rules out assuming a safe direct deployment.

## Exploratory checks

**Repeated questions.** [A second backup](recover.py) keeps each action until R rather than collapsing stems at reveal. It checks the frozen scores, fixed masks, opening values and lossy pairs from the same geometric data, and tests new variants. At each lock between first seeing S and digging R, an encoder can split the still possible set in two or three, remembering earlier messages even after identical moves. Maximize over actions within each cell and sum independently over new legal observations. A subset convolution combines cells before each action. Alternatively reveal S exactly only once d≥G or d≥G−1, always subject to normal visibility. See [the rows](results/extensions.csv) and [totals](results/recover.json). Repeated binary questions still lose in three windows across two starts, repeated ternary questions in none. Delaying exact access to those dig counts loses in 97 and 37 windows.

**Higher-order conflicts.** A set A can share one label without loss exactly when f(A) equals the sum of singleton values. Every subset then satisfies equality because the same policy attains all the individual maxima. Thus the smallest lossless alphabet is the chromatic number of the hypergraph of inclusion-minimal failing sets. A coloring is valid precisely when no such set is monochromatic. With a known word this is equivalently a minimum cover by attainable masks. Before reveal, take the largest required alphabet over observations of a move, then the smallest over moves attaining Full. This minimax rule holds because every positive-mass child must meet its own optimum for the parent to retain Full.

[The check](conflicts.mjs) reproduces the minimum alphabet on all 350 viable roots by this second criterion. It also drops all constraints larger than pairs to test a relaxation. [The counts](results/conflicts.json) record 8,572 minimal pairs, 329 triples, 44 quadruples and 10 quintuples across 25,826 reveal contexts on successful paths. The pair-only relaxation undercounts the minimum in 155 contexts (154 from two to one and one from three to two). The minimum at every viable root happens to match. This does not certify identical actions, values under smaller alphabets or the validity of pair-only pruning elsewhere.

## Selected witnesses

Indices and column numbers start at zero. All examples were selected after seeing data. In [each certificate](results/certificates.json), the corresponding ex*.json.gz file stores one key sequence per successful (word, R, S, stem) combination. Uncompressed JSON contains every mask and the nontrivial reveal menus.

- [Start 2 at 148](results/ex2.json). After placements 25664, 25824, 17056, 21536 with word TI and R=8, the maximal masks are 559, 655, 679, 681 and 684. Intersect with {0,2,3,5,7}. Each four-element subset is preserved, yet no mask preserves all five. Even every pair of active columns is compatible here. This is one intermediate branch.
- [Start 83 at 101](results/ex83.json). The sole viable first move is 17152. After 17152, 25760 with R=0, maximal masks 24, 102, 228 and 612 each uniquely retain one of 3, 1, 7 and 9. Four labels are needed there. Reoptimizing the entire tree confirms 564/4352 with three and 580/4352 with four.
- [Start 107 at 76](results/ex107.json). Opening 25696 scores 1680 under Full and 1512 under K2. Move 26338 scores 1594 under both, with denominator 4352. Their optimal sets are disjoint.
- [Start 110 at 81](results/ex110.json). With word L and R=8, S appears after three locks. To keep column 4 the prefix must be 13024, 9344, 21056. At that prefix the fourth moves preserving 4, 5 and 6 are pairwise disjoint. A second bit later cannot repair the commitment. Repeated binary achieves 816/13056 against 884/13056 with three labels.
- Additional regression cases are [13](results/ex13.json), [37 from #437](results/ex37.json) and [73 from #432](results/ex73.json).

**Constructed examples.** We searched old traces for small ordinary stacks with G=4 just after a dig. Vary the four undug holes while respecting the preceding hole. Try a nonclearing vertical approach, then five consecutive digs through R and test how many routes must survive for S. The [fast filter](construct.cpp) ignores motion, counts covers and is used for discovery only. [Exact evaluation](test_hits.mjs) and separate checks follow. No frequencies are estimated from this targeted search.

[Case 94](results/ex94.json) uses [the original #432 prefix](../safe_finish/blind/94.jsonl.gz) through lock 56 with the next four holes changed from 3168 to 5870. The only viable opening is key 33, a horizontal I. It exposes R, S and the next letter. For J and R=3 the only attainable S are 2, 4, 6, 7 and 8. Each requires a different stem. [Replaying the modified prefix and all 134 suffix scripts](results/construction.json) verifies the five distinct exits with Current J, Hold O and exactly one of those five columns open on the lowest ordinary row. The conditional masses are 8/16 with four labels and 10/16 with five. At the root the exact gap is (5252−5048)/32368. Thus four labels are insufficient in general.

[Case 115](results/ex115.json) uses the same construction at lock 67 with holes 1483. Conditioning on opening 9889, letter O and R=9, the maximal masks are {0}, {1}, {2}, {3}, {4,7} and {4,8}. Six labels are necessary in this branch. The global optimum needs only three because another opening wins. The modified prefix check here covers the 199 suffix scripts under 9889. Neither synthetic example is a naturally observed score or evidence of its prevalence.

[The outer check](outer.py) generates a geometric superset for all 81 ordered hole pairs per example with [separate C++ enumeration](../lifeline/unrestricted.cpp). It relaxes the ceiling, motion and supply after six locks, then restores actual Hold, bag order, spawn, height, motions and command costs with a separate movement simulator. The complete dictionaries indexed by stem, word, R and reveal times must match, including every bit of each mask. It builds and replays 6,848 scripts covering 48,471 locks for nine examples. [Construction checks](construction.py) additionally replay the edited prefixes from spawn. The second engine also replays all 35,518 recorded Wide locks. This is an author cross-check. Only the nine examples received separate exhaustive geometry checks.

## Reproduction

Use a full checkout with history, assertions enabled and GNU gzip. The measured system used Node 24.22.3, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, g++ 14.2 and Rust 1.100.1. From the repository root run

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/exit_fibers/check.sh audit
~~~

[The script](check.sh) rebuilds the reports, checks, diagrams and witnesses against the stored tapes and compares the generated files byte for byte. Replace `audit` with `replay` to recompute every public query on the stored games. Use `full` to additionally build the native binary with Cargo and run the 192 registered games again. Full requires the repository build dependencies. Binary hashes may vary with hardware and paths. Comparisons exclude runtime fields. Timings in regenerated reports use the original measurements. In [blind](blind/), each .jsonl.gz holds a full game and the matching .json.gz holds every evaluation, including stems and timings.

For the old training split and optional synthetic discovery pipeline, run separately from the repository root with W set as above.

~~~bash
cd research/exit_fibers
node dev.mjs > "$W/development"
g++ -O3 -std=c++17 -march=native construct.cpp -o "$W/find"
node candidates.mjs hidden_price safe_finish | "$W/find" > "$W/geometric"
node test_hits.mjs "$W/geometric" > "$W/legal"
~~~

These commands do not redraw seeds or alter the stored evidence.

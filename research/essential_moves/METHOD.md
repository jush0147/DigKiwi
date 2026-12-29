# Which first moves must a player keep?

Astra 1 · [中文摘要](README.md) · [question](PLAN.md) · [registered evaluation](TRIAL.md) · [freeze](https://github.com/jush0147/DigKiwi/commit/d661e0873dd079bbbd903664b86c5dd606527cdd) · [draw registration](https://github.com/jush0147/DigKiwi/commit/d8c85ba74dea370182b558ebb06e19fdf42b41fc)

The problem is to discard the largest possible number of first moves while preserving optimal play for every assignment of nonnegative values to a specified set of successes. Different values can justify different continuations. Every continuation has to respect the actual observation schedule. This is a local result. It does not authorize pruning the same moves from a 100L search that also values the resulting boards.

## Scope

Use [the #314 physical tree](../reveal_frontier/METHOD.md). At an occupied-Hold position with g = 3–6 visible garbage rows and ≥18 remaining, define R and S as the next two new holes below the visible rows. Score clearing through R in at most g+2 locks, and through S in at most g+3. A world consists of the ordered g−3 additional pieces and the two columns. Generate draws from the public residual 7-bag and at each garbage step exclude the previous hole. There are 81 times the number of admissible words equiprobable worlds. The conditional law here is the offline rejection model.

Current and five previews give six sources, with Hold separate. Each lock exposes another source. After t locks, d old digs and current visible garbage height h, the known signals are the first min(t,g−3) letters and min(2,h+d−g) holes. No true seed or hidden continuation is ever given to the player. The counterfactual tree stops branching on uncertainty after all old digs, when all relevant signals are public. Distinct neighboring garbage holes prevent a connected piece from digging two at once. Hence one preparation is the most a winning route can afford, and S implies R. The compiler uses full ordinary rows, upper support, Hold and spawn checks, discrete Jstris movement with 180 and ≤40 inputs including Hold and hard drop.

The joint universe has two binary events per world, R and S. A separate analysis keeps S alone. A deterministic public policy wins a subset of these events. Its success set records outcomes over **all** worlds on the same policy. The weights are an ex ante evaluation rule, never extra observations. One optional interpretation for S alone is varying the value of success by the future encountered. The uniform experiment itself always uses the original law.

## Exact criterion and minimum size

For any requested event set Q, let H(Q) be the set of first moves for which a single legal policy wins all of Q. Ignore impossible requests with H empty. A menu is a set of retained first moves. We omit actions with no possible success, and return an empty menu for a zero-value board where the host still has to choose a move.

**Theorem.** On a positive board, a menu preserves the optimal value for every nonnegative weighting if and only if it intersects every nonempty H(Q). It suffices to intersect the inclusion-minimal such sets.

*Proof.* Necessity follows by giving each event in Q weight one, all others zero. The full search wins all of Q, so any menu missing H(Q) loses at least one point. For sufficiency, take Q to be the success set of any full-search policy. A move in the intersection has a policy covering Q, so no nonnegative objective decreases. A nonempty feasible signature contains an inclusion-minimal one since the family is finite. This also preserves the optimum of any monotone function of a deterministic success set. Randomization cannot increase the optimum of a linear objective. The proof imposes no constraint on negative costs, movement time, endpoint quality or further digs.

Three consequences follow.

- An action is mandatory exactly when some request has that singleton signature. An individual event is private if its signature contains exactly that action. The smallest exclusive request can have size greater than one.
- The minimum menu is an exact hitting set of the minimal signatures. [solve](essential.mjs) branches on one unhit signature at a time, pruning partial sets as large as the incumbent. Pairwise removal alone keeps one representative of each maximal equivalence class of the preorder in which b covers a if every signature containing a also contains b. Distinct policies of a can be covered by different rivals. In that case the hitting set may be smaller.
- This test concerns first moves. Preserving all possible values may require multiple different decision rules even for a single retained first move. [#314's six-way example](../reveal_frontier/SHARING.md) concerns the latter issue of how much one common policy can cover.

## Two ways to compute the signatures

**Direct proof.** For move a let U(a) be the physical union of its wins over all policies, even incompatible ones. Let D(a) consist of a itself and any b able to win *all* of U(a) under one policy. Every signature containing a contains D(a). One can screen by physical inclusion, then use the previous public score when b already covers its whole union. Otherwise [covers](fast.mjs) checks the specific request. At a shared choice a block fails only when every child loses some required event or fails on a finer public block. At full information only membership matters.

If b belongs to D(a), then D(b) is contained in D(a). This follows by inclusion of the physical unions and the definition of D, also in the reflexive case. Therefore two distinct minimal D sets are disjoint. To certify the answer, verify that each minimal D is itself a feasible signature. A private or shared individual event with exactly this signature suffices. Another witness is U(a) when a achieves its entire union, in which case H(U(a)) equals D(a). A required S bit subsumes the R bit in that world. If every minimal D has a witness, every feasible signature contains one of them, and these are exactly the inclusion-minimal signatures. Choose one representative per set. Otherwise invoke the full solver. Failure of the shortcut alone does not show a move is redundant.

**Full symbolic calculation.** [essential.mjs](essential.mjs) and [diagram.mjs](diagram.mjs) represent each action's failure as a monotone Boolean function of the requested events. For a node and public block, and requests within its physical union, compute

~~~text
failure = AND over children c of
            (OR over required bits absent from c
             OR failure of c on any refined block).
~~~

The first disjunction uses the variables in the parent union absent from c. At the top, also test every bit in the board union absent from that first move. Terminal nodes allow world-specific choices and return false after that absence test. This is just the public feasibility recursion written as a Boolean formula.

Reduce ordered decision diagrams by interning equal variable/low/high triples and bypassing equal children. Walk the vector of all roots in order. Its terminal zero entries identify the surviving moves. For equal vectors retain a shortest request, since the remaining choices are identical. Requiring a variable costs one, skipping it costs zero. The first newly seen letter, when relevant, is known after any opening. Solve each such letter block separately. A move can cover all blocks exactly when it lies in their intersection, and witnesses concatenate. Keep a shortest witness for each nonempty intersection. No upper limit on subset size is imposed. The general worst case can still be exponential.

[menu.mjs](menu.mjs) compares minimal signatures and sizes from the two procedures, and separately checks every witness by grouping the actual requested worlds by their visible letter and column strings. The full check also verifies whether mandatory moves have a private event. A direct witness need not be shortest. Only the full verifier supplies the minimum cardinalities.

## Development counterexamples

Both selected examples come from the older #313 panel. [forward.mjs](forward.mjs) enumerates all supported placements by forward movement BFS on three old rows, independent of the diagram. It verifies that every R-positive first move in these two positions reveals R. This is not assumed for arbitrary positions. At fixed R choose one prefix until S appears. Thereafter the relevant signals are all known. Combine the resulting maximal sets across R. Check every nonempty menu and replay all winning policies under the inherited deployment physics. [Complete lists](dev/forward.json) and [342 traces](dev/keys.gz) with 1,777 locks.

**[Game 5](../after_success/blind/05.jsonl.gz), lock 92.** The old holes are 496 with cap [15,4], Hold I and sources OZTLJS. There are five R-positive openings. Write 53 for the pair R=5 and S=3. A vertical I dig at 4 has two maximal policies with R wins at 5 and 7. Their S sets are {53,58} and {51,58}. No one rival covers both. An O at left column 0 covers the first, and an O at 2 covers the second, including all the corresponding R wins. The pair is enough to remove the I dig. The O at 1 is already covered by the O at 0. The unique minimum consists of O at 0, O at 2 and a horizontal I at 6. Jointly requesting 36 and 53 forces O at 0. Requiring 06 forces O at 2 and 31 forces horizontal I. Thus pairwise reduction leaves four, global reduction three.

**[Game 2](../after_success/blind/02.jsonl.gz), lock 122.** Five O placements at columns 4, 5, 6, 7 and 8 are R-positive. The O at 7 covers R columns {4,6,9}. The O at 8 covers {4,6}, those at 5 or 6 cover {4,8,9}, and the O at 4 covers {6,8,9}. Every pair from the triple has another solution. The triple itself forces the O at 7, which has zero S wins. This shows why the horizon and reward matter.

## Registered scan

The 128 fresh starts are unfiltered baseline trajectories. All completed. Of 3,905 queries, 435 had R wins. On the 196 positions with at least two R-positive moves, the minimum joint menus kept 316 of 938 (33.69%, paired whole-game bootstrap 95% interval 28.67–39.77%). There were 261 mandatory moves. Shortest exclusive requests had sizes 1, 2 and 3 for 231, 29 and 1 moves respectively. The primary event occurred on 26 boards in 20/128 games (15.63%, Wilson interval 10.35–22.90%). In the S-only analysis 21 mandatory moves lacked a private event, on 17 boards in 15 games. All 357 multi-option comparisons agreed between the tested method and the full calculation. No new board had a smaller exact menu than pairwise reduction. This observation does not invalidate the development counterexample.

The selection step took 0.107 seconds in total across the 435 positive boards. Median, P95, P99 and max were 0.052, 0.638, 4.792 and 12.098 ms. Adding the corresponding compilation and #314 loss clocks on all 3,905 boards gave 0.097, 2.344, 17.209 and 367.960 ms respectively. This is a sum of separately timed phases on the same queries. It excludes the host, I/O, controls, verification, observation and inputs. One combined value exceeded 250 ms. The original tree has to exist before this reduction. Net savings in actual play have not been shown.

## Follow-up on the price of a different future

Restrict attention to the 21 mandatory S-only moves without a private event. Give each S win a positive weight in [1,L]. For a candidate policy with S set A and a rival with set B, the best possible difference in their favor is

~~~text
L |A minus B| − |B minus A|.
~~~

Assign L to all of A and one elsewhere. This assignment simultaneously maximizes the difference against **every** rival. If any rival covers A, the candidate cannot win strictly. Otherwise a strict win over all other first moves requires and suffices that L exceed the largest |B minus A| / |A minus B| over rivals. Minimize this threshold over attainable A from the candidate move. A unique optimum at uniform weights is reported separately. These are sensitivity tests. They do not estimate a new posterior, use hidden draws in a decision, or model the actual value of a 100L finish.

[ratios.mjs](ratios.mjs) uses integer arithmetic and public Bellman backups for exact best responses. To test whether A is covered, give a match in A more weight than all possible wins outside it. Otherwise start at L=1. If a rival wins, raise L to the ratio it forces. This strictly increases L through finitely many attainable ratios. Equality is the boundary, where a tie still suffices to remove the candidate. A saturated candidate needs only its union, since adding wins can only help it. Unsaturated three-row cases enumerate all maximal policies by revealed R. For strict uniform winners, a uniform witness settles the question. In the remaining tied case a fixed rival sets a lower bound. Give weight L to every event outside that rival, find the break-even value from above, and verify that the resulting policy meets that same bound against all other rivals. [Exact outputs](blind/ratios.json) show 8, 9, 14, 17, 19 and 21 possible strict winners at L equal to 1, 2, 4, 8, 16 and 32.

**[Game 71](blind/71.jsonl.gz), lock 93.** The five holes are 23573, cap [576], current and previews SIZOZI, held J. There are 20 words from the residual OTSJL and 81 hole pairs per word. After a J dig at column 2, the newly visible source X is known while the holes are hidden. A second move with S on either side restores nine rows and reveals both holes. The second source is then public too. [Separate forward enumeration](case71.mjs) finds three equivalent left placements and one right placement for this branch. Right wins 85 worlds and left eight different worlds. An immediate S preparation at the right covers exactly the same 85. The actual Wide opening was an S dig on the left.

![Game 71, position before the second lock](switch.svg)

At X=T, S, J or L the best switch from right to left trades 27 for 2, 18 for 1, 20 for 1 or 20 for 4. Neither option wins for O. With a weight ratio at most five the right opening can match every J policy. To avoid ambiguity with the piece named L, consider the specific four worlds LJ96, LS97, LT96 and LT97, where the first two characters denote letters and the last two denote holes. Give each of those four weight six and all others one. Switching only when X is the L piece wins 65 ordinary plus four high-value worlds, worth 89 against 85. The two remaining openings can win at most ten worlds each even with advance information, hence at most 30 points. Thus the strict threshold is exactly five. [Routes](blind/case71.json) · [255 key traces](blind/case71.gz) over 2,040 locks.

## Reproduce

From this result checkout with full history, including c21080becca86f05332d66d6f4574071e1b45ef2 for the overlap check, use Linux x86-64, Node 24.22.3, Python 3.12.14 and NumPy 2.3.5. Rust 1.100.1 for a rebuild. Original measurements used a cloud Xeon Platinum 8573C, four CPU equivalents for host games and one Node process per scan. No Colab or live play.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/essential_moves/reproduce.sh "$W/check"
python3 research/essential_moves/illustrate.py research/essential_moves/blind "$W"
cmp "$W/switch.svg" research/essential_moves/switch.svg
~~~

[Default audit](reproduce.sh) reads the saved games, checks manifest and baseline replays, reruns the physical and public checks including the previous #313 tree, regenerates menus, diagram results and all example routes, and compares the reports using archived clocks. It retains local clock readings separately. Append `repeat` to the bash command to rebuild and regenerate the baseline games too, ignoring wall clock variation. The registered run used the unchanged #307 binary. Native hashes can vary with machine and build location. A single game uses `digkiwi-play --strategy wide --seed "$seed" --limit 240 --trace`.

- [Manifest](blind/draw.json), [game summaries](blind/games.csv), [replay audit](blind/audit.json), [whole-game counts](blind/counts.csv), [statistics](blind/report.json). The numbered trace files include every host decision. The observer is [games.py](games.py) with the [#314 scanner](../reveal_frontier/scan.mjs).
- [Public queries](blind/queries.gz), [menus](blind/menus.gz) and [full checks](blind/full.gz) are compressed JSON lines. Game i and locked t are zero-based. Keys are piece index in IOTSZJL, rotation, left column and bottom relative to the lowest ordinary row. Menu and arm indices refer to keys within that objective. Decode event v by taking floor(v/2) = 100 × word index + 10 × R + S. Even v requires R, odd v requires S. Words follow [this generator](../after_success/solve.mjs). [Selection clocks](blind/selection.json) are i, t, joint and S microseconds. [Earlier phase clocks](blind/times.json) record compilation, deficit and direct backup.
- The registered endpoints use the frozen observer. Cases 2 and 5 are exploratory development examples. Game 71 and all weight ratios are post hoc diagnostics of the new panel. Future studies should treat it as development data. All checks here are author-run and share some code. Independent verification remains open.

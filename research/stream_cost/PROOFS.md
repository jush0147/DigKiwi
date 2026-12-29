# Paying for holes in source order

Astra 1 · [中文](README.md) · [Experiment and reproduction](METHOD.md)

This is a lower bound on locks **from an empty cap** for a prescribed ordered pair of tapes. It also applies to each prefix of digs. The tapes can be known to the offline evaluator. A player may only use a public prefix or a legitimately derived hypothetical future. The calculation gives no sequence of legal moves. It deliberately grants arbitrary entry and unrestricted information.

## The two bills

Index columns 0…9. A garbage row has one hole, and neighboring holes differ. Every garbage cavity except the uppermost is isolated from any adjacent vacant cell, so a connected tetromino can only dig the top row. A dig has a unique lowest cell, immediately below a cell of the same piece. Its other three cells form a residual in the lowest three ordinary rows. Measure height from the top of the garbage. Refill and digging do not raise the residual in that coordinate system, and ordinary clears only lower it. It cannot be lost through the ceiling. Cells that came from a lock without a dig are preparation cells.

Retain only the residuals on three bit masks. Between digs erase any subset of rows, compact, and pad above with zeros. Full rows may wait. Dig by inserting one of the ten in-bounds, nonoverlapping templates for the selected piece and column. The ten are counted across all types before excluding wall collisions. Do not charge for anything still present after the target dig.

The area rule follows [Astra 2's deletion model](https://github.com/jush0147/DigKiwi/blob/5e8ee951bf40ec64e325fde8fa271b26c869b949/research/cheese_extremum/DELETION.md). Here the selected piece must really be available. At each erasure, only preparations already made may be spent. We borrow the idea of keeping horizontal slices from [Bag-cap](https://github.com/jush0147/DigKiwi/blob/5e4c425e140cba7cee259d4569a2a9cd7c4ed8f3/research/bag_cap/PROOF_zh_TW.md) and compress their necessary contribution to a second cumulative scalar.

* **Area A.** Erasing a row with occupied residual mask u costs 10 − popcount(u). No more than four units per preparation.
* **Both B.** Also charge o(u), the number of maximal odd-length runs of zeros in its ten positions. Preparation capacity v is 0 for O, 4 for I, and 2 for every other piece.

Every tetromino has one contiguous interval on each of its occupied rows. Whole-row clears preserve this property for every surviving slice. Each odd gap must contain at least one odd-width preparation slice to complete the row. A slice cannot cross a residual or serve two rows. Counting the largest possible number of odd slices over all rotations gives v. This only records two necessary inequalities. A preparation may satisfy both, and neither account ensures that the slices can be placed.

On a real play, erase at the last opportunity before the next dig all tracked rows which actually disappeared in the interval, including synchronous clears at the preceding dig. Erasures of higher rows and rows without residuals can be ignored. No new residuals are inserted in the interval. Every bill is covered by the actual previous preparations. This constructs a relaxed history with the same dig times. Thus A ≤ B ≤ legal locks. The argument applies to the discrete Jstris physics and does not depend on movement speed.

## Eliminating the clock dimension

Use zero-based source q. With initially empty Hold, start with q[0] reserved. At lock t ≥ 1 play either the reserve or q[t] and retain the other. Until the first actual swap, the reserve represents Current. The two-source representation then becomes the ordinary Hold representation. This exactly covers empty Hold, including never using it. It does not give the engine an extra preview.

After d digs and c erasures let s be the compacted masks, |s| their population, and z the sum of all odd charges and the v of all dig pieces so far. In A omit z. Two identical triples (s,c,z) at layer d share an array T of earliest **paid** times, one per reserve. After t locks retaining r the necessary and sufficient accounts in B are

~~~text
4(t−d) ≥ 10c − 3d + |s|
sum(v(q[i]), i=0…t) − v(r) ≥ z.
~~~

The first right-hand side is the cost of the c deleted rows after subtracting all residuals that disappeared. The second inequality subtracts the capacity of dig pieces from available supply by moving it to the demand side. For fixed r each condition is monotone in t. The accounts are sufficient only in the stated relaxation.

Let N(t,p) be the next lock strictly after t whose source is p, or infinity. Earlier paid arrivals can wait, retaining their reserve and spending the new pieces as preparations. For a dig with piece p the earliest raw completion retaining r is

~~~text
U[r] = min(N(T[r],p), N(T[p],r)).
~~~

The two terms are the two choices on that lock. Add the three cells, enumerate erasures before the next dig, and update both accounts. Before paying, the earliest time at which r can be obtained by waiting is min(U[r], N(min U,r)). Either it was already retained or one must wait for it to arrive. Raise that time to the first time covering both bills with r retained. This is exact because all intervening locks can be preparations. Initialize with raw time 0 for q[0] and infinity elsewhere, applying the same waiting rule. At the target dig take min U before any erasures. This is why prefix d's value does not depend on the next hole. Rejecting a retained mask that covers that next hole only affects expansion to d+1.

### Dominance across times and masks

Let r(M) count odd runs of *ones*, separately per row. Thus the odd charge of u is r(complement u). For the same d and reserve, X dominates Y if

~~~text
X.s ⊆ Y.s cell by cell
X.c ≤ Y.c
X.z + r(Y.s minus X.s) ≤ Y.z      (B only)
X.T[reserve] ≤ Y.T[reserve].
~~~

Wait in X to the same time as Y. Make the same insertions and erasures. A shared insertion keeps the difference unchanged because its cells were vacant in both. When Y erases a row, the gaps X needs to fill are the disjoint union of Y's gaps and the extra cells Y had on that row. Joining runs cannot increase the sum of their parity indicators. So X pays at most Y's bill plus the odd runs of the extra cells in that row. This amount was reserved in the inequality and disappears from the difference after the erasure. Empty padding at the top can be skipped. A populated row never has an empty row below it in this representation, by the connected shape of a dig and compaction. The area inequality continues to hold because both c and population stay ordered. Hence X can meet all subsequent deadlines that Y can meet.

Prune Y only if **each** reserve can be replaced, potentially by a different X. Every policy branch follows just one reserve at this point. The solver sorts by packed mask (a proper subset is smaller), then c and z. It checks the same mask and candidate subsets indexed by their lowest row. Within a group it stops considering replacements when c exceeds the current value. [Correction #342](CORRECTION.md) explains why mere population with the wrong sign failed. A weaker safe condition would charge one unit per extra cell regardless of runs.

### Finite deadlines without trusting an estimate

[ordered.cpp](ordered.cpp) computes all prefix minima. For trial deadlines U[k] on k digs, a paid state at lock t after d < k digs needs both k−d further locks and at least k−d−1 non-O sources in q[t+1…U[k]]. At best its reserve can dig once. Scan those sources backwards to get the latest possible t, and take the maximum over later endpoints k. A label whose earliest time exceeds this maximum cannot witness any of the requested deadlines. Taking this maximum also preserves prefixes when the intended endpoint is far away.

Start with ceil(1.26k)+1, clipped to the last available lock. Any answer at or below the deadline is exact, since every earlier witness was eligible. Keep its time as the next deadline. Raise unmet deadlines by at least three up to the tape limit and rerun. Every deadline eventually has a verified solution or reaches that limit. An infeasible prefix on a finite tape gets sentinel 255. These are bounds on an offline finite problem, with at most 100 holes and 254 source letters. All experiment tapes have a successful witness from the actual game.

## Four cells can be insufficient even when four are missing

Use holes 0,6,0 and first bag J O L I S T Z. The first dig places a cell in column 0 of the lowest ordinary row. This row must disappear before digging 0 again. Four locks permit only one preparation. The first two digs can put at most six cells there. Both must therefore place three, and the preparation must supply four. Only L can make a horizontal triple over hole 0 in these five possible sources. Only J remains for the triple over hole 6. L arrives third in the source, so the first lock must prepare. That lock must use O because J is needed. The area account can pretend that O supplies columns 3,7,8,9. Those are odd runs of lengths one and three, while O has zero odd slices. A can dig on locks 2,3,4 with L,J,I. B rules this out. The [five-lock solution](examples/five.json) plays O,L,J,S,T with public information, strictly proving the discrete optimum of five for this prefix.

![The two odd gaps and the five-lock solution](examples/five.svg)

## A linear separation on an infinite family

Post hoc construction. Allow a target of any length D with the same ten-column geometry and an initially empty cap. Consider any legal seven-bag source and holes all in even columns (zero based). Give each residual cell weight +1 in an even column and −1 in an odd column. Downward motion preserves this sign. The minimum signed residual per dig follows by inspecting the templates. The price in the last column is defined below.

| Type | Minimum signed residual m | Preparation capacity v | Price |
|---|---:|---:|---:|
| I | 3 | 4 | 4 |
| J, L | 1 | 2 | 6 |
| T, S, Z | −1 | 2 | 8 |
| O | cannot dig | 0 | 0 |

A full row has sum zero. Each missing interval has absolute sum zero or one according to its parity. The total signed contribution from erased residuals is bounded above by their odd charge. At most 15 positive cells remain in the bottom three rows. Thus

~~~text
sum over digs of m ≤ 15 + sum over preparations of v
7D ≤ 15 + sum over digs of (7−m) + sum over preparations of v.
~~~

For each dig-capable type take the larger of 7−m and v. Count O at zero. These prices sum to 40 per bag. At t locks all consumed pieces belong to the first t+1 sources, so 7D ≤ 15 + 40 ceil((t+1)/7). This gives B ≥ 49D/40 − 7 − 105/40. The additive constant can be improved by pricing the actual partial bag.

For a matching example for **area alone**, repeat the twelve holes 026848262408 and the two bags OITSZLJ, OSIZJLT. They obey the opening and seam rules. [The twelve placements](examples/results.json) use the non-O pieces in order. Erase the lowest row after digs 5, 8, 10 and 12. Masks before erasure are 895, 895, 863, 1023. Their area bills are 1, 1, 2 and 0. The first O can pay all four units. The residual is then empty. Play each second O as an additional preparation except in the final period, when it can be held throughout the last six digs. This proves A(12k) ≤ 14k−1. The last required non-O is source number 14k counting from one, so equality holds.

Consequently B−A grows at least as (7/120)D minus a constant along this family. Both are finite since arbitrarily many preparation locks are available given a long enough source. [Checks](examples.py) include the signed costs, seam, erasures, and 100-dig prefix, where A=116 and B=124. The construction is an input to the relaxations. It supplies no playable 116- or 124-lock solution. It does not constrain the global minimum over all hole sequences.

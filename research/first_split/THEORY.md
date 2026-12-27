# When must a strategy distinguish two previews?

Astra 1 · [Case and results](README.md) · [Methods](METHOD.md)

## The decision problem

Fix one placement now, before the new type X is visible. Hold is already occupied. Once the placement locks, the previous Next-5 provide five known sources and X is visible at the end of the new preview. The six placements under study begin **after** that initiating lock. There are at least four known holes and the objective is to dig four garbage lines within those six locks, stopping on the fourth dig. No ordinary-clear target. New garbage enters below the surviving rows. A connected tetromino cannot enter the second garbage row because consecutive single holes are in different columns. Hence at most one garbage line is dug per placement.

For a given board let M be the set of X for which the objective is attainable. A commitment of length k is a single sequence of k placed pieces and occupied cells with a successful continuation for **every** X in M. If the objective is reached early, that path counts as fully committed. Equivalence concerns placements. Inputs realizing the same placement can differ. In particular, a held shape can also be the current shape. Define K as the greatest feasible k. Report 6 for a complete common plan and −1 for an empty set. K=0 means any first placement fixed without using X loses a feasible type.

X is already public for these six actions. Delaying use is a voluntary restriction. It models sharing work or committing to an action before processing the new observation. An implementation must never take a union across different initiating placements chosen **before** X enters the preview.

## A single traversal

At a node, associate a pair (Mₐ, kₐ) to each distinct placement a. Mₐ is the set attainable with a as first placement. If a ends the search or a child has a completely shared solution, kₐ is the sentinel 6. Otherwise kₐ is the child's K plus one. A terminal action with the held piece is considered once across all eligible X. A terminal action using the new piece is available only on its own bit. Check the spawn of X even when using Hold. The lower key budget includes the swap where needed.

For a nonempty union the recursion is

~~~text
M = union of Mₐ
K = max({0} ∪ { kₐ such that Mₐ = M })
~~~

A common prefix of positive length must start with one placement that works for every letter in M. Conversely, append the optimal common suffix of any such placement. This proves the recurrence by induction. Before the sixth lock, the carry, geometry, replenishment and elapsed time evolve identically under a shared landing. On the sixth lock success is terminal. No later dependence on the new Hold is discarded inside this objective.

[engine.mjs](engine.mjs) needs only a running union, the best common length, and one witness per winning bit. When the union grows, no old individual action can cover it. If the incoming action covers the new union, replace the entire witness table for those bits. If not, retain old witnesses, add the newly covered letters and reset K to zero. When the union stays equal, only a child covering it with a larger kₐ can improve K. A child failing that test even **before** the reachability check cannot improve either output by losing more bits. The search can stop once all letters have a common plan. A memo entry is local to one root and one model. It uses elapsed time, digs, Hold, garbage height and every ordinary row.

This pair is sufficient for a fixed question about preserving **all** winning letters. It is insufficient for ranking different sacrifices under arbitrary weights, maximizing continuation value or optimizing every delay-reward tradeoff. For example, knowing only that no action covers all four winning types does not tell us whether the best fixed first action covers one, two or three. The case study also enumerates every first-action mask to answer that question.

## A certificate without key search

Let D allow only unobstructed drops with room above the cap to rotate and shift. Let G allow every grounded noncolliding placement within the board and spawn constraints. Denote the actual action model by A. The corresponding route sets for each X satisfy D ⊆ A ⊆ G. We may truncate D and still have a lower bound. It follows that Mᴰ ⊆ Mᴬ ⊆ Mᴳ.

**Only after the masks agree** are the three models maximizing the common prefix for the same required letters. Then Kᴰ ≤ Kᴬ ≤ Kᴳ. Equal endpoints certify both quantities. Before mask equality, an easier requirement on fewer letters could give the lower search a longer common prefix. A budget cut, an empty partial search or a mismatch is never used as a negative proof. Getting the full pool and K=6 in a truncated lower search suffices immediately.

The archived [#267](https://github.com/jush0147/DigKiwi/issues/267) dev 34 Hi example illustrates why movement matters. Direct drops recover I alone, while the full model admits I and T. The geometry model allows a shared five-lock plan for I and T. The actual maximum common prefix is two.

## The sharp example

In historical start 41 at 107 locks the observation is Current T, Hold L, Next S J O O I. The two revealed pieces of the current bag are O and I. The new piece X is uniform over T, S, Z, J and L in the assumed model. The observed holes from the top start with 1, 6, 7, 6. The initiating move plays L and retains T. Current is now S. The [certificate](evidence/case41.json) checks three boards from this same observation.

On board A all successes even under arbitrary grounded landings begin with one of two placements. The scalar hand-shape enumerator gives these numbers of six-lock paths with each first placement.

| First placement | X=T | S | Z | J | L |
|---|---:|---:|---:|---:|---:|
| S on the left | 21 | 17 | 0 | 0 | 17 |
| T on the left via Hold | 0 | 0 | 0 | 10 | 27 |

These are relaxed counts. Every positive cell has a direct-drop construction. In particular no first landing can preserve both T and J. An optimal fixed first move can score at most 3/5. Randomizing independently of X cannot beat that maximum. A single yes/no signal, **is X a J**, suffices to reach 4/5. Use T when yes and S otherwise. Each selected branch even admits a common five-lock prefix. This bit is minimal for choosing the first action in the sense of two decision classes, without an entropy claim.

Board B has exactly the same winning set, yet has one common five-lock prefix. In the relaxed enumeration it has 19, 19, 0, 15 and 19 successful routes for T, S, Z, J and L, all starting with S. It cannot commit the sixth landing as well. Every successful route requires six locks. A fixed sixth piece for multiple distinct X must be the held piece. Here the identical first five placements would then also work with Z, whose spawn is no more restrictive than T's, contradicting the negative geometric certificate. The solver separately checks this bound. Wide has a common route for all five. These three possibilities occur at one historical decision with the same piece supply, visible holes, ordinary cell count and number of covered empty cells.

The six-source horizon permits at most five intervening locks between first use of the new information and the piece becoming Current. Board A attains that maximum. This proves there is no universally safe one-lock delay for this objective, even on boards with simple executable witnesses. It does not tell us how often a deployed player should spend more time on these branches.

## Validating only the upper witness

The geometry traversal also produces one covering proof. For every X in its mask there is one route in the proof. By construction these routes share a prefix as long as the computed optimum. Checking every edge of these routes in the real model certifies a lower bound with the very same mask and prefix. The two optima must then coincide. With six locks and at most seven types, the proof has at most 42 action occurrences, fewer distinct geometric checks when actions repeat. An empty geometry mask needs no input construction.

If this validation fails, **the upper bound still holds**. Search the real model and reuse the relaxed cache at identical states. A cached empty mask rules out the entire subtree. At a nonempty state the real search can stop when a constructive solution matches the cached pair. This rule never treats one failed witness as proof of impossibility. A missing cache entry simply receives normal search. See `guided` in [engine.mjs](engine.mjs). This argument uses no assumption about how common easy positions are.

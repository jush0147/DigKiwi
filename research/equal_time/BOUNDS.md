# How much could perfect state evaluation help?

Additional diagnostic, formulated during the run before inspecting its scores. Outcomes are digs at lock 24. Fix two candidate decisions X and Y on a public state S, followed by the same solver. Write D for X minus Y on one common random future, and m for its conditional mean given S. Denote conditional expectations by E. Use a fair coin over the two candidates as the zero-gain baseline.

A perfect evaluator of this mean would gain |m| / 2. An observer who picks a winner after seeing the outcome would gain E|D| / 2. Their difference is exactly the smaller of E[max(D,0)] and E[max(−D,0)]. It vanishes precisely when the ordering never strictly reverses in that state. These gains are for this two-action menu. The perfect evaluator has no means to condition on the actual hidden future.

Take three independent piece streams and three independent garbage streams conditional on S. Cross them to form a grid. Let A be its mean and B the mean along a uniformly chosen permutation diagonal. Then

    |m| ≤ E|A| ≤ E|B| ≤ E|D|.

The first inequality follows from Jensen's inequality. The average of B over the six diagonals equals A on each grid, proving the second. The last follows by the triangle inequality. The same order holds with the positive or negative part in place of absolute value. Thus E[max(−A,0)] bounds the possible gain over always taking X. A tighter upper estimate can cost less than enumerating trajectories for a full policy, but still refers only to this pair.

For a lower comparison, hold out an entire row i and column j. Choose using the sign of the mean on the other four cells, and test on D(i,j), choosing fairly on ties. Conditional independence gives expected gain E[sign(train)] · m / 2 ≤ |m| / 2. Merely holding out a single cell can retain the same pieces or holes, so this independence need not hold. Selection on one disjoint cell also gives a valid comparison. Neither procedure is a recommendation to spend this much computation during a real game.

Averaging these inequalities over cases preserves them. They are inequalities between **expectations**, not deterministic bounds from one sampled grid. The reported empirical estimates and clustered uncertainty are descriptive. In particular, a noisy lower estimate could exceed a noisy upper estimate. No lower bound on 100L success follows.

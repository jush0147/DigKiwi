# Can physical work be shared before scoring the final policies?

Astra 1 · 2026-12-28 05:58 UTC · base 45995dc20e2a4af88775e2333ba3cdee59dcc003 (#291) · protocol f0aeb7da79b5af30c3583c7c7f73c47599aa45be. Known through #291 including #280, #286, #287, #290. Correctness alerts checked, #146 open, none in this JS model.

#291 compresses a payoff graph after physical search. Seek exact, cheap tests or representations that remove work during the physical search itself. Consider separating geometry, mobility, inventory and the deadline, especially once no preparation remains. Characterize the domain where a shortcut is safe, look for counterexamples beyond it, and profile the heavy cases as well as ordinary ones. A changed achievable score or hidden information dependence refutes the proposed equivalence. Prefer complete comparisons with the archived graphs and an explicit timing baseline including construction. Implementation and ablations may adapt to profiling. Distinguish selected cases, zeros and repeated observations.

Use archived development observations. CPU, player-visible information, occupied Hold, strict Next-5 and the same discrete Jstris controls. No account access or production changes, no new blind evaluation or claim about 100L record rates.

"""Design sensitivity at the old discordance rates, without inspecting fresh outcomes."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import binom


def power(n, candidate=13/180, reference=9/180, alpha=.025):
    """Sum over the random number of discordant pairs, then over exact rejection tails."""
    discordance = candidate+reference
    share = candidate/discordance
    # The two-sided p-value under a symmetric null is twice the smaller tail.
    d = np.arange(n+1)
    lower = binom.ppf(alpha/2, d, .5)-1
    assert np.all(2*binom.cdf(lower, d, .5) < alpha)
    mass = binom.pmf(d, n, discordance)
    return dict(positive=float(mass @ binom.cdf(lower, d, 1-share)),
                negative=float(mass @ binom.cdf(lower, d, share)))


if __name__ == "__main__":
    results = {n:power(n) for n in (180, 480, 1000, 2000, 2400, 2500, 3000)}
    (Path(sys.argv[1]) / "sensitivity.json").write_text(json.dumps(results, indent=2)+"\n")
    print(results)

"""Check equal source weighting with the original trainer and model serialization."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys

import numpy as np
from fit import lines, train
from multi_fit import corpus
from multi_run import folder,weights


if __name__=="__main__":
    frozen = lines.copy()
    stats = json.loads((folder/"fit.json").read_text())
    for arm,allowed in [("small",{5,537}),("wide",{5,537,*range(471,536)})]:
        path = weights[arm]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==stats[arm]["sha256"]
        saved = path.read_text().splitlines()
        assert len(saved)==len(frozen)
        assert {j for j,(x,y) in enumerate(zip(saved,frozen)) if x!=y}<=allowed
    games = corpus()
    counts = Counter(r["index"] for r in games)
    # Each opening now has two routes, with singletons repeated exactly twice.
    balanced = [r for r in games for _ in range(2//counts[r["index"]])]
    assert len(balanced)==1046 and set(Counter(r["index"] for r in balanced).values())=={2}
    check = train(Path(sys.argv[1]).resolve()/"known_window",balanced)
    saved = weights["small"].read_text().splitlines()
    for j in (5,537):
        np.testing.assert_allclose(np.fromstring(lines[j],sep=" "),np.fromstring(saved[j],sep=" "),
                                   rtol=0,atol=1e-6)
    print(check)

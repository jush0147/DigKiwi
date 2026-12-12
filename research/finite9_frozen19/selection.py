"""Exact conditional reference for a selector with the same acceptance counts."""
from collections import Counter
from math import comb


def subset_totals(values, k):
    """Count subsets of k distinct sources by their total change in pieces."""
    counts = [Counter() for _ in range(k+1)]
    counts[0][0] = 1
    for i, v in enumerate(values, 1):
        for j in range(min(i,k), 0, -1):
            counts[j].update({s+v:n for s,n in counts[j-1].items()})
    assert sum(counts[k].values()) == comb(len(values), k)
    return counts[k]


def matched_choice(events):
    totals = Counter({0:1})
    groups = {}
    selected = sum(r["delta"] for r in events if r["take"])
    for task in ("fresh9","cap9"):
        rows = [r for r in events if r["task"]==task]
        k = sum(r["take"] for r in rows)
        groups[task] = dict(eligible=len(rows), accepted=k)
        part = subset_totals([r["delta"] for r in rows], k)
        joint = Counter()
        for s,m in totals.items():
            for d,n in part.items():
                joint[s+d] += m*n
        totals = joint
    assert totals[selected] > 0
    count = sum(totals.values())
    return dict(groups=groups, subsets=count, selected_total=selected,
                random_mean_total=sum(s*n for s,n in totals.items())/count,
                fraction_as_good=sum(n for s,n in totals.items() if s<=selected)/count,
                totals=dict(totals))

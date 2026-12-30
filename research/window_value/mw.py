"""Exact maximum-weight independent set. Rows are bit masks, no solver."""

from functools import lru_cache


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def optimize(active, conflicts, prices):
    # One vertex for each minimally blocked way to lose a premium value.
    vertices = [(w, B) for w in sorted(active) for B in conflicts.get(w, [frozenset()])]
    ids = {w: 0 for w in active}
    for i, (w, B) in enumerate(vertices):
        ids[w] |= 1 << i
    adj = [0] * len(vertices)
    for i, (w, B) in enumerate(vertices):
        adj[i] |= ids[w] ^ (1 << i)
        for u in B:
            adj[i] |= ids[u]
            for v in bits(ids[u]):
                adj[v] |= 1 << i
    weights = [prices[w] for w, B in vertices]

    @lru_cache(None)
    def solve(mask):
        if not mask:
            return (0, 0)
        # Isolated vertices and degree-one vertices no lighter than their neighbor.
        forced = 0
        for v in bits(mask):
            near = adj[v] & mask
            if not near or (
                near.bit_count() == 1 and weights[v] >= weights[near.bit_length() - 1]
            ):
                if not adj[v] & forced:
                    forced |= 1 << v
        if forced:
            delta = sum(weights[v] for v in bits(forced))
            rest = mask ^ forced
            for v in bits(forced):
                rest &= ~adj[v]
            val, ans = solve(rest)
            return (val + delta, ans | forced)
        # Build one connected component.
        cur = mask & -mask
        found = cur
        while cur:
            v = (cur & -cur).bit_length() - 1
            more = adj[v] & mask & ~found
            found |= more
            cur = (cur ^ (1 << v)) | more
        if found != mask:
            a, r = solve(found)
            b, s = solve(mask ^ found)
            return (a + b, r | s)
        # Closed-neighborhood domination.
        for v in bits(mask):
            near = adj[v] & mask
            for u in bits(near):
                if weights[u] >= weights[v] and not adj[u] & mask & ~(near | (1 << v)):
                    return solve(mask ^ (1 << v))
        v = max(bits(mask), key=lambda u: (adj[u] & mask).bit_count())
        # Non-adjacent twins can be taken or discarded together.
        same = sum(1 << u for u in bits(mask) if adj[u] & mask == adj[v] & mask)
        rest = mask ^ same
        a, r = solve(rest & ~adj[v])
        return max((a + sum(weights[u] for u in bits(same)), r | same), solve(rest))

    best, selected = solve((1 << len(vertices)) - 1)
    winners = {vertices[v][0] for v in bits(selected)}
    assert sum(prices[w] for w in winners) == best
    assert all(not adj[v] & selected for v in bits(selected))
    return winners, solve.cache_info().currsize

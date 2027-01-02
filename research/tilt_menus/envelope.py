"""Exact worst-case differences of optimal scores, without listing policy sets."""
from functools import cache, reduce
from operator import or_


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


class Limit(Exception):
    pass


class Game:
    """Every node is a leaf, a maximum, or an independent sum on disjoint worlds."""

    def __init__(self, worlds):
        self.worlds = worlds
        self.nodes = []
        self.ids = {}
        self.support = []
        self.fixed = self.leaf(0)
        buckets = {}
        for i, (_, r, s) in enumerate(worlds):
            a, b = [1 if x in (0, 9) else 2 for x in (r, s)]
            key = 272*a*b//(18-a)
            buckets[key] = buckets.get(key, 0) | (1 << i)
        self.buckets = list(buckets.items())

    def mass(self, mask):
        return sum(c*(b & mask).bit_count() for c, b in self.buckets)

    def intern(self, key, support):
        if key not in self.ids:
            self.ids[key] = len(self.nodes)
            self.nodes.append(key)
            self.support.append(support)
        return self.ids[key]

    def leaf(self, mask):
        return self.intern(('leaf', mask), mask)

    def combine(self, op, seq):
        # Flatten and absorb duplicates. Never delete a choice at a
        # maximum just because its UNION of supports is smaller.
        parts = []
        fixed = 0
        for x in seq:
            kind, children = self.nodes[x]
            for y in children if kind == op else (x,):
                if not y:
                    continue
                if op == '+' and self.nodes[y][0] == 'leaf':
                    assert not fixed & self.support[y]
                    fixed |= self.support[y]
                else:
                    parts.append(y)
        if fixed:
            parts.append(self.leaf(fixed))
        if not parts:
            return 0
        if op == 'max':
            parts = sorted(set(parts))
            sure = [self.support[j] for j in parts if self.nodes[j][0] == 'leaf']
            parts = [j for j in parts if not any(
                self.support[j] & ~v == 0 and self.leaf(v) != j for v in sure)]
        if len(parts) == 1:
            return parts[0]
        u = reduce(or_, (self.support[j] for j in parts))
        if op == '+':
            assert sum(self.support[j].bit_count() for j in parts) == u.bit_count()
        return self.intern((op, tuple(sorted(parts))), u)

    def either(self, seq):
        return self.combine('max', seq)

    def total(self, seq):
        return self.combine('+', seq)

    def responses(self, low, high, limit=25000):
        """Return a score oracle (with witness support), and an adversarial oracle."""
        S, N, mass = self.support, self.nodes, self.mass
        calls = [0]

        work = [0]

        def price(u, tilt=0):
            return evaluate(u, tilt & S[u])

        @cache
        def evaluate(u, tilt):
            work[0] += 1
            if work[0] > 500000:
                raise Limit()
            kind, arg = N[u]
            if kind == 'leaf':
                return low*mass(arg) + (high-low)*mass(arg & tilt), arg
            if kind == 'max':
                return max(price(x, tilt) for x in arg)
            scores = [price(x, tilt) for x in arg]
            return sum(s for s, _ in scores), sum(w for _, w in scores)

        def components(a, b):
            # Connected components of the overlap graph of additive terms.
            xs = N[a][1] if N[a][0] == '+' else (a,)
            ys = N[b][1] if N[b][0] == '+' else (b,)
            terms, masks = [], [0, 0]
            for i, side in enumerate((xs, ys)):
                for v in side:
                    if N[v][0] == 'leaf':
                        masks[i] |= S[v]
                    else:
                        terms.append((v, i))
            # Fixed successes are linear. Split them across the other
            # player's choice components instead of tying those together.
            while terms:
                u, i = terms.pop()
                seen = S[u]
                part = [[], []]
                part[i].append(u)
                old = -1
                while old != len(terms):
                    old = len(terms)
                    other = []
                    for v, j in terms:
                        if seen & S[v]:
                            seen |= S[v]
                            part[j].append(v)
                        else:
                            other.append((v, j))
                    terms = other
                for j in range(2):
                    part[j].append(self.leaf(masks[j] & seen))
                    masks[j] &= ~seen
                yield tuple(self.total(p) for p in part)
            if any(masks):
                yield tuple(map(self.leaf, masks))

        @cache
        def gap(a, b):
            """max_z h_a(z) - h_b(z), plus one maximizing high-price mask z."""
            calls[0] += 1
            if calls[0] > limit:
                raise Limit()
            if a == b:
                return 0, 0
            op, choices = N[a]
            other, replies = N[b]
            if op == 'leaf':
                return high*mass(S[a]) - price(b, S[a])[0], S[a]
            if other == 'leaf':
                tilt = S[a] & ~S[b]
                return price(a, tilt)[0] - low*mass(S[b]), tilt
            if op == 'max':
                return max(gap(x, b) for x in choices)
            parts = list(components(a, b))
            if len(parts) > 1:
                pairs = [gap(x, y) for x, y in parts]
                return sum(v for v, _ in pairs), sum(t for _, t in pairs)
            # A fixed policy y gives an upper bound attained against
            # y at tilt support(a) minus y. Test that tilt against all b.
            y = price(b, S[b])[1]
            test = S[a] & ~y
            if price(b, test)[0] == low * mass(y):
                return price(a, test)[0] - low * mass(y), test
            if other == 'max':
                # Relaxation: let the adversary know which rival is being used.
                bound, tilt = min(gap(a, x) for x in replies)
                if price(a, tilt)[0] - price(b, tilt)[0] == bound:
                    return bound, tilt
            # Expose one component's policy choice, leaving the others factored.
            p = max((u for u in choices if N[u][0] == 'max'),
                    key=lambda u: S[u].bit_count())
            rest = [u for u in choices if u != p]
            return max(gap(self.total(rest + [x]), b) for x in N[p][1])

        @cache
        def excess(a, b):
            """Return a strictly losing tilt for b, or certify no loss."""
            if a == b or (N[b][0] == 'max' and a in N[b][1]):
                return 0, 0
            if N[a][0] == 'max':
                for x in N[a][1]:
                    d, t = excess(x, b)
                    if d:
                        return price(a, t)[0] - price(b, t)[0], t
                return 0, 0
            y = price(b, S[b])[1]
            if price(a, S[a] & ~y)[0] <= low * mass(y):
                return 0, 0
            for t in (S[a], price(a, S[a])[1], price(a, S[a] & ~y)[1]):
                d = price(a, t)[0] - price(b, t)[0]
                if d > 0:
                    return d, t
            if N[b][0] == 'max':
                for u in sorted(N[b][1], key=lambda x: -price(x, S[x])[0]):
                    d, t = excess(a, u)
                    if not d:
                        return 0, 0
                    d = price(a, t)[0] - price(b, t)[0]
                    if d > 0:
                        return d, t
            d, t = gap(a, b)
            return (d, t) if d > 0 else (0, 0)

        return price, excess, calls


def compile_game(items):
    """Build separate trees per opening. No favorable-world intersection across rivals."""
    worlds = sorted({(z['w'], z['R'], s) for z in items for s in bits(z['mask'])})
    ids = {w: j for j, w in enumerate(worlds)}
    game = Game(worlds)
    root = {}
    for z in items:
        w, r = z['w'], z['R']
        tree = root
        for t, m in enumerate(z['stem'], 1):
            # Once all signals have arrived, any surviving route suffices.
            edges = tree.setdefault(m, {})
            if t >= z['jS'] and t >= len(w):
                assert t >= z['jR']
                label = (w, r, 'done')
                mask = sum(1 << ids[w, r, s] for s in bits(z['mask']))
                edges[label] = edges.get(label, 0) | mask
                break
            if t >= z['jS']:
                # Both holes, but not yet the whole word. Keep separate histories
                # for S. At these early disclosures the spare lock is already used.
                break
            tree = edges.setdefault((w[:t], r if t >= z['jR'] else -1, None), {})
        else:
            raise ValueError('incomplete disclosure')
        if t < len(w):
            assert t == 1 and len(w) == 2 and t >= z['jR']
            for s in bits(z['mask']):
                child = edges.setdefault((w[:t], r, s), {})
                node = child.setdefault(z['stem'][1], {})
                node[w, r, s] = 1 << ids[w, r, s]

    def after(edges):
        return game.total(game.leaf(k) if isinstance(k, int)
                          else game.either(after(a) for a in k.values())
                          for k in edges.values())

    return game, sorted(root), [after(root[m]) for m in sorted(root)]

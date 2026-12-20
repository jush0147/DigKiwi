"""Integer Bellman evaluation in a restricted family of public constructions."""
from collections import defaultdict
from fractions import Fraction
from functools import cache
from itertools import permutations
from blocks import STAGES, UNIQUE, clear, pack, LOOKUP
from geometry import PIECES
from cover import BAGS

W = {str(x): (1 if x in (0, 9) else 2) for x in range(10)}
BASE = 16*17


def step(prev, x):
    return 0 if x == prev else W[x] * (BASE // (18-W[prev]))


def path_mass(word):
    n = 1
    for a, b in zip(word, word[1:]):
        n *= step(a, b)
    return n


def opening_mass(covers):
    # The fixed bridge starts in 9, ends in 3. Draws past bag 2 are still free.
    n = sum(b.bit_count()*W[h[0]]*path_mass(h+"967613") for h,b in covers.items())
    return Fraction(n, len(BAGS) * 5040 * 18 * BASE**11)


def possible(bag):
    states = {("", "O")}
    for p in bag:
        states = {(prefix+a,b) for prefix,h in states for a,b in ((p,h),(h,p))}
    return {order for order,h in states if h == "O"}


@cache
def by_order(last):
    d = defaultdict(list)
    for t in permutations(PIECES, 4 if last else 7):
        b = "".join(t)
        for order in ([b] if last else possible(b)):
            d[order].append(b)
    return d


def groups(rows, key):
    buckets = defaultdict(list)
    for row in rows:
        buckets[key(row)].append(row)
    return buckets.values()


def strategy(rows, preview=1, refill=True, turn=0):
    """Select one causal path per distinct feasible hole word, or fail.

    A no-clear O reveals the rest. Before that, require common actions
    across all indistinguishable words, including alternative O timings.
    """
    if len({h for h, _, _ in rows}) == 1:
        return [min(rows)]
    _, moves, r = rows[0]
    digs = turn - moves[:3*turn:3].count("O")
    n = len(rows[0][0]) if refill and 0 <= r < turn else digs+preview
    chosen = []
    for same in groups(rows, lambda t: t[0][:n]):
        count = len({h for h, _, _ in same})
        for branch in groups(same, lambda t: t[1][3*turn:3*turn+3]):
            if len({h for h, _, _ in branch}) != count:
                continue
            solution = strategy(branch, preview, refill, turn+1)
            if solution is not None:
                chosen.extend(solution)
                break
        else:
            return None
    return chosen


def within(j, moves, height):
    cap = pack(STAGES[j])
    for i in range(0, len(moves), 3):
        cap |= LOOKUP[moves[i:i+3]][1]
        if cap >> (10*height):
            return False
        cap = clear(cap)
    return True


def catalog(geo, reach, name):
    tables, policies, counts = {}, {}, {}
    assert all(v != "unknown" for v in reach.values())
    for j in UNIQUE:
        paths = [(h, m, r) for h, m, r, tests in geo[str(j)]
                 if (not tests or (name == "all" and all(reach[k] for k in tests)))
                 and within(j, m, {"low":3, "four":4}.get(name, 5))]
        assert len({m for h, m, r in paths}) == len(paths)
        table = defaultdict(list)
        for h, m, r in paths:
            for bag in by_order(j == 14)[m[::3]]:
                table[bag].append((h, m, r))
        policy = {}
        for bag, rows in sorted(table.items()):
            chosen = strategy(rows)
            assert chosen and len(chosen) == len({h for h, m, r in rows})
            assert {h for h, m, r in chosen} == {h for h, m, r in rows}
            policy[bag] = sorted(chosen)
        tables[j] = table
        policies[j] = policy
        counts[j] = dict(start=STAGES[j], end=STAGES[j+1], paths=len(paths),
                         bags=len(table), bag_words=sum(map(len, policy.values())),
                         fail_fixed_three=sum(strategy(rows, 3, False) is None
                                              for rows in table.values()))
    return tables, policies, counts


def transfer(table, last, continuation, commit):
    # Evaluate two restrictions. Pick one full route at segment entry,
    # or count the entire union of compatible words (one count per word).
    # The constructive strategy above attains the union pointwise.
    k, draws = (4, 840) if last else (6, 5040)
    result = {}
    for g in range(3, 10):
        visible = min(k, g) if commit else k
        first = defaultdict(int)
        for rows in table.values():
            best = defaultdict(int)
            for h, m, r in rows:
                after = max(3, (9+r if r >= 0 else g)-k)
                if not last:
                    after = min(after, continuation["remaining"])
                value = path_mass(h) * (1 if last else continuation[after, h[-1]])
                prefix = h[:visible]
                best[prefix] = max(best[prefix], value)
            for prefix, value in best.items():
                first[prefix[0]] += value
        for prev in W:
            result[g, prev] = sum(step(prev, x)*v for x, v in first.items())
    result["remaining"] = k if last else continuation["remaining"]+k
    return result, draws*BASE**k


def evaluate(covers, tables, commit):
    v, denom = None, 1
    for j in reversed(range(15)):
        idx = j % 5 if j < 12 else j
        v, factor = transfer(tables[idx], j == 14, v, commit)
        denom *= factor
        # Seeing more cannot hurt. At a boundary with >k visible rows a
        # larger exit height dominates for the same word, for every suffix.
        for x in W:
            col = [v[g, x] for g in range(3, 10)]
            assert sorted(col) == col and (commit or len(set(col)) == 1)
    assert v["remaining"] == 88
    return opening_mass(covers) * Fraction(v[3, "3"], denom)


def measure(covers, geo, reach):
    p = {}
    results = {"through_lock_13": str(opening_mass(covers))}
    for name in ("low", "four", "straight", "all"):
        tables, policies, counts = catalog(geo, reach, name)
        results[name] = counts
        for commit in (True, False):
            key = name+("_commit" if commit else "_public")
            p[key] = evaluate(covers, tables, commit)
            results[key] = dict(exact=str(p[key]), decimal=f"{float(p[key]):.12e}")
            print(key, results[key]["decimal"])
    results["involution"] = symmetry(geo, reach)
    assert p["all_public"] == 8*p["straight_public"]
    results["four_over_three"] = float(p["four_public"]/p["low_public"])
    results["five_over_four"] = float(p["straight_public"]/p["four_public"])
    results["height_factor"] = float(p["straight_public"]/p["low_public"])
    results["adaptive_factor"] = float(p["all_public"]/p["all_commit"])
    results["movement_factor"] = float(p["all_public"]/p["straight_public"])
    return results, policies


def symmetry(geo, reach):
    """Prove the factor 2 per visit by a weight-preserving involution."""
    valid = [(h, m, r, t) for h, m, r, t in geo["0"] if all(reach[k] for k in t)]
    direct = {(h, m, r) for h, m, r, t in valid if not t}
    bent = {(h, m, r) for h, m, r, t in valid if t}
    assert len(direct) == len(bent) == 560
    previous = {"3"} | {h[-1] for h, m, r, t in geo["4"] if all(reach[k] for k in t)}
    assert not previous.intersection("579")
    for h, m, r in direct | bent:
        rel = "".join(x for x in m if x in "JLT")
        assert rel in (("TJL", "TLJ") if (h, m, r) in direct else ("JTL", "LTJ"))
        early = min("59", key=h.index)
        piece, code = ("J", "J15") if early == "5" else ("L", "L38")
        swap = str.maketrans("7"+early, early+"7")
        other = h.translate(swap)
        twin = m.replace("T26", "...").replace(code, "T26").replace("...", code)
        assert (other, twin, r) in (bent if (h, m, r) in direct else direct)
        assert other[-1] == h[-1]
        for x in previous:
            assert path_mass(x+h) == path_mass(x+other)
        rename = str.maketrans("T"+piece, piece+"T")
        assert {b.translate(rename) for b in by_order(False)[m[::3]]} == set(by_order(False)[twin[::3]])
    return dict(predecessors=sorted(previous), pairs=len(direct))

"""Solve a shared success graph. Never inspect the full (a,b,e,w) relation."""
import itertools
import json
import sys
import time
from functools import reduce
from operator import or_

sys.path.insert(0, '../exit_choice')
from dual import minimum_cover


def merge(seq):
    return reduce(or_, seq, 0)


def maximal(items):
    ans = []
    for v in sorted(set(items), key=lambda m: (-m.bit_count(), m)):
        if v and all(v & u != v for u in ans):
            ans.append(v)
    return ans


class Game:
    def __init__(self, x, rows):
        self.words = x['words']
        self.groups = [sum(1 << i for i, w in enumerate(self.words) if w[0] == q)
                       for q in sorted({w[0] for w in self.words})]
        self.nodes = [s for s, _ in rows]
        self.edges = [edges for _, edges in rows]
        self.cut = x['cross']
        self.pairs = {a: {b: m & n for b, n, _ in self.edges[a]}
                      for a, m, _ in self.edges[0]}
        self.before = [i for i, (n, d, _, _) in enumerate(self.nodes)
                       if n >= 2 and d < self.cut]
        self.at = {j for i, actions in enumerate(self.edges) if self.nodes[i][1] < self.cut
                   for j, m, _ in actions if self.nodes[j][1] == self.cut}
        self.all = (1 << len(self.words)) - 1

    def frontier(self):
        possible = []
        for choices in self.pairs.values():
            blocks = [maximal(m & q for m in choices.values()) or [0] for q in self.groups]
            possible.extend(merge(z) for z in itertools.product(*blocks))
        return maximal(possible)

    def restrict(self, keep):
        # ok[v] covers continuation from v. Gate only the transition *into* the cut.
        ok = [self.all] * len(self.nodes)
        for i in reversed(self.before):
            ok[i] = merge(mask & ok[j] for j, mask, _ in self.edges[i]
                          if self.nodes[j][1] < self.cut or j in keep)
        allowed = {}
        for a, bs in self.pairs.items():
            for b, m in bs.items():
                e = a if self.nodes[a][1] == self.cut else b if self.nodes[b][1] == self.cut else None
                allowed[a, b] = m & ok[b] if e is None or e in keep else 0
        return allowed, ok

    def choices(self, goal):
        # First and second decisions that could meet this target with no exit restriction.
        opt = {}
        for a, bs in self.pairs.items():
            groups = {}
            for q in self.groups:
                need = q & goal
                if not need:
                    continue
                groups[need] = [b for b, m in bs.items() if m & need == need]
                if not groups[need]:
                    break
            else:
                opt[a] = groups
        assert opt
        return opt

    def separate(self, opt, allowed):
        fail = []
        for a, groups in opt.items():
            lost = []
            for need, bs in groups.items():
                if all(need & ~allowed[a, b] for b in bs):
                    lost.append((len(bs), need))
            if not lost:
                return None
            _, need = min(lost)
            for b in groups[need]:
                missing = need & ~allowed[a, b]
                fail.append((a, b, missing & -missing))
        return fail

    def answers(self, fail):
        # Simultaneously propagate all failed obligations. At the first crossing,
        # the edge already certifies that its destination has a successful suffix.
        send = {}
        hits = set()
        for a, b, v in fail:
            if self.nodes[a][1] == self.cut:
                hits.add(a)
            elif self.nodes[b][1] == self.cut:
                hits.add(b)
            else:
                send[b] = send.get(b, 0) | v
        for i in self.before:
            if i not in send:
                continue
            for j, mask, _ in self.edges[i]:
                w = mask & send[i]
                if not w:
                    continue
                if self.nodes[j][1] == self.cut:
                    hits.add(j)
                else:
                    send[j] = send.get(j, 0) | w
        return sorted(hits)

    def menu(self, goals):
        opt = {t: self.choices(t) for t in goals}
        clauses = []
        while True:
            keep = minimum_cover([c[2] for c in clauses])
            allowed, _ = self.restrict(set(keep))
            for t in goals:
                fail = self.separate(opt[t], allowed)
                if fail is not None:
                    reply = self.answers(fail)
                    assert reply and not set(keep).intersection(reply)
                    clauses.append([t, fail, reply])
                    break
            else:
                return [keep, clauses]

    def play(self, goal, exits):
        keep = set(exits)
        allowed, ok = self.restrict(keep)
        for a, bs in self.pairs.items():
            plan = {}
            for q in self.groups:
                need = q & goal
                if not need:
                    continue
                b = next((b for b in bs if allowed[a, b] & need == need), None)
                if b is None:
                    break
                for i, w in enumerate(self.words):
                    if not (1 << i) & need:
                        continue
                    at = 0
                    path = []
                    cut = None
                    while self.edges[at]:
                        for j, m, cmd in self.edges[at]:
                            if at == 0 and j != a or at == a and j != b:
                                continue
                            if not m & ok[j] & (1 << i):
                                continue
                            if self.nodes[at][1] < self.cut == self.nodes[j][1]:
                                if j not in keep:
                                    continue
                                cut = j
                            path.append(cmd)
                            at = j
                            break
                        else:
                            raise AssertionError("broken policy path")
                    assert cut in keep
                    plan[w] = [[a, b, cut], path]
            else:
                assert len(plan) == goal.bit_count()
                return plan
        raise AssertionError("uncovered target")


def solve(x, data):
    kind, oracle, _, graph = data
    if not oracle:
        assert kind == 'zero' and not graph
        return None
    g = Game(x, graph)
    assert oracle == merge(m for b in g.pairs.values() for m in b.values())
    goals = g.frontier()
    val = goals[0].bit_count()
    # Compare an advance commitment, actual timing, and an early second reveal.
    fixed = max(m.bit_count() for bs in g.pairs.values() for m in bs.values())
    advance = max(merge(bs.values()).bit_count() for bs in g.pairs.values())
    assert fixed <= val <= advance <= oracle.bit_count()
    if kind == 'fixed':
        assert goals == [oracle] and len(g.at) == 1
        joint = [sorted(g.at), []]
        options = {goals[0]: joint}
    else:
        joint = g.menu(goals)
        options = {t: (joint if len(goals) == 1 else g.menu([t]))
                   for t in goals if t.bit_count() == val}
    chosen = min(options, key=lambda t: (len(options[t][0]), t))
    play = {t: g.play(t, joint[0]) for t in goals}
    extra = g.play(chosen, options[chosen][0]) if joint[0] != options[chosen][0] else None
    return [goals, [fixed, val, advance, oracle.bit_count()], len(g.at),
            joint, options if len(goals) > 1 else {}, chosen, play, extra]


def read(path):
    with open('target/' + path) as f:
        yield from map(json.loads, f)


if __name__ == '__main__':
    for x, graph in zip(read(sys.argv[1]), read(sys.argv[2]), strict=True):
        start = time.perf_counter_ns()
        print(json.dumps(solve(x, graph), separators=(',', ':')), flush=True)
        print(time.perf_counter_ns() - start, file=sys.stderr)

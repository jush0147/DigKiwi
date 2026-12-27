"""Relabel the first-crossing edges of the *same* graph at all dig depths."""
import collections
import json
import solve
from solve import read


class Seeded(solve.Game):
    def menu(self, goals):
        # If there are many actions, bootstrap using a common challenge word.
        # Every original constraint is still checked, even if a seed is redundant.
        if self.cut < 5:
            return super().menu(goals)
        opt = {t: self.choices(t) for t in goals}
        clauses = []
        for t, branches in opt.items():
            for i in range(len(self.words)):
                v = 1 << i
                if not t & v:
                    continue
                fail = [(a,b,v) for a,groups in branches.items()
                        for need,bs in groups.items() if need & v for b in bs]
                reply = self.answers(fail)
                if any(set(row[2]) <= set(reply) for row in clauses):
                    continue
                clauses = [row for row in clauses if not set(row[2]) > set(reply)]
                clauses.append([t,fail,reply])
        while True:
            keep = solve.minimum_cover([row[2] for row in clauses])
            allowed, _ = self.restrict(set(keep))
            for t in goals:
                fail = self.separate(opt[t],allowed)
                if fail is not None:
                    reply = self.answers(fail)
                    assert reply and not set(keep).intersection(reply)
                    clauses.append([t,fail,reply])
                    break
            else:
                return [keep,clauses]


def profile(x,g,id,log,out):
    values = []
    base = None
    for c in range(1,x['left']):
        s = solve.solve(dict(x,cross=c),g)
        if not s:
            values.append([0,0,0,0])
            continue
        goals, timing, _, joint, options, best, plans, extra = s
        if base is None:
            base = [goals,timing]
        assert base == [goals,timing]
        menu = options.get(best,joint)
        def labels(paths):
            return {(a,b,e,w[:max(0,g[3][e][0][0]-6)])
                    for w, ((a,b,e),_) in paths.items()}
        sig = labels(extra or plans[best])
        fam = set.union(*(labels(v) for v in plans.values()))
        values.append([len(menu[0]),len(joint[0]),len(sig),len(fam)])
        print(json.dumps([id,c,s],separators=(',',':')),file=out)
    for j in [0,1]:
        log[j]['drops'] += any(v[j]>u[j] for v,u in zip(values,values[1:]))
        log[j]['jump_1_6'] += values[-2][j]==1 and values[-1][j]==6
        log[j]['jump'] += values[-2][j]<values[-1][j]
        log[j]['positive'] += values[0][j]>0
        for k, v in enumerate(values[1:],1):
            if not v[j]:
                continue
            assert all(t[j]<=v[2+j] for t in values[:k])
            log[j]['comparisons']+=1
            log[j]['certified']+=v[j]==v[2+j]
    return values


if __name__=='__main__':
    solve.Game = Seeded
    with open('target/sweep','w') as f, open('target/profiles','w') as p:
        stats = {tag:[collections.Counter(),collections.Counter()] for tag in 'HVP'}
        for ix,gr in [('all','full'),('probe','pgraph')]:
            for i,(x,g) in enumerate(zip(read(ix),read(gr),strict=True)):
                if ix=='probe' and g[0]!='circuit':
                    continue
                tag = 'P' if ix=='probe' else 'H' if i<196 else 'V'
                id = tag+str(i-196 if tag=='V' else i)
                values = profile(x,g,id,stats[tag],f)
                print(json.dumps([id,values],separators=(',',':')),file=p,flush=True)
        for tag,records in stats.items():
            print(tag,*(dict(d) for d in records))

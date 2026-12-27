"""Check the recuts by expanding triples in the audit only, without the cut solver."""
from collections import Counter
from audit import read, reconstruct, proof, front, precompute, key, evaluate


def check():
    records = iter(read('sweep'))
    profiles = iter(read('profiles'))
    counts = Counter()
    for a, b in [('all','full'),('probe','pgraph')]:
        for i, (x, data) in enumerate(zip(read(a), read(b), strict=True)):
            if a=='probe' and data[0]!='circuit':
                continue
            tag = 'P'+str(i) if a=='probe' else 'H'+str(i) if i<196 else 'V'+str(i-196)
            source, vals = next(profiles)
            assert source==tag
            if not data[1]:
                assert not any(any(z) for z in vals)
                continue
            nodes = data[3]
            ref = [None,{str(j):row[0] for j,row in enumerate(nodes)}]
            labels = {j:j for j in range(len(nodes))}
            assert len({key(u) for u,e in nodes})==len(nodes)
            B = {q:sum(1<<j for j,w in enumerate(x["words"]) if w[0]==q)
                 for q in sorted({w[0] for w in x['words']})}
            for c, (small,wide,_,_) in enumerate(vals,1):
                name, cc, s = next(records)
                assert (name,cc)==(tag,c)
                d = reconstruct(dict(x,cross=c),ref,data)
                F,O = precompute(d)
                goals, rates, _, joint, options, chosen, plays, extra = s
                assert front(F,B)==goals and evaluate(F,B)==rates[1]
                proof(labels,F,B,goals,joint)
                assert len(joint[0])==wide
                if len(goals)>1:
                    assert set(map(int,options))=={v for v in goals if v.bit_count()==rates[1]}
                    for t,cert in options.items():
                        proof(labels,F,B,[int(t)],cert)
                    assert min(len(cert[0]) for cert in options.values())==small
                else:
                    assert wide==small
                counts[tag[0]]+=1
                for goal, plan in list(plays.items())+([(str(chosen),extra)] if extra else []):
                    assert sum(1<<x['words'].index(w) for w in plan)==int(goal)
                    cmds = {}
                    menu = options[goal][0] if plan is extra else joint[0]
                    for w,(triple,seq) in plan.items():
                        bit = 1<<x['words'].index(w)
                        assert triple[2] in menu and bit & d[tuple(triple)]
                        for n,cmd in enumerate(seq):
                            assert cmds.setdefault((n,w[:n]),cmd)==cmd
    assert next(records,None) is next(profiles,None) is None
    print('recut tables and certificate checks',dict(counts))


if __name__=='__main__':
    check()

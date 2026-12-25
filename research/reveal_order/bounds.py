"""Certify an optimal move without necessarily identifying the optimal value."""
from pathlib import Path
from collections import defaultdict,Counter
from functools import reduce
from operator import or_
import csv,json,sys
from sample import load,panel,packet
from scores import recover,roots,first,pair,value
from independent import wordlist

def pool(table,prefix,bits):
    groups=defaultdict(list)
    for path,h in table.items():
        if path[:len(prefix)]==prefix and h&bits:
            groups[path[len(prefix)]].append(h&bits)
    return groups

def certify(lo,hi):
    # L = a single fixed prefix, U = independent continuation per word.
    # No distributional inference or tie convention is required.
    left={a:max(h.bit_count() for h in v) for a,v in lo.items()}
    right={a:reduce(or_,v,0).bit_count() for a,v in hi.items()}
    assert left.keys()<=right.keys() and all(left[a]<=right[a] for a in left)
    winners=[a for a in left if all(a==b or left[a]>=right[b] for b in right)]
    return sorted(winners),left,right

def compute(folder):
    obs=panel()
    low,high=recover(folder)
    direct,outer=(load(folder,model) for model in ('direct','outer'))
    counts=Counter()
    logs=[]
    unresolved=[]
    allbits=(1<<24)-1
    for k,o in obs.items():
        lower=low.get(k,{})
        upper=high.get(k,{})
        x,y=roots(lower),roots(upper)
        assert x.keys()==y.keys()
        for move in x:
            # Monotone quantities only. Tied repeated-oracle scores need not
            # be monotone, so they are not used for the certificate.
            assert all(x[move][n]==y[move][n] for n in 'FMDHSR')
        assert reduce(or_,lower.values(),0)==reduce(or_,upper.values(),0)
        if not y:
            counts['zero']+=1
            continue
        counts['positive']+=1
        names,left,right=certify(pool(lower,(),allbits),pool(upper,(),allbits))
        assert names
        counts['multiple_positive_roots']+=len(y)>1
        counts['certified_moves']+=len(names)
        counts['closed_value']+=max(left.values())==max(right.values())
        cheap=certify(pool(direct.get(k,{}),(),allbits),pool(outer[k],(),allbits))[0]
        counts['direct_vs_outer_certificate']+=bool(cheap)
        s=max(v['S'] for v in x.values())
        assert all(x[a]['S']==s for a in names+cheap)
        for which in ['F','R']:
            vmax=max(v[which] for v in x.values())
            opts=[v['S'] for v in x.values() if v[which]==vmax]
            counts[which+'_no_optimum']+=max(opts)<s
            counts[which+'_bad_tie']+=min(opts)<s
        bag=packet(o)[2]
        words=wordlist(bag)
        for a in names:
            for j,g in enumerate(first):
                assert all((w[0]==bag[j])==bool(g>>z&1) for z,w in enumerate(words))
                p=pool(lower,(a,),g)
                q=pool(upper,(a,),g)
                if not q:continue
                counts['second_live']+=1
                counts['second_multiple']+=len(q)>1
                safe,l,r=certify(p,q)
                if not safe:
                    counts['second_need_exact']+=1
                    parts=[z for z in pair if z&g]
                    lower_best={b:value(t,parts) for b,t in p.items()}
                    upper_best={b:value(t,parts) for b,t in q.items()}
                    assert lower_best==upper_best
                    unresolved.append(dict(key=k,root=a,first_reveal=bag[j],
                                           fixed=l,optimistic=r,strict=lower_best))
        for a in sorted(x):
            logs.append([*k,a,*(x[a][n] for n in 'FMDHSR'),int(a in names),int(a in cheap)])
    with (folder/'roots.csv').open('w') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['game','locked','move',*'FMDHSR','certified','direct_vs_outer'])
        out.writerows(logs)
    out=dict(counts=counts,resolve_by_conditioning=unresolved)
    (folder/'bounds.json').write_text(json.dumps(out,indent=2)+'\n')
    print(counts,unresolved)
if __name__=='__main__':compute(Path(sys.argv[1]))

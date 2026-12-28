"""Compare reachable masks using only the published example observations and first locks."""
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import subprocess

cases=json.loads(Path('cases.json').read_text())
inputs=[]
for r in cases:
    o=r['o']
    assert o['g']==4 and len(o['ready'])==6
    for key in 'ab':
        inputs.append([r['i'],o['a'],o['h'],o['ready'],o['held'],r[key],o['last']])
encoded=''.join(json.dumps(row)+'\n' for row in inputs)
output=subprocess.check_output(['target/release/reveal-check'], text=True,input=encoded)
Path('target/raw').write_text(output)

rows=list(map(json.loads,output.splitlines()))
assert len(rows)==36
for rec in cases:
    i=rec['i']
    legal=sorted(set('0123456789')-{rec['o']['h'][-1]})
    fs=[]
    for k,n in [('a','low'),('b','high')]:
        first=rec[k]
        d=defaultdict(str)
        keys={}
        found=[]
        for j,f,x,calls,v in rows:
            if j!=i or f!=first:continue
            found.append(str(x))
            for prefix,(path,count) in v.items():
                d[prefix]+=str(x)
                acts=path.split()
                assert 5<=len(acts)<=6 and max(map(len,acts))<=40
                for m in range(1,len(prefix.split())+1):
                    k0=' '.join(prefix.split()[:m])
                    assert keys.setdefault(k0,acts[:m])==acts[:m]
        assert found==legal
        assert dict(d)==rec[n],(d,rec[n])
        fam={frozenset(mask) for mask in d.values()}
        keep=sorted(''.join(sorted(a)) for a in fam if not any(a<b for b in fam))
        fs.append(keep)
        print(i,first,'prefixes',len(d),'prefix/hole',sum(map(len,d.values())),'maximal',keep)
        for p,m in sorted(d.items()):
            print(p,' '.join(keys[p]),m)
    def payoff(w):
        return [max(sum(w[x] for x in m) for m in fam) for fam in fs]
    for mode in ('uniform','rounded'):
        w={x:Fraction(1 if mode=='uniform' or x in '09' else 2) for x in legal}
        den=sum(w.values())
        a,b=payoff(w)
        # A single transfer attains the lower bound on the total variation distance to a tie.
        gap=(b-a)/2
        q=dict(w)
        dest='8' if i==102 else '3'
        q[dest]+=gap
        if i==102:
            for c in '45':q[c]-=gap/2
        else:q['4']-=gap
        assert min(q.values())>0 and sum(q.values())==den
        left,right=payoff(q)
        assert left==right and sum(abs(q[x]-w[x]) for x in w)/2==gap
        print(mode,'A',a,'B',b,'of',den,'TV to tie',gap/den)
        if i==102:
            q['6']-=Fraction(1,100)
            q['7']+=Fraction(1,100)
            left,right=payoff(q)
            assert left>right and min(q.values())>0
    if i==125:
        assert set(fs[0])<=set(fs[1])
print('all four maps agree')

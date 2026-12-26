"""Check selected information sets without masks. Save physical certificates even for oracle choices."""
import json,subprocess
from collections import defaultdict
from itertools import permutations
P='IJLOSTZ'
def build(a,mode,x,q,emit=None):
    assert a['q']==P and len(a['holes'])==5
    p=subprocess.run(['target/release/double-return',mode,'2','trace'],input=json.dumps(a)+'\n',
                     text=True,capture_output=True,check=True)
    support=defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
    for l in p.stderr.splitlines():
        (j,k,h,*suffix),path=json.loads(l)
        if h!=x:continue
        draw=''.join(P[i] for i in suffix if i!=7)
        b,c=map(tuple,path[:2])
        for r,s in permutations(P.replace(q,''),2):
            t=q+r+s
            if not t.startswith(draw) or s in support[b][r][c]:continue
            support[b][r][c].add(s)
            if emit:
                print(json.dumps(dict(a,x=x,tail=t,flags=[j,k],path=path)),file=emit)
    return support
def values(sup):
    # A pair records max size for one c and size of union over all c.
    mat={};full=defaultdict(set)
    for b,rs in sorted(sup.items()):
        mat[b]={}
        for r,C in sorted(rs.items()):
            union=set.union(*C.values())
            full[r].update(union)
            mat[b][r]=(max(map(len,C.values())),len(union))
    def late(k):
        return max(sum(t[k] for t in row.values()) for row in mat.values())
    def early(k):
        return sum(max(row.get(r,(0,0))[k] for row in mat.values()) for r in full)
    return mat,(late(0),early(0),late(1),early(1),sum(map(len,full.values())))
if __name__=='__main__':
    options={(a['idx'],a['act']):a for a in map(json.loads,open('target/alt'))}
    with open('target/cellcert','w') as out:
        for i,act,x,q in [(1335,'ll<!',6,'I'),(1751,'rr2!',5,'O'),(1751,'rr2!',5,'T')]:
            a=options[i,act]
            exact=build(a,'force',x,q,out)
            hi=build(a,'free',x,q)
            lo=build(a,'drop',x,q)
            assert exact==build(a,'raw',x,q)
            mat,v=values(exact)
            assert v==values(lo)[1]==values(hi)[1]
            print(i,act,x,q,'exact',v,'upper',values(hi)[1],'drop',values(lo)[1] if lo else (0,)*5)
            for b,rs in mat.items():print(' ',b,rs)
    data=open('target/cellcert').read()
    run=subprocess.run('target/release/replay',input=data,text=True,capture_output=True,check=True)
    # Per-path input strings, not a policy. Every repeated b or (b,c) must have the same input.
    keys={}
    n=locks=0
    for line,trace in zip(data.splitlines(),run.stdout.splitlines(),strict=True):
        a=json.loads(line)
        i,x,t,steps=json.loads(trace)
        assert (i,x,t)==(a['idx'],a['x'],a['tail'])
        for j in range(3):
            key=(i,str(a['path'][:j]))
            assert keys.setdefault(key,steps[j])==steps[j]
        locks+=len(steps)
        n+=1
    open('target/cellkeys','w').write(run.stdout)
    print('paths',n,'locks',locks)

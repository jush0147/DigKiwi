"""Post hoc falsification test: one visible hole in a true two-window root."""
import json,subprocess,sys
from pair import calc
from collections import Counter
def cases():
    roots=list(map(json.loads,open('target/roots')))
    cand=[]
    for i,mode,j,k,N,f,*_ in map(json.loads,open('target/pairs')):
        if mode=='strict' and j>=7 and f[-1][1]>0:
            cand.append((i,j,k,roots[i]))
    for offset in range(8):
        for i,j,k,r in cand:
            pos=j-1-offset
            if pos<1:continue
            a=r['holes']
            for h in '0123456789':
                if h in a[pos-1:pos+2]:continue
                z=dict(r,holes=a[:pos]+h+a[pos+1:])
                yield (i,pos,h,j,k),z
def run():
    c=Counter()
    best={}
    with open('target/variants','w') as out:
        gen=cases()
        for index,(key,z) in enumerate(gen):
            i,pos,h,j,k=key
            u=json.loads(subprocess.check_output(['target/release/multi-return'],input=json.dumps(z),text=True))
            N,f,arms,both,oracle,omn=calc(z,u,j,k)
            c.update(tried=1,gap=f!=oracle,shared=both>0,any_b=f[-1][1]>0)
            print(json.dumps([key,N,f,both,oracle,omn],separators=(',',':')),file=out,flush=True)
            if f!=oracle:
                print('different',key,N,f[:2],oracle[:2],both,omn,flush=True)
                # Stop on first failure. The prefix and suffix still require legal replay.
                break
    print(dict(c))
if __name__=='__main__':run()

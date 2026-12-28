"""Post-hoc stress: alter only the last old hole. Stop at one witness per missing pair."""
from score import *
import subprocess

def test():
    need={6,9}
    n=0
    with open('target/altered','w') as out:
        for i,case,res in roots():
            if not res[-1]:continue
            tag,h,b,tape,rem,left=case
            variants=[[tag,h[:-1]+c,b,tape,rem,left] for c in '0123456789' if c not in h[-2:]]
            outs=subprocess.check_output(['target/release/one-spare'],text=True,
                                        input=''.join(json.dumps(a)+'\n' for a in variants))
            for a,r in zip(variants,map(json.loads,outs.splitlines()),strict=True):
                n+=1
                if not r[-1]:continue
                m,words,us,tr=data(a,r,'spare')
                c=int(a[1][-1])
                for j in sorted(need):
                    u,v=[10*((d+c)%10)+c for d in (7,j)]
                    l,rr,joint=[value(tr,us,z) for z in (1<<u,1<<v,(1<<u)|(1<<v))]
                    if l+rr>joint:
                        print('found',i,a[1],j,u,v,l,rr,joint,n,flush=True)
                        print(json.dumps([i,j,a,r],separators=(',',':')),file=out,flush=True)
                        need.remove(j)
                if not need:return
    print('no witness',need,n)
if __name__=='__main__':test()

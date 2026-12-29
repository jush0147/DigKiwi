"""The first discrepant ordinary prefix. Chronological search without dominance."""
from oracle import forms,slots,erase,subprocess,sys,json
h='328257563'
q='LTJSZIOLTSOJI'
def feasible(target,limit,h=h,q=q):
    states={(0,q[0],(),0,0):[]}
    for t,c in enumerate(q[1:limit+1],1):
        out={}
        for (d,r,rows,area,odd),path in states.items():
            for p,b in [(r,c),(c,r)]:
                if d+limit-t>=target:
                    out.setdefault((d,b,rows,area+4,odd+slots[p]),path+[[p,'prep']])
                for cost,need,a in erase(rows):
                    if cost>area or need>odd:continue
                    for f in sorted(forms[p,int(h[d])]):
                        if any(x&y for x,y in zip(a,f)):continue
                        z=tuple(x|y for x,y in zip(a,f)if x|y)
                        steps=path+[[p,h[d],cost,need,f,z]]
                        if d+1==target:return steps
                        out.setdefault((d+1,b,z,area-cost,odd-need),steps)
        states=out
    return None

def run(exe):
    return list(map(int,subprocess.check_output([exe,'1'],input=f'{h} {q}\n',text=True).split()))
if __name__=='__main__':
    values=run(sys.argv[1])
    assert values==[1,2,3,5,6,7,9,10,11]
    if len(sys.argv)>2:assert run(sys.argv[2])[-1]==12
    for i,t in enumerate(values,1):
        assert feasible(i,t) and not feasible(i,t-1)
    print(json.dumps(dict(holes=h,source=q,times=values,witness=feasible(9,11)),indent=1))

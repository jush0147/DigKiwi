"""Rebuild seven information sets with historical Stacker move checks at actual heights."""
import subprocess,json,lzma
from data import records,clock,expand
from compile import build,T
from branch import cuts,signature
from front import frontier as independent
from digits import generators,dense
cases={218:[(0,6,'L'),(0,7,'L')],773:[(3,6,'O'),(6,3,'O')],
       1097:[(1,2,'L')],1608:[(6,2,'L')],1241:[(4,6,'L')]}
def summaries(q,paths,live):
    rows={}
    for h,words in paths.items():
        if (q,h[:-1]) not in live:continue
        for t,goal in words.items():
            s=rows.setdefault((h[:-1],t[:-1]),{})
            v=s.setdefault(h[-1],[0,0,int((q,h) in live)])
            v[0]+=1
            v[1]+=int(goal==2)
    for (h,t),s in sorted(rows.items()):
        J=max(j for y,j,l in s.values())
        y=max(v[0] for v in s.values())
        z=max([0]+[u for u,j,l in s.values() if l])
        if J<y:
            print('last',h,t,(y,z,J),sorted(set(tuple(r) for r in s.values())))

def run():
    roots=list(map(json.loads,open('target/roots')))
    truth={k:(B,t,f) for k,B,t,f in records() if k[0] in cases and k[1:] in cases[k[0]]}
    previous={}
    out=open('target/native','w')
    for i,line in enumerate(lzma.open('../old_deadline/evidence/table.xz')):
        if i not in cases:continue
        a=roots[i]
        b=clock(a,'11')
        m=len(a['holes'])-2
        for x,y,q in cases[i]:
            key=i,x,y,q
            print('root',key,a['id'],a['holes'],a['tape'],a['carry'],a['actual'],b)
            z=subprocess.run(['target/release/old-deadline','native','2','quiet',str(x),str(y),q],
                             input=json.dumps(a),text=True,check=True,capture_output=True)
            need={(x,q):[y]}
            last,live,r=expand(a,json.loads(z.stdout),b,need)
            _,old,tab=expand(a,json.loads(line),b,need)
            assert {k for k in live if k[0]==q}=={k for k in old if k[0]==q}
            paths=r[x,y,q]
            assert paths==tab[x,y,q]
            tree,label=build(paths,q,m,last,live)
            B,t,f=truth[key]
            assert T(tree)==t and cuts(tree,B,3)==(f,f)
            F,M=independent(last,live,paths,q,m)
            assert tuple(F)==f and M==t[:-1]
            if i!=1241:
                print('first',label)
                if i in (218,773):summaries(q,paths,live)
                print('front',t,f)
            else: print('front length',len(f),'generators',generators(dense(f,B[0]),B))
            if i in previous:
                u,v=previous[i]
                assert label==u and signature(tree,m-1)==signature(v,m-1)
                print('identical first labels and same reduced signature at depth',m-1)
            previous[i]=label,tree
            print(json.dumps([key,json.loads(z.stdout)],separators=(',',':')),file=out)
            print('prefixes',len(paths))
if __name__=='__main__':run()

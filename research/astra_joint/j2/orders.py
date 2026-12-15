"""Exact matrix sensitivity on previously observed states. No sampled hidden streams."""
from check import *
from itertools import combinations
import subprocess,math,resource,time
N=math.comb(16,8)*70*6
def simulate(rows,pair):
    live=rows[:]
    work=prev=lost=0
    winner=best(rows)['root']
    for n in ([2] if pair else [])+[4,8,16]:
        work+=(n-prev)*len(live)
        prev=n
        if n==2:
            live=[r for r in live if not any(all(r['scores'][i]>s['scores'][i]+240 for i in (0,1)) for s in live)]
        elif n==16:break
        else:
            sc=[score(r['scores'][:n]) for r in live]
            live=[r for r,x in zip(live,sc) if x<=min(sc)+(120 if n==4 else 60)]
        if not lost and not any(r['root']==winner for r in live):lost=n
        if len(live)==1:break
    return work,int(lost==2),int(lost==4),int(lost==8),best(live)['ranking']-best(rows)['ranking']

def compute(bin,seq):
    payload=''
    for rows in seq:
        assert 2<=len(rows)<=14 and all(score(r['scores'])==r['ranking'] for r in rows)
        payload+=str(len(rows))+' '+' '.join(str(x) for r in sorted(rows,key=lambda r:(r['ranking'],r['root'])) for x in r['scores'])+'\n'
    return [list(map(int,x.split())) for x in subprocess.check_output([bin],input=payload,text=True).splitlines()]

def tests(bin):
    # Two types of worlds. Sum over occupancy of the four consecutive blocks independently.
    for a,b in [([0,100,250],[0,100,250]),([0,500,340],[800,0,260]),([0,150,-9],[230,-6,320]),([-5,-5],[0,0])]:
        total=[0]*10
        for m in range(17):
            def rows(bits):
                v=[[x if y else z for y in bits] for x,z in zip(a,b)]
                return [dict(scores=r,ranking=score(r),root=i) for i,r in enumerate(v)]
            actual=compute(bin,[rows([1]*m+[0]*(16-m))])[0]
            from itertools import product
            expected=[0]*10
            for counts in product(range(3),range(3),range(5),range(9)):
                if sum(counts)!=m:continue
                weight=1
                bits=[]
                for n,c in zip((2,2,4,8),counts):
                    weight*=math.comb(n,c)
                    bits.extend([1]*c+[0]*(n-c))
                r=rows(bits)
                for i,x in enumerate(simulate(r,False)+simulate(r,True)):
                    expected[i]+=weight*x
            assert all(x*N==y*math.comb(16,m) for x,y in zip(expected,actual))
    print('68 exact controls OK')

def process(bin,label,ts,out):
    entries=[(t['turn'],t['panel'][0]) for t in ts if t['panel'][0]]
    results=compute(bin,[r for _,r in entries])
    totals=[0]*20
    for (turn,rows),values in zip(entries,results,strict=True):
        actual=simulate(rows,False)+simulate(rows,True)
        assert actual[0]==sum(len(x['scores']) for x in rerun(rows,True))
        out.writerow([label,turn,len(rows),*actual,*values])
        totals=[x+y for x,y in zip(totals,list(actual)+values,strict=True)]
    print(label,len(entries),'of',len(ts))
    for start,d in [(0,1),(10,N)]:
        t=[x/d for x in totals[start:start+10]]
        print('driver' if start==0 else 'permutation',t,'work saved',1-t[5]/t[0],'change pp',100*(sum(t[6:9])-sum(t[1:4]))/len(entries))

if __name__=='__main__':
    bin,dest=sys.argv[1:3]
    tests(bin)
    with open(dest,'w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['source','turn','roots']+[s+'_'+a+'_'+k for s in ('actual','sum') for a in ('M','P') for k in ('cells','lost2','lost4','lost8','gap')])
        if len(sys.argv)>3:
            process(bin,'stress',load(Path(sys.argv[3]),'u')[1],w)
        else:
            for i in range(2):
                process(bin,i,read(here.parent/'data',i,'161','u')[1][:-1],w)
    print('CPU',sum(sum(resource.getrusage(m)[:2]) for m in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)))

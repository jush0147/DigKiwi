"""Post hoc: shuffle within each first-unknown-piece stratum."""
from orders import *

def count(d):
    # Assign the indices within each stratum to four consecutive blocks.
    n=1
    for r in range(d):
        indices=list(range(r,16,d))
        left=len(indices)
        for lo,hi in [(0,2),(2,4),(4,8)]:
            k=sum(lo<=i<hi for i in indices)
            n*=math.comb(left,k)
            left-=k
    return n

def process_strata(bin,ts,path):
    seq=[(t['turn'],(7 if t['mask'].bit_count()==1 else t['mask'].bit_count()),t['panel'][0]) for t in ts if t['panel'][0]]
    req=''
    for turn,d,rows in seq:
        req+=' '.join(map(str,[len(rows),d]+[x for r in sorted(rows,key=lambda r:(r['ranking'],r['root'])) for x in r['scores']]))+'\n'
    data=subprocess.check_output([bin,'--stratified'],input=req,text=True)
    totals=[0]*10
    with path.open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['turn','strata','orders']+[a+'_'+k for a in ('M','P') for k in ('cells','lost2','lost4','lost8','gap')])
        for (turn,d,rows),line in zip(seq,data.splitlines(),strict=True):
            n,*r=map(int,line.split())
            assert n==count(d)
            w.writerow([turn,d,n,*r])
            totals=[x+y/n for x,y in zip(totals,r,strict=True)]
    print(path.name,len(seq),totals,'saving',1-totals[5]/totals[0])

if __name__=='__main__':
    bin=sys.argv[1]
    for i in range(2):
        process_strata(bin,read(here.parent/'data',i,'161','u')[1][:-1],here/f'strata{i}.csv')
    if len(sys.argv)>2:
        process_strata(bin,load(Path(sys.argv[2]),'u')[1],here/'strata-stress.csv')
    print('CPU',sum(sum(resource.getrusage(m)[:2]) for m in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)))

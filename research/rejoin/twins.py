"""Evaluate the two fixed prefixes BEFORE the two new sources and two holes."""
from peek import *
def weight(x):
    return 1 if x in '09' else 2

def worlds():
    tr=stream('blind',24)[114:]
    o=tr[0][0]
    assert (holes(o),cap(o),o['hold'],o['current']+''.join(o['next']))==('817',[31,4],'T','OILSJO')
    assert set(pool(o))==set('ILSTZ')
    for a in '012345689':
        for pair in suffix(pool(o),2):
            yield ('17'+a,'LSJO'+pair,'I',8,1,100)

def decode(data):
    groups=data.split('@\n')
    assert groups.pop()==''
    for job,group in zip(worlds(),groups,strict=True):
        lines=group.splitlines()
        for j,line in enumerate(lines):
            head,*proof=line.split(' | ')
            k,m,l,b,score,n=map(int,head.split())
            assert score==sum(weight(str(i)) for i in range(10) if b>>i&1)
            if j%6==0:r=dict(h=job[0],queue=job[1],limit=k,weight=weight(job[0][-1]),den=18-weight(job[0][-1]))
            name=['short','oracle','tall'][m]
            if l==2:
                r[name]=score
                r[name+'_mask']=b
            else:
                assert score==r[name]
            if j%6==5:
                yield r
        assert len(lines)==18

def evaluate(build,dst):
    raw=subprocess.check_output([build/'peek'],input=encode([*rules(),*worlds()]),text=True)
    dump(dst/'twins.gz',raw.encode())
    data=list(decode(raw))
    table(dst/'twins.csv',data)
    for k in range(4,7):
        rs=[r for r in data if r['limit']==k]
        assert len(rs)==180
        def exp(name):
            return sum(F(r['weight']*r[name],16*20*r['den']) for r in rs)
        print(k,len(rs),Counter(r['tall']-r['short'] for r in rs),Counter(r['tall']-r['oracle'] for r in rs))
        print([(name,str(exp(name)),float(exp(name))) for name in ('short','oracle','tall')],float(exp('tall')-exp('short')))
if __name__=='__main__':evaluate(*map(Path,sys.argv[1:]))

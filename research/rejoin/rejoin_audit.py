"""Check all positive full-root certificates and pre-disclosure choices."""
from replays import *
from messages import points

def lines(dst,name):
    return gzip.decompress((dst/(name+'.gz')).read_bytes()).decode().splitlines()

def audit(dst):
    root=stream('blind',24)[114][0]
    jobs=[];records=[]
    for name in ['early','late','timing']:
        up,low=lines(dst,name+'1'),lines(dst,name+'2')
        for t,(bound,proof) in enumerate(zip(up,low,strict=True)):
            if name=='late':
                head,*paths=proof.split(' | ')
                h,q,m,b,*_=head.split()
                assert bound.split()[:4]==head.split()[:4]
                mask=0
                for path in paths:
                    last,*v=path.split()
                    assert v[0]==m and last not in q[5:]
                    mask|=1<<PIECES.index(last)
                    jobs.append((root,filled(q+last,14),h,v))
                    records.append((name,t,2))
                assert mask==int(b)
            else:
                if name=='early':
                    head,*paths=proof.split(' | ')
                    h,q,m,n,grade,g,b,value,visits=head.split()
                    assert grade=='2' and points(int(b))==int(value)
                    assert bound.split()[:8]==head.split()[:8]
                    options=[(int(b),paths,int(g)==3)]
                else:
                    head,x,z=proof.split(' #')
                    a,q,m,n,g,b,c=head.split()
                    assert bound==head
                    h='17'+a
                    options=[(int(b),x.split(' | ')[1:],False),(int(c),z.split(' | ')[1:],True)]
                for b,paths,hidden in options:
                    mask=0
                    for path in paths:
                        y,*v=path.split()
                        assert y!=h[-1]
                        mask|=1<<int(y)
                        jobs.append((root,filled('OI'+q,14),'8'+h+y,[m,n]+v))
                        records.append((name,t,3 if hidden else 2))
                    assert mask==b
    keys={};first={};second={};out=[]
    for (o,q,h,v),info,(end,buttons) in zip(jobs,records,replay(jobs,'Root actions'),strict=True):
        assert h.startswith('817') and h[3]!='7' and h[4]!=h[3]
        assert q[:6]=='OILSJO' and q[6:8] in suffix(pool(o),2)
        assert end['remaining']==35 and len(buttons)<=8
        prefix=buttons[:info[2]]
        assert keys.setdefault(info,prefix)==prefix
        assert first.setdefault(v[0],buttons[0])==buttons[0]
        # At lock two q is still unknown. For a first dig, Y is also
        # unknown. A landing pair can always use the same inputs here.
        assert second.setdefault(tuple(v[:2]),buttons[1])==buttons[1]
        out.append(buttons)
    dump(dst/'root_keys.gz',json.dumps(out,separators=(',',':')).encode())
    a,b,c=[list(csv.DictReader((dst/(key+'2.csv')).open())) for key in ['best','late','timing']]
    for key in ['best','late','timing']:
        assert (dst/(key+'1.csv')).read_bytes()==(dst/(key+'2.csv')).read_bytes()
    stats=Counter()
    for r in a:stats[r['move']]+=int(r['weight'])*int(r['score'])
    assert len(stats)==3 and len(b)==40
    stats.update({r['first']:int(r['numerator']) for r in b})
    for r in c:assert stats[r['move']]==int(r['actual'])
    assert stats.most_common(2)==[('1,0,5,0',34770),('2,2,7,-1',26891)]
    print('root',stats.most_common(6),len(stats))
    table(dst/'first.csv',[dict(move=m,dig=int(m.endswith(',-1')),numerator=v,rate=v/43520)
                            for m,v in stats.most_common()])
if __name__=='__main__':audit(Path(sys.argv[1]))

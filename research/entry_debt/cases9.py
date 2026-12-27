"""Check a simple policy on #9 and independent upper bounds on #9 and #27."""
from release import *
from collections import Counter
def cases(b,d):
    src=DIR/'blind'
    events=R.read(src/'events.gz')
    queries=[]
    for i in [9,27]:
        o=tape(src,i)[events[i]['t']]['observation']
        h,q,u,g,*c=job(o)
        queries.append((i,h,q,u,pool(o),*c))
    raw=subprocess.check_output([b/'separate'],text=True,input=encode([*list(rules())[162:],*queries]))
    results=[list(map(int,z.split()))for z in raw.splitlines()]
    assert all(z[2]==0 for z in results if z[0]==9 or z[1]==1)
    t=events[9]['t']
    o=tape(src,9)[t]['observation']
    assert job(o)==('7605845','SLJTOZ','T',7,3,1022,784,768)
    policy=dict(R.read(src/'policies.gz'))[9]
    prefix=next(m[:7]for j,w,m,c in policy if j==4)
    play8={'S':'3,1,7,-1','L':'6,3,7,-1','I':'0,1,8,-1'}
    play9={'I':'0,1,4,-1','J':'5,1,4,-1'}
    jobs=[]
    for w in suffix(pool(o),3):
        p=next(z for z in play8 if z in w[:2])
        q=next(z for z in play9 if z in w and z!=p)
        jobs.append((o,w,prefix+[play8[p],play9[q]]))
    result=[]
    for (a,w,moves),(steps,g,h) in zip(jobs,check(jobs),strict=True):
        assert [k for k,r in enumerate(steps,1)if r['digs']]==[3,4,6,7,8,9]
        result.append(dict(word=w,tail=moves[7:],keys=[r['keys']for r in steps]))
    assert len(result)==24
    assert len({str(v['keys'][:7])for v in result})==1
    for j in range(2):
        assert len({v['tail'][j]for v in result})==3-j
    (d/'cases.json').write_text(json.dumps(dict(negative=results,prefix=prefix,policy=result),indent=1)+'\n')
    print('cases',results,len(result))
if __name__=='__main__':cases(*map(Path,sys.argv[1:]))

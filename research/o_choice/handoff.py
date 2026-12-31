"""Which continuation decisions preserve a six-dig target? Replay all three arms."""
from report import roots,out,letters,advance,Path,csv,json,gzip,statistics
from witness import placements,holes,landings,TYPES
from functools import cache

from physical import shapes
import sys

@cache
def search(a,g,r,q,h,rem):
    # Test the remaining locks from the now fully known sources and target holes.
    if not h:return True
    if len(q)<len(h):return False
    rows=tuple(1023^(1<<x) for x in reversed(h[:min(g,len(h))]))
    # Unused rows below the last goal are opaque to a tetromino.
    while len(rows)<g:
        prev=(1023^rows[0]).bit_length()-1
        rows=(1023^(1<<((prev+2)%10)),)+rows
    rows=rows+a+(0,)*(20-g-len(a))
    for p,s in sorted({(r,q[0]),(q[0],r)}):
        for dig in range(int(len(q)==len(h)),2):
            for b,(n,rot,x,y) in placements(a,h[0],p,dig):
                prep_clear=not dig and sum(v.bit_count() for v in b)<sum(v.bit_count() for v in a)+4
                G=min(rem-dig,max(3,g-1) if dig else g if prep_clear else 9)
                if G+len(b)>20:continue
                if not search(b,G,s,q[1:],h[dig:],rem-dig):continue
                target=tuple((g+y+j,k) for j,m in enumerate(shapes[n,rot,x]) for k in range(10) if m>>k&1)
                cost=landings(rows,g,p,False).get(target,41)
                if cost+int(p!=q[0])<=40:return True
    return False

def can(s,q,h):
    a=s['rows'][s['garbage_rows']:]
    while a and not a[-1]:a.pop()
    return search(tuple(a),s['garbage_rows'],s['hold'],q,tuple(h),s['remaining'])

def replay(root,q,h,v):
    o=root['o']
    states=[]
    for k,keys in enumerate(v['trace']):
        o=advance(o,keys,q[k:],h[root['o']['remaining']-o['remaining']:])
        states.append(o)
    assert v['final']==o and o['remaining']==0
    return states

def merge(a,b):
    for i,(v,w) in enumerate(zip(a,b)):
        if v==w:
            assert a[i:]==b[i:]
            return i+1
    return 0

def summary(rows):
    x=dict(pairs=len(rows),same2=sum(r['same2'] for r in rows),mean=statistics.mean(r['C'] for r in rows),
           best=min(r['C'] for r in rows),target=sum(r['C']<=159 for r in rows),
           hit=sum(r['Cdig']>=6 for r in rows),digs=statistics.mean(r['Cdig'] for r in rows),
           alive=[sum(r['keep']>=k for r in rows) for k in range(1,8)],
           rejoin_FW=sum(bool(r['FW']) for r in rows),rejoin_CW=sum(bool(r['CW']) for r in rows))
    for arm in ('W','F'):
        change=[r['C']-r[arm] for r in rows]
        x[arm]=dict(delta=statistics.mean(change),wins=sum(v<0 for v in change),ties=change.count(0),losses=sum(v>0 for v in change))
    return x

def run(dest):
    tapes=json.load(open(out/'draw.json'))['tapes']
    results=[];by_root=[];locks=0
    for j,root in enumerate(roots):
        group=[]
        o=root['o'];rem=o['remaining'];h0=holes(o);s=o['current']+''.join(o['next'])
        for p in root['pool']:
            q=s+p+letters
            for key,keys in [('W',root['wideKeys']),('F',root['arms'][0]['keys'][0])]:
                u=advance(o,keys,q,h0)
                assert can(u,q[1:7],h0[rem-u['remaining']:6])==bool(root[key]&(1<<letters.index(p)))
        for b in range(0,32,8):
            name=f"{root['game']:02}-{b:02}.json.gz"
            a=json.load(gzip.open(out/name))
            c=json.load(gzip.open(out.parent/'follow'/name))
            assert len(c)==8
            for i,row in enumerate(c):
                tape=tapes[j][b+i]
                q,h=tape['q'],tape['h']
                f,w=a[i*2:i*2+2]
                assert row['i']==i and row['trace'][0]==f['trace'][0]
                F,W,C=(replay(root,q,h,v)for v in (f,w,row))
                locks+=len(C)
                keep=0
                for k,u in enumerate(F[:7],1):
                    if not can(u,q[k:7],h[rem-u['remaining']:6]):break
                    keep=k
                assert (keep==7)==(rem-F[6]['remaining']>=6)
                assert (keep>0)==(row['forced']>1)==(rem-C[6]['remaining']>=6)
                if not keep:assert F==C
                def cap(u):
                    a=u['rows'][u['garbage_rows']:]
                    while a and not a[-1]:a.pop()
                    return u['hold'],u['remaining'],a
                same2=int(cap(W[1])==cap(F[1]))
                if root['game'] in (19,21):
                    assert same2 and f['trace'][1][0]=='Hold'
                    assert F[0]['hold']=='O'
                    assert f['trace'][1][1:]==root['wideKeys']
                r=dict(same2=same2,game=root['game'],world=b+i,keep=keep,FW=merge(F,W),CW=merge(C,W),
                       W=W[-1]['locked'],F=F[-1]['locked'],C=C[-1]['locked'],Cdig=rem-C[6]['remaining'])
                group.append(r)
                results.append(r)
        by_root.append(dict(game=root['game'],**summary(group)))
    with open(dest/'handoff.csv','w')as f:
        w=csv.DictWriter(f,list(results[0]),lineterminator='\n')
        w.writeheader();w.writerows(results)
    print(json.dumps(dict(extra_locks=locks,overall=summary(results),roots=by_root),indent=2))

if __name__=='__main__':run(Path(sys.argv[1]))

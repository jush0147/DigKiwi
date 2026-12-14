"""Offline checks. Unknown piece choices are existential in a relaxation, never policy inputs."""
from screen import *
from attain import diagnose, supported, timeout
from check import coords, FULL
from functools import lru_cache
from itertools import permutations
import signal


def patterns(p):
    result=set()
    for rot in range(4):
        cells=coords(p,rot)
        y0=min(i for i,j in cells)
        x0=min(j for i,j in cells)
        for dx in range(10-max(j-x0 for i,j in cells)):
            masks=[0]*4
            for i,j in cells:
                masks[i-y0]|=1<<(j-x0+dx)
            result.add(tuple(masks))
    return sorted(result)


SHAPES=[patterns(c) for c in BAG]


def prefix(o,s,tail=(),charge=False):
    # Scope here is the three observed nine-row states and their public children.
    # The cap shrinks on ordinary clears. Never replace a lost row with zeros.
    g=o['g']
    assert o['h'] is not None and not o['deadline'] and 1<=g<=9 and len(o['rows'])<=18
    garbage=o['rows'][:g]
    assert all(x.bit_count()==9 for x in garbage) and all(a!=b for a,b in zip(garbage,garbage[1:]))
    q=o['q']+list(tail)
    assert len(q)<=161-o['n'] and (not charge or not tail)
    if s<0:
        return dict(status="Excluded",nodes=0)
    cap=tuple((o['rows'][g:]+[0]*4)[:4])
    counts=Counter()

    @lru_cache(None)
    def visit(i,h,j,band,slack):
        counts['states']+=1
        if counts['states']>50000:
            raise TimeoutError
        if j==g or not band:
            return True
        hole=FULL^garbage[g-j-1]
        if i==len(q):
            if not charge:
                return True
            need=0
            for row in band:
                if not row&hole:
                    break
                need+=10-row.bit_count()
            k=(need+3)//4
            # Hold after prefix, then residual bag and fresh complete/partial bags.
            mask=o['mask']
            fresh=max(0,k-mask.bit_count())
            max_o=(h==1)+int(k>0 and bool(mask&2))+(fresh+6)//7
            return k-max_o<=slack and k<=161-o['n']-i-(o['r']-j)
        for p,held in dict.fromkeys(((q[i],h),(h,q[i]))):
            for y in range(-1,len(band)+1):
                z=int(y>=0 and p!=1)
                if z>slack:
                    continue
                for shape in SHAPES[p] if y<len(band) else [(0,)*4]:
                    if y<0 and shape[0]!=hole:
                        continue
                    new=list(band)
                    for k,row in enumerate(shape):
                        b=y+k
                        if 0<=b<len(band):
                            if new[b]&row:
                                break
                            new[b]|=row
                    else:
                        kept=tuple(v for v in new if v!=FULL)
                        if visit(i+1,held,j+int(y<0),kept,slack-z):
                            return True
        return False
    try:
        ans='Open' if visit(0,o['h'],0,cap,s) else 'Excluded'
    except TimeoutError:
        ans='Unknown'
    visit.cache_clear()
    return dict(status=ans,nodes=counts['states'])


def diagnostic(e,split):
    s=e['check']['s']
    o=e['o']
    # At most six original rows can disappear. Fictitious holes in the positive
    # witness helper are below these rows and do not enter the root test.
    assert o['g']==9 and o['r']>=18
    cmd=e['keys'][e['replace']]
    post,h,d,l,z=apply(o,cmd)
    child=dict(o,rows=post,g=o['g']-d,n=o['n']+1,r=o['r']-d,q=o['q'][1:],h=h)
    data={}
    for key,v,budget in [('state',o,s),('chosen',child,s-z)]:
        data[key]=dict(plain=prefix(v,budget),charged=prefix(v,budget,charge=True))
        assert data[key]['plain']['status']=='Open'
        if split in ('val','history'):
            bag=[i for i in range(7) if v['mask']>>i&1]
            assert len(bag)>=2
            for k in (1,2):
                worlds={}
                for tail in permutations(bag,k):
                    result=prefix(v,budget,tail)
                    seq=v['q']+list(tail)
                    a,n=possible(dict(v,q=seq),len(seq),allowance=budget)
                    assert result['status']==('Open' if a else 'Excluded')
                    worlds[''.join(BAG[x] for x in tail)]=dict(**result,independent_nodes=n)
                data[key]['extra'+str(k)]=worlds
    row=dict(o=o,choice=[1],set=[dict(lb=s+1),dict(cmd=cmd,lb=s)])
    signal.setitimer(signal.ITIMER_PROF,10)
    try:
        proof=diagnose(row,at_most=True)
        data['witness']=dict(status='FOUND',path=proof['path']) if proof['status']=='FOUND' else dict(status='UNKNOWN')
    except TimeoutError:
        data['witness']=dict(status='UNKNOWN')
    finally:
        signal.setitimer(signal.ITIMER_PROF,0)
    return data


if __name__=='__main__':
    assert __debug__
    signal.signal(signal.SIGPROF,timeout)
    assert supported(sum(1<<(i*10) for i in range(4)),1022)
    assert not supported(1<<20,1)
    results={}
    for split in ('history','dev','val'):
        for rec in json.load(gzip.open(DATA/(split+'_screen.json.gz'))):
            for e in rec['events']:
                if e['replace'] is None:
                    continue
                result=diagnostic(e,split)
                results[f"{split}-{rec['seed']}-{e['o']['n']}"]=result
                print(split,result)
    path=HERE/'diagnostic.json'
    if '--write' in sys.argv:
        path.write_text(json.dumps(results,indent=2)+'\n')
    else:
        assert results==json.loads(path.read_text())

"""Matched placements leaving the same hand, garbage height and ordinary area."""
from states import *
from order5 import *
from single import feature

def search(build,tree,qs,full=False,focus=False):
    if not qs:return []
    blob=encode(rules())+tree+encode(qs)
    res=subprocess.check_output([build/'schedule','tree']+(['focus'] if focus else [])+(['full'] if full else []),
        input=blob,text=True)
    out=[tuple(map(int,r.split())) for r in res.splitlines()]
    assert len(out)==len(qs)
    return out

def menus(rows,build,full=False):
    # Ensure all five targets and all five draws are already visible BEFORE
    # making the placement. The alternative never receives a new preview.
    visits=[]
    for r in rows:
        o,d=r['observation'],r['decision']
        if not eligible(o,d):continue
        dig=int(d['row']==o['garbage_rows']-1)
        if o['garbage_rows']>=5+dig:visits.append((o,d,dig))
    if not visits:return
    raw=subprocess.check_output([build/'single']+(['full'] if full else []),text=True,
        input=encode([*rules(),*(request(o,d) for o,d,_ in visits)]))
    groups=raw.split('@ 1\n')
    assert groups.pop()==''
    for (o,d,dig),group in zip(visits,groups,strict=True):
        g=o['garbage_rows']
        h=''.join(str((1023^r).bit_length()-1) for r in o['rows'][:g][::-1][dig:dig+5])
        q=''.join(o['next'])
        carry=o['hold'] if d['piece']==o['current'] else o['current']
        choices=[]
        for v in group.splitlines():
            orig,token,ng,*z=v.split()
            cap=tuple(map(int,z))
            state=h,q,carry,int(ng),len(cap),*cap
            choices.append((int(orig),token,state,feature(cap,int(h[0]))))
        base,=[a for a in choices if a[0]]
        opts=[a for a in choices if a[2][3]==base[2][3] and a[3][1]==base[3][1]
              and a[2]!=base[2]]
        if opts:yield o,dig,[base,*opts]

def annotate(groups,build,tree,full=False):
    results=iter(search(build,tree,[a[2] for o,d,opts in groups for a in opts],full,True))
    for o,dig,opts in groups:
        yield o,dig,[(move,score,*next(results)) for orig,move,state,score in opts]
    assert next(results,None) is None

if __name__=='__main__':
    out=Path(sys.argv[1])
    def test(pair):
        i,rows=pair
        v=list(annotate(list(menus(rows,out)),out,(out/'tree.txt').read_text()))
        return [(i,o['locked'],dig,opts) for o,dig,opts in v]
    with ThreadPoolExecutor(4) as pool:
        data=list(pool.map(test,tapes()))
    dump(out/'options.gz',json.dumps(data).encode())

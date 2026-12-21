"""Independent geometry for Branching 071, plus static input certificates."""
import gzip, json, sys
from pathlib import Path
from zipfile import ZipFile
from public import games, packet, ARCHIVE
from reference import FORMS  # separate SRS matrix file, no C++ occupancy code

HOLES=(7,5,2,1)
TAIL='IOTZJL'
BASE=(832,768,256)

def moves(cap,d,p,strict):
    h=HOLES[d]
    b=(1023^(1<<h),)+cap+(0,0,0,0)
    for x,masks,bottom in FORMS[p]:
        if strict and masks[0]!=1<<h: continue
        for i in range(1 if strict else len(cap)+2):
            if any(b[i+j]&v for j,v in enumerate(masks)): continue
            if i and not any(b[i+j-1]&v for j,v in enumerate(masks)): continue
            a=list(b)
            for j,v in enumerate(masks): a[i+j]|=v
            after=tuple(v for v in a[1:] if v!=1023)
            # Every nonempty row stays nonempty until it disappears.
            while after and after[-1]==0: after=after[:-1]
            yield after, d+int(i==0), (p,x,i-1,masks)

def extend(states,current,strict):
    for c,d,h in states:
        if d==4: continue
        for play,held in sorted({(h,current),(current,h)}):
            for b,e,_ in moves(c,d,play,strict):
                yield b,e,held

def start(x):
    cap, = [b for b,d,m in moves(BASE,0,'O',False) if m[1]==x and m[2]==(3 if x==8 else 0)]
    return {(cap,0,'Z')}

def prove():
    fast=start(0)
    sizes=[]
    for p in 'IJS':
        fast=set(extend(fast,p,True))
        sizes.append(len(fast))
    assert fast=={((1007,1003,384),3,'S')}
    # No fourth dig through 10 even when the third is allowed to slip.
    free=start(0)
    for i,p in enumerate('IJSLS',1):
        free={s for s in extend(free,p,False) if s[1]>=i-1}
        assert all(s[1]<4 for s in free)
    # Ahead of dig four there may be zero to three preparation moves.
    early=[]
    for p in 'LS':
        fast=set(extend(fast,p,False))
        assert all(d==3 for c,d,h in fast)
        early.append(len(fast))
    counts={}
    for a in TAIL:
        third=set(extend(fast,a,False))
        assert all(d==3 for c,d,h in third)   # no fourth dig on lock 11
        # At 12, bottom cell above x=1 must still be empty.
        eligible={(c,d,h) for c,d,h in third if not c or not c[0]&2}
        by_b={b:len(set(extend(eligible,b,True))) for b in TAIL if b!=a}
        assert all(bool(v)==(a in 'IJL') for v in by_b.values())
        counts[a]=dict(states=len(third),entrance=len(eligible),dig_states=by_b)
    return dict(first_three=sizes,after_L_S=early,at_12=counts)

def keys(text):
    codes=dict(H='Hold',l='Left',r='Right',C='CW',A='CCW',U='Rot180',D='SD')
    return [[codes[c] for c in s if c!='.']+['HD'] for s in text.split()]

def case(folder):
    o=next(g[t+4] for i,a,t,j,k,g in games() if i==71 and a=='branch')
    assert o['locked']==36 and packet(o)==('OZIJSLS',7,*BASE,0,0,0)
    assert tuple((m^1023).bit_length()-1 for m in o['rows'][3:7][::-1])==HOLES
    # Static button sequences. Move 5 consumes Z and exposes a in preview.
    left='Hllll Crr Cr'
    fast=left+' HCll'
    paths={
        'right':keys('Hrrrr Crr Cr HCll Alll'),
        'delay':keys(left+' . llADUC HlA HlllA'),
        'I':keys(fast+' A . Clll HlllA'),
        'J':keys(fast+' A r Cll HlllA'),
        'L':keys(fast+' All l rrDllDA HlllDA'),
    }
    with ZipFile(ARCHIVE/'results/games.zip') as z:
        log=gzip.decompress(z.read('071-branch.jsonl.gz')).splitlines()
    paths['actual']=[json.loads(v)['decision']['inputs'] for v in log[36:45]]
    obj=dict(initial=o,counts=prove(),inputs=paths)
    (folder/'case.json').write_text(json.dumps(obj,indent=2)+'\n')

if __name__=='__main__':case(Path(sys.argv[1]))

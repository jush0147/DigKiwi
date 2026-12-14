"""Independent certificate check with integer masks from guideline.json."""
from offline import *
from functools import lru_cache
sys.path.insert(0,str(ROOT/'research/sol_p1'))
from check import PIECES, FULL


def resource_margin(v):
    # A separate expression specific to 161 = exactly 23 bags.
    # At most 138 non-O in 161 sources, plus one possible extra at #162.
    n=v['n']
    rem=161-n
    used=n+int(v['h'] is not None)
    known=v['q'][:162-used]
    # Count O already consumed from completed bags and the revealed tail.
    seen=used+6
    last=v['q'][6-seen%7:]
    assert v['mask']==sum(1<<i for i in range(7) if i not in last)
    seen_o=seen//7+last.count(1)
    locked_o=seen_o-v['q'].count(1)-int(v['h']==1)
    non_o=138+int(used+len(known)<162 or known[-1]!=1)
    return min(rem,non_o-(n-locked_o))-v['r']


def possible(v,depth,allowance=None,exit_ok=None):
    slack=resource_margin(v) if allowance is None else allowance
    if slack<0:
        return False,0
    g=v['g']
    holes=v['rows'][:g][::-1]
    assert len(holes)==g and all(x.bit_count()==9 for x in holes)
    assert all(a!=b for a,b in zip(holes,holes[1:]))
    bits=sum(x<<(10*i) for i,x in enumerate(v['rows'][g:g+4]))
    q=v['q'][:min(depth,161-v['n'])]

    @lru_cache(None)
    def visit(i,h,j,s,k,board):
        if j==g or not k:
            return True
        if i==len(q):
            return exit_ok is None or exit_ok(h,j,s,k,board)
        # Keep top garbage as bottom row; its clear is the dig event.
        initial=holes[j] | (board<<10)
        for p,hold in set(((q[i],h),(h,q[i]))):
            for y in range(k+2):
                cost=int(y>0 and p!=1)
                if cost>s:
                    continue
                # Last height includes every placement outside the tracked band.
                shapes=PIECES[BAG[p]] if y<=k else [0]
                for shape in shapes:
                    placed=shape<<(10*y)
                    if placed&initial:
                        continue
                    after=initial|placed
                    if y==0:
                        assert after&FULL==FULL and p!=1
                    cap=0
                    height=0
                    for row in range(1,k+1):
                        data=(after>>(row*10))&FULL
                        if data!=FULL:
                            cap |= data<<(height*10)
                            height+=1
                    if visit(i+1,hold,j+(y==0),s-cost,height,cap):
                        return True
        return False

    can=visit(0,v['h'],0,slack,4,bits)
    count=visit.cache_info().misses
    visit.cache_clear()
    return can,count


def historic():
    info=json.loads((D/'history.json').read_text())
    assert witness()==info['oracle']
    answers=[]
    for game in info['hist']:
        for v,z in game['attempts']:
            assert z[0]==resource_margin(v)
            if v['n']==game['six']:
                answers.append(cert(v,z))
    return answers


def cert(v,z):
    assert z[2][0]=='Excluded'
    assert z[0]==resource_margin(v)
    can,states=possible(v,6)
    assert not can
    return dict(n=v['n'],r=v['r'],slack=z[0],states=states)


def audit(i):
    pair=json.load(gzip.open(D/f'pair{i}.json.gz'))
    base,cut=pair['source'],pair['cut']
    assert base['seed']==cut['seed']==13922001000+i
    assert base['why']=='source' and cut['why'] in ('source','geometry')
    stop=cut['locks']
    assert base['log'][:stop]==cut['log'][:stop]
    assert base['log'][stop][:2]==cut['log'][stop][:2]
    states=[v for v,s,keys in base['log']]
    answers=batch(states)
    for (v,s,keys),z in zip(base['log'],answers,strict=True):
        assert s==z[0]==resource_margin(v)
    assert cut['checks']==[[j,*z[2]] for j,z in enumerate(answers[:stop+1]) if z[0]<=2]
    assert stop==next(j for j,t in enumerate(answers) if t[2][0]=='Excluded')
    one=next(j for j,t in enumerate(answers) if t[1][0]=='Excluded')
    assert base['locks']==next(j for j,t in enumerate(answers) if t[0]<0)
    return dict(seed=cut['seed'],source=base['locks'],one=one,cut=stop,
                certificate=cert(states[stop],answers[stop]),
                saved=base['locks']-stop,unknown=sum(z[1]=='Unknown' for z in cut['checks']),
                source_cpu=base['process_cpu'],cut_cpu=cut['process_cpu'],check_ns=cut['check_ns'],
                source_wall=base['elapsed'],cut_wall=cut['elapsed'])


if __name__=='__main__':
    assert __debug__
    validations=historic()
    rows=[audit(i) for i in range(1,9)]
    totals={k:sum(a[k] for a in rows) for k in rows[0] if k not in ('seed','certificate')}
    print(totals)
    text=json.dumps(dict(history_checks=validations,pairs=rows,total=totals),indent=2)+'\n'
    if '--write' in sys.argv:
        (D/'summary.json').write_text(text)
    else:
        assert text==(D/'summary.json').read_text()

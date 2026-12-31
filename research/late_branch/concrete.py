"""Game 56. Recalculate with no motion pruning and replay common suffixes."""
import json,sys
from collections import Counter
from score import inputs
sys.path.insert(0,'../o_choice')
from witness import holes,advance,placements,TYPES
from debt import strip,feasible
from itertools import permutations

def audit(source,orders):
    record,=[v for v in map(json.loads,open(source)) if v['game']==56]
    rows,_,run=inputs(56)
    assert record['t']==run['first']['t']==33 and record['k']==4
    o=rows[33]['observation']
    assert o['garbage_rows']==6 and o['hold']=='O'
    q=o['current']+''.join(o['next'])
    h=holes(o)
    assert q=='LTZJOS' and h[:6]==[5,7,2,8,0,8]
    a=o['rows'][6:]
    while a and not a[-1]:a.pop()
    upper=Counter()
    def visit(a,r,t,d,target):
        if d==target:
            upper[t,a,r]+=1
            return
        for p,left in sorted({(r,q[t]),(q[t],r)}):
            for dig in range(int(t-d==2),2):
                for b,_ in placements(a,h[d],p,dig):
                    visit(b,left,t+1,d+dig,target)
    # Without any deadline on the fourth dig, both tails require >= 8.
    start=q
    for q in (start+'I',start+'L'):
        visit(tuple(a),o['hold'],0,0,5)
        assert not upper
    q=start
    visit(tuple(a),o['hold'],0,0,4)
    costs=Counter(t+1+strip(a,h[4])for t,a,r in upper)
    result=dict(paths=upper.total(),caps=len(upper),bounds=dict(sorted(costs.items())))
    assert min(costs)==record['lower']
    counts=Counter()
    for j,cap,r in upper:
        for order in ('IL','LI'):
            for tail in permutations(TYPES,3):
                stock=(q+order+''.join(tail))[j:]
                counts['attempts']+=1
                if strip(cap,0)>=len(stock):continue
                counts['strip_survivors']+=1
                if not feasible(cap[:3],0,stock,r):continue
                counts['three_survivors']+=1
                assert not feasible(cap,0,stock,r)
    result['to_eleven']=dict(**counts,full_survivors=0)
    # The known five letters of this bag are TZJOS. Ignore the next bag.
    common=record['prefix']
    assert len(common)==6
    for order in ('IL','LI'):
        suffix=record['replies'][order+'O']
        assert len(suffix)==3 and suffix[-1][0]=='Hold'
        for new in TYPES:
            tape=q+order+new+TYPES.replace(new,'')
            a=o
            digs=[];played=[]
            for j,keys in enumerate(common+suffix):
                played.append(a['hold'] if keys[0]=='Hold' else a['current'])
                b=advance(a,keys,tape[j:],h[len(digs):])
                if b['remaining']<a['remaining']:digs.append(j+1)
                a=b
            assert len(digs)==5 and digs[-2]>6 and digs[-1]==9
            v=dict(keys=suffix,played=''.join(played),digs=digs)
            assert result.setdefault(order,v)==v
    plans=json.load(open(orders))
    assert [len(plans[w]) for w in ('I','L','IL','LI')]==[0,0,2,4]
    # Identical cells for either bag tail. Only the last Hold input changes.
    best={}
    for order in ('IL','LI'):
        plan=next(p for p in plans[order] if p['path']==plans['IL'][0]['path'])
        a=o
        digs=[];played=[]
        tape=q+order+TYPES
        for j,keys in enumerate(plan['keys']):
            played.append(a['hold'] if keys[0]=='Hold' else a['current'])
            b=advance(a,keys,tape[j:],h[len(digs):])
            if b['remaining']<a['remaining']:digs.append(j+1)
            a=b
        assert ''.join(played)=='OTLJOSZI' and digs==[2,3,6,7,8]
        assert a['hold']=='L' and a['rows'][a['garbage_rows']:][:3]==[783,515,1]
        best[order]=plan['keys']
    assert best['IL'][:7]==best['LI'][:7] and best['IL'][-1]==['Hold']+best['LI'][-1]
    result['optimal']=best
    tight=plans['tight']
    assert tight['word']=='ILOIJT'
    tape=q+tight['word']+'SZL'+TYPES
    a=o
    digs=[]
    for j,keys in enumerate(tight['keys']):
        b=advance(a,keys,tape[j:],h[len(digs):])
        if b['remaining']<a['remaining']:digs.append(j+1)
        a=b
    assert digs==[2,3,4,5,12]
    result['tight']=digs
    return result

if __name__=='__main__':print(json.dumps(audit(*sys.argv[1:]),indent=2))

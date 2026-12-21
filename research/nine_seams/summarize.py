"""Finite checks and descriptive summaries. Counts are clustered by prior source."""
from collections import defaultdict, Counter
from pathlib import Path
import csv, sys, json
root = Path(sys.argv[1])
out = root/'data'


def lines(path):
    with path.open() as f:
        for row in f:
            yield row.split()


def load(mode):
    rows = defaultdict(dict)
    gaps = 0
    for i,code,first,p2,t2,p3,t3 in lines(root/(mode+'.paths')):
        a = int(code)
        assert a not in rows[i] and ((a<0)==(first=='-'))
        pairs = []
        for d,seq,val in ((2,p2,t2),(3,p3,t3)):
            low = min(int(val),d+3)
            high = seq.count('!') if seq!='-' else d+3
            assert d<=low<=high<=d+3
            gaps += low!=high
            pairs.append((low,high))
        rows[i][a] = pairs
    assert all(-1 in r and -2 in r for r in rows.values())
    return rows,gaps


def interval_min(pairs):
    return tuple(map(min,zip(*pairs)))


def pack(rows,group):
    """Filter a row by allowed first dig times."""
    out = {}
    for code,pair in rows.items():
        if group(code):
            out[code]=pair
    return out


def compare(x,y):
    # Is the best y strictly faster than the best x?
    return int(x[0]>y[1]), int(x[1]>y[0])


stats = {}
snap=list(lines(out/'coupled.txt'))
stats['same_keys'] = dict(windows=len(snap),locks=sum(int(x[3]) for x in snap),
                          interior=sum(int(x[2])>=17 for x in snap),
                          outcomes=Counter(x[4] for x in snap))
assert len(snap)==3594 and all(x[4]=='match' for x in snap)
oracle=Counter()
for (h,b),a in zip(lines(root/'cases'),lines(out/'bridges.txt'),strict=True):
    assert a[:2]==[h,b] and a[2].count('!')==9
    strict,free,actual=(x.count('!') for x in a[3:6])
    assert actual==free
    assert not (free and not strict) or int(a[6])==1
    oracle[f'{strict},{free}']+=1
stats['bridge']=oracle
assert sum(oracle.values())==1944

# Natural 100L frames. First arrival at eight digs within each 9-dig segment
# is defined entirely by the past. Realized actions are for analysis only.
pub,stats['public_gaps']=load('public')
all_rows = list(lines(root/'labels'))
assert len(pub)==len(all_rows)==9090
groups=defaultdict(Counter)
with (out/'natural.csv').open('w') as f:
    tab=csv.writer(f,lineterminator='\n')
    tab.writerow('id game turn dug arrival actual1 actual2 actual3 exits now2lo now2hi later2lo later2hi now3lo now3hi later3lo later3hi'.split())
    for row in all_rows:
        i,game,t,d,entry,p,q,s=row
        r=pub[i]
        now=pack(r,lambda a:a>=0)
        delay=pack(r,lambda a:a<0)
        hist=Counter(n=1,available=int(bool(now)))
        record=row+[len(now)]
        for col in (0,1):
            d0=interval_min([v[col] for v in delay.values()])
            n0=interval_min([v[col] for v in now.values()]) if now else (-1,-1)
            record.extend((*n0,*d0))
            if not now:
                continue
            lo,hi=compare(n0,d0)
            hist.update({f'gain{col+2}lo':lo,f'gain{col+2}hi':hi})
            if col==1:
                hist['only_delay']+=n0[0]==6 and d0[1]<6
                hist['unequal_exits']+=max(v[col][0] for v in now.values())>n0[1]
                hist['one_setup_enough']+=lo and r[-1][col][1]<n0[0]
                hist['played_immediate_despite_gap']+=lo and p=='1'
        tab.writerow(record)
        groups['all'].update(hist)
        if entry=='1':
            groups['arrivals'].update(hist)
        if int(d)%9==8 and int(d)<90 and entry=='1':
            groups['fixed'].update(hist)
            groups['fixed_'+('Flux' if game=='159' else game[-1])].update(hist)
        if int(d)%9==8 and int(d)<90 and p=='1':
            groups['departure'].update(hist)
stats['historical']=groups
# For the stock boundary check, keep a reproducible example that reaches
# nine visible rows again after the eighth dig before its ninth dig.
past=iter(lines(root/'past'))
tag={}
for k,n,tape in past:
    tag[k]=[tuple(map(int,next(past)[:2])) for _ in range(int(n))]
checks=[]
interior = Counter()
for game,t,rem,length,status in snap:
    i,r,k=map(int,(t,rem,length))
    points=tag[game][i:i+k]
    assert sum(1 for u,g in points if u==r-8)>=1
    if r>=17:
        reached=any(u==r-8 and g==9 for u,g in points)
        interior['saturates']+=reached
        if reached:checks.append((game,i,r,k))
    interior['nonterminal']+=r>9
stats['supply']=dict(interior,example=checks[0])


# Idealized independent JstrisRounded two-hole continuations. Conditional
# weight q_i/(1-q_prev) with q_edge=1/18 and q_interior=2/18.
def weight(x):
    return 1 if int(x) in (0,9) else 2


def units(old,new):
    assert old!=new
    return weight(new)*(272//(18-weight(old)))


X,stats['extended_gaps']=load('extended')
assert len(X)==25920
by_game=defaultdict(Counter)
cost={}
with (out/'extended.csv').open('w') as f:
    tab=csv.writer(f,lineterminator='\n')
    tab.writerow('id game n code last h10 h11 weight old_lo old_hi now_lo now_hi free_lo free_hi'.split())
    for i,game,n,a,last,p,q in lines(root/'branches'):
        moves=X[i]
        old=moves[int(a)][1]
        now=interval_min([v[1] for k,v in moves.items() if k>=0])
        free=interval_min([v[1] for v in moves.values()])
        u=units(last,p)*units(p,q)
        tab.writerow([i,game,n,a,last,p,q,u,*old,*now,*free])
        assert cost.setdefault(game,int(n))==int(n)
        v=by_game[game]
        v['mass']+=u
        for strat,x in [('old',old),('now',now),('free',free)]:
            v[strat+'_yes']+=u*(x[1]<=5)
            v[strat+'_maybe']+=u*(x[0]<=5)
            v[strat+'_score_lo']+=u*(int(n)-1+x[0])
            v[strat+'_score_hi']+=u*(int(n)-1+x[1])
        v['delay_needed']+=u*compare(now,free)[0]
        v['replace_immediate']+=u*compare(old,now)[0]
        v['gain_from_one_setup']+=u*(now[0]>moves[-1][1][1])
assert len(by_game)==320 and all(v['mass']==272**2 for v in by_game.values())
cols=sorted(next(iter(by_game.values())))
with (out/'paired.csv').open('w') as f:
    tab=csv.writer(f,lineterminator='\n')
    tab.writerow(['game','n',*cols])
    for g,v in sorted(by_game.items()):
        tab.writerow([g,cost[g],*(v[k] for k in cols)])
stats['paired']={}
for arm in ('A','D'):
    for subgroup in ['all','equal','D_faster','A_faster']:
        games=[]
        for game in by_game:
            if game[-1]!=arm:continue
            gap=cost[game[:-1]+'D']-cost[game[:-1]+'A']
            if subgroup=='all' or subgroup==('equal' if not gap else 'D_faster' if gap<0 else 'A_faster'):
                games.append(game)
        t=len(games)
        stats['paired'][arm+'_'+subgroup]=dict(n=t,mean9=sum(cost[g] for g in games)/t,
          **{k:round(sum(by_game[g][k] for g in games)/(t*272**2),8) for k in cols})
(out/'summary.json').write_text(json.dumps(stats,sort_keys=True,indent=2)+'\n')
for k in ('A_all','D_all'): print(k,stats['paired'][k])
print('Historical seams',groups['fixed'])

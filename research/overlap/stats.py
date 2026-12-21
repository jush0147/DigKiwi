"""Per-opening inference. Different arms of a seed always stay together."""
import collections, csv, json, math, statistics, sys
from run import ARMS

assert __debug__
def est(xs):
    m=sum(xs)/len(xs)
    radius=1.96*statistics.stdev(xs)/math.sqrt(len(xs))
    return [round(x,6) for x in (m,m-radius,m+radius)]

def paired(xs):
    return dict(mean95=est(xs), win_tie_loss=[sum(x<0 for x in xs),
           xs.count(0),sum(x>0 for x in xs)], minimum=min(xs),maximum=max(xs))

def main(src,dst):
    games={}
    for row in csv.DictReader(src):
        game=games.setdefault(row.pop('seed'),{})
        arm=row.pop('arm')
        assert arm not in game
        game[arm]={k:int(x) for k,x in row.items()}
    G=list(games.values())
    assert all(list(game)==ARMS for game in G)
    print('Pairs',len(G))
    report=dict(n=len(G),arms={},paired={},terms={})
    for arm in ARMS:
        X=[g[arm] for g in G]
        full=sum(x['nodes'] for x in X)
        cut=sum(x['cutnodes'] for x in X)
        first={k:dict(sorted(collections.Counter(x[k] for x in X).items()))
            for k in ('diff','first','last')}
        avg={f't{i}':est([x[f't{i}'] for x in X]) for i in range(1,28)}
        report['arms'][arm]=dict(unfinished=sum(x['d']<27 for x in X),
            time=avg,full=full,cut=cut,steps=sum(x['n'] for x in X),
            first_difference=first,hit_before_end=sum(x['risk'] for x in X))
        print(arm,' '.join(f'{avg["t"+str(i)][0]:6.3f}' for i in (9,11,18,20,27)),
              'fail',report['arms'][arm]['unfinished'],'same as FF',first['diff'].get(-1,0))
    contrasts=['22-00','11-00','22-11','22-FF','11-FF','00-FF','LL-00','22-LL',
               '33-FF','44-FF','2F-0F','1F-0F','2F-1F','2F-FF','F2-F0','02-00','20-00',
               '22-20','22-02','F1-F0','F2-F1','FF-F0','FF-0F']
    for pair in contrasts:
        a,b=pair.split('-')
        report['paired'][pair]=r={}
        for i in range(1,28):
            t=f't{i}'
            r[t]=paired([g[a][t]-g[b][t] for g in G])
        print(pair,'T27',r['t27']['mean95'],r['t27']['win_tie_loss'])
    for i in range(1,28):
        t=f't{i}'
        # 2x2 inclusion-exclusion on the same opening.
        report['terms'][t]=est([g['22'][t]-g['20'][t]-g['02'][t]+g['00'][t] for g in G])
    # Is a fixed shared k enough for identical actions for *all* larger k?
    hist=collections.Counter()
    for g in G:
        hist[1+max([-1]+[k for k in range(5) if g[str(k)*2]['diff']>=0])]+=1
    report['minimum_stable_overlap']=dict(sorted(hist.items()))
    json.dump(report,dst,indent=2)
    dst.write('\n')

if __name__=='__main__':
    with open(sys.argv[1]) as src,open(sys.argv[2],'w') as dst: main(src,dst)

"""Report counts and single-process measurements separately. Times are never test thresholds."""
import collections
import json
import lzma
import math
import statistics
import sys
from solve import read as live
from audit import refs


def clocks(folder, name):
    with open(folder + '/' + name + '.ns') as f:
        return [int(t) / 1e6 for t in f]


def report(tag, times, graphs, solutions, old):
    print(tag,len(solutions))
    n = len(solutions)
    assert n == len(graphs) and all(len(v)==n for v in times.values())
    joint = collections.Counter()
    opt = collections.Counter()
    times['graph+solve'] = [a+b for a,b in zip(times['lazy'],times['solutions'], strict=True)]
    for label, values in times.items():
        assert len(values)==n
        print(label, 'sum_ms p50 p95 max', *(round(v,3) for v in
               (sum(values), statistics.median(values), sorted(values)[math.ceil(n*0.95)-1], max(values))))
    if old:
        ratios = [r/c for r,c in zip(times['ref'],times['graph+solve'])]
        print('ratios total median slower_count', round(sum(times['ref'])/sum(times['graph+solve']),3),
              round(statistics.median(ratios),3),sum(v<=1 for v in ratios))
        print('reference move keys, successful records',sum(o[4] for o in old),sum(o[5] for o in old))
    print('kind',dict(collections.Counter(k for k,s in graphs)))
    work=sum((collections.Counter(s) for k,s in graphs),collections.Counter())
    work['peak']=max(s['peak'] for k,s in graphs)
    print('work',dict(work))
    for z in solutions:
        if not z:
            continue
        joint[len(z[3][0])] += 1
        opt[len(z[4].get(str(z[5]),z[3])[0])] += 1
    print('uniform',sorted(opt.items()),'all weights',sorted(joint.items()))
    print('timing gaps',dict(collections.Counter((z[1][0]<z[1][1],z[1][1]<z[1][2],
                                                 z[1][2]<z[1][3]) for z in solutions if z)))


if __name__=='__main__':
    measure = sys.argv[1:] == ['measure']
    root = 'target' if measure else 'evidence'
    def read(name):
        if measure:
            yield from live(name)
        else:
            with lzma.open('evidence/'+name+'.xz') as f:
                yield from map(json.loads, f)
    all_stats = []
    if measure:
        for direct,lazy in zip(read('direct'),read('lazy'),strict=True):
            assert direct[:2]==lazy[:2] and direct[3]==lazy[3]
            all_stats.append(direct[2]['move_queries'])
        print('direct move keys',sum(all_stats[:196]),sum(all_stats[196:]))
    G = [(k,s) for k,_,s,_ in read('lazy')]
    S = list(read('solutions'))
    old = [t[0] for t in refs()]
    for tag,a,b in [('H',0,196),('V',196,763)]:
        times = {f:clocks(root,f)[a:b] for f in ('ref','direct','full','lazy','solutions')}
        report(tag,times,G[a:b],S[a:b],old[a:b])
        full = [s for _,_,s,_ in read('full')][a:b]
        print('full move keys, edges',sum(s['move_queries'] for s in full),sum(s['graph_edges'] for s in full))
    report('P',{'lazy':clocks(root,'probe'),'solutions':clocks(root,'psolutions')},
           [(k,s) for k,_,s,_ in read('pgraph')],list(read('psolutions')),None)
    for tag,values in read('profiles'):
        if tag.startswith('H') and values[-2][0]==1 and values[-1][0]==6:
            print(tag,values)

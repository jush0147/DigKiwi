"""Optional diagnostic for larger minimal obstructions. The drop screen can miss examples."""
from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from find import score
from cover import bits
from evaluate import table
import sys,json

roots=list(map(json.loads,open('target/roots')))
sources=[1471,139,1236,1793,1064,1464,1483]


def probes():
    for j in sources:
        a=roots[j]
        assert len(a['q'])==2 and len(a['holes'])==3
        for d in '0123456789':
            if d!=a['holes'][1]:
                for w in permutations('IJLSTZ'):
                    yield j,''.join(w)+'O',a['holes'][:2]+d,a


def candidates():
    for line in open('target/bulk.out'):
        i,*raw=line.split()
        moves={(int(h,16)<<60)+int(b,16) for h,b in (e.split(':')for e in raw)}
        for x in range(10):
            options={m>>(10*x)&1023 for m in moves}
            high=sum(s.bit_count()==8 for s in options)
            if high>=6 and all(s.bit_count()<9 for s in options):
                yield int(i),x,high


def obstruction(obj):
    scores=table(obj)
    best=0
    for x in range(10):
        winners=[sum(1<<i for i,d in enumerate(scores.values()) if d.get(10*x+y)) for y in range(10)]
        winners=[m for m in winners if m]
        intersection=[-1]
        for z in range(1,1<<len(winners)):
            one=z&-z
            intersection.append(intersection[z-one]&winners[one.bit_length()-1])
            if not intersection[z] and all(intersection[z-k] for k in bits(z)):
                best=max(best,z.bit_count())
    return best


def check(job):
    i,data=job
    return i,*data[:3],obstruction(score(data,'lazy'))


if __name__=='__main__':
    if len(sys.argv)>1:
        for i,(j,w,h,a) in enumerate(probes()):
            print(i,a['carry']+w,h,*a['actual'])
    else:
        data=list(probes())
        selection=list(candidates())
        print('cases',len(data),'candidate (index,x,high)',selection)
        with ProcessPoolExecutor(4) as pool:
            for row in pool.map(check,[(i,data[i]) for i in sorted({i for i,x,n in selection})]):
                print(*row)

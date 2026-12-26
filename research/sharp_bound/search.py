"""Final discovery grids. Reconstruct ordered jobs, or run exact movement on candidates."""
import itertools
import json
import re
import sys
from pathlib import Path

from certify import run

roots = list(map(json.loads, Path('target/roots').read_text().splitlines()))


def patterns():
    yield from ['2471351','2471381','2471681','2476318']
    for line in Path('../second_hole/two.txt').read_text().splitlines():
        m = re.search(r"^(\d+).*Fraction\((\d+), (\d+)\), \((\d), (\d)", line)
        if m and int(m[2]) > 15*int(m[3]):
            yield m[1]+m[4]+m[5]
    for old in ['24713','24716','24763','24715','24718','24753','24723']:
        for a,b in itertools.permutations('12345678',2):
            if a!=old[-1] and (b in '18' or a in '158'):
                yield old+a+b


def grid5():
    assert roots[1536] == json.loads(Path('base.json').read_text())
    for h in dict.fromkeys(patterns()):
        for perm in itertools.permutations('SLIJTO'):
            yield 1536, 'I'+''.join(perm), h


def grid4():
    for idx in (119,345,1133):
        a = roots[idx]
        h = a['holes']
        for j,k in itertools.product('0123456789', repeat=2):
            if h[1]==j or j==k:
                continue
            for p in itertools.permutations(a['tape'][2:]+a['q']):
                yield idx,a['carry']+''.join(p),h[:2]+j+k


def jobs(g):
    return grid5() if g==5 else grid4()


def evaluate(g):
    inputs = list(jobs(g))
    count = positive = sharp = 0
    for line in open('target/grid%d.out'%g):
        i,w,h,*v = line.split()
        idx,word,holes = inputs[int(i)]
        count += 1
        if g==5:
            if [w,h,*v]!=['210','0','205','205']:
                continue
            h = holes
        else:
            assert w==word and h[:4]==holes
            if v!=['1','6']:
                continue
        a = roots[idx]
        a = dict(a,tape=a['tape'][:2]+word[1:-1],q=word[-1],holes=h[:g])
        assert sorted(a['tape'][1:]+a['q'])==list('IJLOSTZ')
        x,y = map(int,h[g:])
        assert h[g-1]!=h[g] and x!=y
        fronts = [run(a,x,y,m)[1] for m in ('drop','lazy')]
        goal = [(210,0),(205,205)] if g==5 else [(42,0),(36,36)]
        positive += 1
        sharp += fronts[1]==goal
        print(i,idx,word,h,*fronts)
    print('g',g,'inputs',len(inputs),'screen records',count,'candidates',positive,'exact hits',sharp)


if __name__=='__main__':
    g = int(sys.argv[1])
    if sys.argv[2]=='jobs':
        for i,(idx,word,h) in enumerate(jobs(g)):
            print(i,word,h,*roots[idx]['actual'])
    else:
        evaluate(g)

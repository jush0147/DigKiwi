"""Index exhaustive path lists by action sequence. Keep all compatible worlds."""
from collections import Counter,defaultdict
import sys,json
from itertools import permutations
from pathlib import Path
from functools import cache

TYPES='IOTSZJL'
bags=[''.join(v) for v in permutations(TYPES)]
@cache
def group(prefix):
    assert len(prefix)==len(set(prefix))
    return sum(1<<i for i,v in enumerate(bags) if v.startswith(prefix))

def routes(src):
    sets=defaultdict(int)
    count=0
    words=set()
    for path in src:
        word=None
        for line in open(path):
            if line.startswith('B '):
                assert word is None
                word=line.split()[1]
                assert word not in words
                words.add(word)
                assert len(word) in (2,3,6)
                cover=group(word)
                assert cover
                n=0
            elif line.startswith('R '):
                key=line[2:-1]
                sets[key]|=cover
                n+=1
            elif line.startswith('E '):
                _,name,nodes,solutions,ok,*_=line.split()
                assert name==word and ok=='1' and int(solutions)==n
                word=None
                count+=n
        assert word is None
    assert len(words)==46+5040
    by_length=Counter()
    for line,bits in sorted(sets.items()):
        v=list(map(int,line.split()))
        path=[v[i:i+4]for i in range(0,len(v),4)]
        j=[i+1 for i,x in enumerate(path) if x[-1]==-1]
        assert (len(j),len(path)) in [(7,9),(7,10),(9,12),(9,13)]
        assert j[-1]==len(path)
        by_length[len(path)]+=1
        print(json.dumps([path,hex(bits)],separators=(',',':')))
    print('paths',count,'unique',len(sets),dict(by_length),file=sys.stderr)
if __name__=='__main__':routes(sys.argv[1:])

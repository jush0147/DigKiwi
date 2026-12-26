"""Construct two policies, each with g−2 fixed responses. Check the full solver separately."""
import itertools
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, '../second_hole')
from frontier import pareto
from score import P, X
from witness import replay

A = dict(id='sharp', tape='IZJLSIT', q='O', holes='24715', carry='I',
         pile=[1019,745,0,0,0], actual=[1019,1001,768,512,0,0,0,0,0], remaining=67)
B = dict(id='four', tape='OOTZLJI', q='S', holes='4398', carry='O',
         pile=[903,901,0,0,0], actual=[999,997,0,0,0,0,0,0,0], remaining=71)


def run(a, x, y, mode):
    p = subprocess.run(['target/release/second-hole',mode,'2',
                        'trace' if mode=='drop' else 'none', str(x), str(y), a['q']],
                       input=json.dumps(a), capture_output=True, text=True, check=True)
    z = json.loads(p.stdout)
    _, f = next(pareto(a,z,[(x,y,a['q'])]))
    return z, f, p.stderr


def certify(text,a,x,y,idx,missing):
    common = len(a['holes'])-2
    W = [a['q']+''.join(t) for t in itertools.permutations(P,common)]
    choices = defaultdict(dict)
    for line in text.splitlines():
        (h,*tag), mask, path = json.loads(line)
        assert h == x and (mask == X or mask & 2)
        dig = path[0][1]
        if dig != (mask == X):
            continue
        # Only use a single common prefix per policy.
        key = tuple(tuple(row) for row in path[:common])
        prefix = ''.join(P[i] for i in tag if i != 7)
        for w in W:
            if w.startswith(prefix):
                choices[key].setdefault(w, path)
    all_paths = []
    for name,dig in [('D',True),('P',False)]:
        words = [w for w in W if dig or not w[1:].startswith(missing)]
        options = [k for k,v in choices.items() if k[0][1]==dig and sorted(v)==words]
        key = min(options)
        print(name,'fixed prefix',key,'coverage',len(words))
        for w in words:
            all_paths.append(dict(a,idx=idx,x=x,y=y,policy=name,goal=1 if dig else 2,
                                  path=choices[key][w],tail=w))
    replay(all_paths)
    for name in 'DP':
        rows = [json.loads(l) for l in Path('target/replay').read_text().splitlines()]
        rows = [r for r in rows if r[1]==name]
        print(name,'lock counts including trigger',sorted(Counter(len(r[5]) for r in rows).items()))
        print('common keys',*[step[1] for step in rows[0][5][:1+common]])
        for i in range(1+common):
            assert len({r[5][i][1] for r in rows}) == 1


    return Path('target/replay').read_text()


def main():
    replay_data = ''
    for a,x,y,idx,missing,front in [
        (B,6,1,116178,'O',[(42,0),(36,36)]),
        (A,7,1,81024,'OS',[(210,0),(205,205)])]:
        for mode in ['drop','free','lazy','force','raw','native']:
            z,f,trace = run(a,x,y,mode)
            print(mode, f, z['stats'])
            assert f == ([(42,42)] if a is B and mode=='free' else front)
            if mode == 'drop':
                replay_data += certify(trace,a,x,y,idx,missing)
            if mode == 'lazy':
                ref = z['table']
            if mode in ['force','raw','native']:
                assert ref == z['table']
    Path('target/routes').write_text(replay_data)


if __name__=='__main__':
    main()

"""After looking at study two, expand its unresolved positions by reveal history."""
import csv
import gzip
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from evaluate import HERE, positions, packet, rules, encode, line

PREV = HERE.parent/'reveal_order'
sys.path.insert(1,str(PREV))
from scores import roots, recover
from second import Replay

# Same search as the forward reference. Export every live three-move prefix.
EXTRA = '''
            Bits certified=lower && level==2?v.lo:0;
            for(Bits b=certified;b;b&=b-1){
                int i=countr_zero(b);
                cout<<"! "<<(1u<<i);
                for(int t=0;t<3;t++)cout<<' '<<token(path[t]);
                for(int t=3;t<lengths[i];t++)cout<<' '<<token(witness[i][t]);
                cout<<endl;
            }
            cout<<"= "<<certified<<' '<<v.hi;
            for(int t=0;t<3;t++)cout<<' '<<token(path[t]);
            cout<<endl;
'''


def run(dst):
    obs=positions(HERE/'last')
    keys=[(int(r['game']),int(r['locked'])) for r in csv.DictReader((HERE/'last/timing.csv').open())
          if r['pick']=='open' and r['mode']=='defer' and r['pass']=='0']
    reference={(*k,r['move']):(int(r['F']),int(r['R'])) for r in csv.DictReader((HERE/'last/reference.csv').open())
               if (k:=(int(r['game']),int(r['locked']))) in keys}
    src=(HERE/'prove.cpp').read_text()
    src=src.replace('            a.combined|=v.hi;',EXTRA+'            a.combined|=v.hi;')
    src=src.replace('bool emit=false;', 'bool emit=true;')
    dst.mkdir(exist_ok=False)
    physical=dst/'physical.gz'
    result={}
    with tempfile.TemporaryDirectory() as d:
        cpp=Path(d)/'expand.cpp'
        cpp.write_text(src)
        exe=Path(d)/'expand'
        subprocess.run(['g++','-O3','-march=native','-std=c++20','-I',HERE,cpp,'-o',exe],check=True)
        lines=[]
        for k in keys:
            payload=encode([*rules(), line(obs[k])])
            rows=subprocess.check_output([exe,'forward'],input=payload,text=True).splitlines()
            assert rows[-1].startswith('# 0 ') and ' open ' in rows.pop()
            lines.append('@ %d %d'%k)
            lines.extend(rows)
        physical.write_bytes(gzip.compress(('\n'.join(lines)+'\n').encode(),mtime=0))
    lo,hi=recover(dst)
    assert list(lo)==keys
    assert {(*k,a):(v['F'],roots(hi[k])[a]['R']) for k in keys for a,v in roots(lo[k]).items()}==reference
    data={}
    for k in keys:
        o=obs[k]
        name='%d,%d'%k
        data[name]=dict(o=o,words=[''.join(v) for v in permutations(packet(o)[2])])
        assert lo[k]==hi[k]
        result[name]=dict(packet=line(o),prefixes=len(lo[k]),values=roots(lo[k]))
    played=subprocess.check_output(['node',PREV/'replay.mjs',physical],input=json.dumps(data),text=True)
    # Further restriction. Fix two moves and allow the third to depend
    # only on the first new letter (even though two have been revealed).
    for k in keys:
        name='%d,%d'%k
        branches=result[name]['pairs']={}
        for (a,b,c),bits in lo[k].items():
            v=branches.setdefault(a+' '+b,dict(third={}))
            v['third'][c]=[(bits>>(6*j)&63).bit_count() for j in range(4)]
        for a,r in result[name]['values'].items():
            def value(v):
                return sum(max(xs) for xs in zip(*v['third'].values()))
            score=max(value(v) for p,v in branches.items() if p.split()[0]==a)
            r['third_from_first']=score
            assert score==r['S']==r['R']
    n=m=b=0
    traces=[r.split()[2:] for r in lines if r.startswith('!')]
    for row,path in zip(played.splitlines(),traces,strict=True):
        name,w,steps=json.loads(row)
        o=data[name]['o']
        q=o['current']+''.join(o['next'])+w
        h=o['hold']
        engine=Replay(o)
        n+=1
        for t,step in enumerate(steps):
            h=engine.play(q[t],h,step)
            if t==1:
                branch=result[name]['pairs'][' '.join(path[:2])]
                state=dict(hold=h,cap=step['cap'],garbage=engine.g,digs=sum(v['digs'] for v in steps[:2]))
                assert branch.setdefault('after_two',state)==state
            m+=1
            b+=len(step['keys'])
    assert n==sum(v.bit_count() for masks in lo.values() for v in masks.values())
    result['verified']=dict(paths=n,locks=m,keys=b)
    (dst/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    run(Path(sys.argv[1]))

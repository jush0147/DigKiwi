"""Recompute choices from truncated public history and verify constructive bounds."""
import tempfile
from itertools import permutations
from study_run import plan
from panel import HERE,ROOT,Path,json,gzip,sys,subprocess,packet,rules,encode,line
from open_cases import EXTRA,Replay,recover

def inspect(folder,build,dst):
    info=json.loads(subprocess.check_output(['node',HERE/'replay.mjs',folder]))
    seeds=json.loads((folder/'draw.json').read_bytes())['seeds']
    data={}
    menus={}
    for i,seed in enumerate(seeds):
        event=json.loads(gzip.decompress((folder/f'{i:02}.json.gz').read_bytes()))
        t=event['t']
        *rows,end=[json.loads(r) for r in gzip.decompress((folder/f'{i:02}.jsonl.gz').read_bytes()).splitlines()]
        assert end['seed']==seed
        public=[dict(observation=r['observation']) for r in rows if t is None or r['observation']['locked']<=t]
        chosen=json.loads(json.dumps(plan(build,public)))
        for key,value in chosen.items():
            if key=='eligible':assert value==[u for u in event[key] if t is None or u<=t]
            else:assert value==event[key],(i,key)
        if t is None:continue
        o=public[-1]['observation']
        data[f'{i},{t}']=dict(o=o,words=[''.join(w) for w in permutations(packet(o)[2])])
        menus[i,t]=event['menu']
    src=(ROOT/'stop_search/prove.cpp').read_text()
    src=src.replace('            a.combined|=v.hi;',EXTRA+'            a.combined|=v.hi;')
    src=src.replace('bool emit=false;', 'bool emit=true;')
    with tempfile.TemporaryDirectory() as d:
        cpp=Path(d)/'expand.cpp'
        cpp.write_text(src)
        exe=Path(d)/'expand'
        subprocess.run(['g++','-O3','-march=native','-std=c++20','-I',ROOT/'stop_search',cpp,'-o',exe],check=True)
        lines=[]
        for k,m in menus.items():
            payload=encode([*rules(),line(data['%d,%d'%k]['o'])])
            rows=subprocess.check_output([exe,'forward'],input=payload,text=True).splitlines()
            assert rows.pop().startswith('# 0 ')
            lines.append('@ %d %d'%k)
            lines.extend(rows)
        physical=Path(d)/'physical.gz'
        physical.write_bytes(gzip.compress(('\n'.join(lines)+'\n').encode(),mtime=0))
        lo,hi=recover(Path(d))
        assert lo==hi and list(lo)==list(menus)
        for k,m in menus.items():
            for a,mask in zip(m['options'],m['masks']):
                assert lo[k][(*m['prefix'],a)]==mask
            assert max(v.bit_count() for v in lo[k].values())==m['global_fixed']
        # Keep just the proofs for the selected options to avoid counting
        # other ways to attain the same score in this verification.
        proofs=[]
        for row in lines:
            if row.startswith('@'):
                _,i,t=row.split()
                m=menus[int(i),int(t)]
                proofs.append(row)
            elif row.startswith('!'):
                p=row.split()[2:5]
                if p[:2]==m['prefix'] and p[2] in m['options']:proofs.append(row)
        out=dst/'proofs.gz'
        out.write_bytes(gzip.compress(('\n'.join(proofs)+'\n').encode(),mtime=0))
        played=subprocess.check_output(['node',ROOT/'reveal_order/replay.mjs',out],input=json.dumps(data),text=True)
    n=moves=buttons=0
    for row in played.splitlines():
        name,w,steps=json.loads(row)
        o=data[name]['o']
        q=o['current']+''.join(o['next'])+w
        h=o['hold']
        engine=Replay(o)
        n+=1
        for t,step in enumerate(steps):
            h=engine.play(q[t],h,step)
            moves+=1
            buttons+=len(step['keys'])
    assert n==sum(sum(map(sum,m['counts'])) for m in menus.values())
    info.update(proof_paths=n,proof_moves=moves,proof_keys=buttons,forward_prefixes=sum(map(len,lo.values())))
    print(info)
    (dst/'verified.json').write_text(json.dumps(info,indent=2)+'\n')

if __name__=='__main__':
    inspect(*map(Path,sys.argv[1:]))

"""Full legal three-placement tables on a reused sample, before measuring transfer."""
import csv,gzip,json,sys,subprocess
from pathlib import Path
from zipfile import ZipFile
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(1,str(ROOT/'stop_search'))
from evaluate import rules,line,encode,unseen
from inputs import packet
sys.path.insert(1,str(ROOT/'reveal_order'))
from scores import roots
from itertools import permutations

def archived():
    seen=set()
    for group,count in [('reserve/results',120),('reserve/lift',48),('branching/results',80),
                        ('stop_search/blind',32),('stop_search/last',32)]:
        src=ROOT/group
        seeds=json.loads((src/'draw.json').read_bytes())['seeds']
        assert len(seeds)==count
        z=ZipFile(src/'games.zip') if count>32 else None
        for i,seed in enumerate(seeds):
            assert seed not in seen
            seen.add(seed)
            data=gzip.decompress(z.read(f'{i:03}-wide.jsonl.gz') if z else (src/f'{i:02}.jsonl.gz').read_bytes())
            *tape,end=data.splitlines()
            end=json.loads(end)
            assert end['strategy']=='wide' and end['seed']==seed and end['pieces']==len(tape)
            yield [json.loads(r)['observation'] for r in tape]
        if z:z.close()

def eligible(o):
    g=o['garbage_rows']
    return (6<=o['locked']<110 and o['hold'] and 7<=g<=9 and o['remaining']>=16 and
            not any(o['rows'][g+6:]) and unseen(o).bit_count()==4)

def positions():
    return {(i,o['locked']):o for i,tape in enumerate(archived()) for o in tape if eligible(o)}

def compile_table(work):
    src=(ROOT/'stop_search/prove.cpp').read_text()
    tag='            a.combined|=v.hi;'
    assert src.count(tag)==1
    src=src.replace(tag,'''            cout<<"= "<<(lower && level==2?v.lo:0)<<' '<<v.hi;
            for(int t=0;t<3;t++)cout<<' '<<token(path[t]);
            cout<<endl;
'''+tag)
    (work/'table.cpp').write_text(src)
    subprocess.run(['g++','-std=c++20','-O3','-march=native','-I',ROOT/'stop_search',work/'table.cpp','-o',work/'table'],check=True)

def tables(obs,exe):
    buf=encode([*rules(),*map(line,obs.values())])
    raw=subprocess.check_output([exe,'full'],text=True,input=buf)
    tmp={}
    j=0
    for r in raw.splitlines():
        tag,*v=r.split()
        if tag=='#':
            assert int(v[0])==j
            yield tmp
            j+=1
            tmp={}
        else:
            assert tag=='=' and len(v)==5
            p=tuple(v[2:])
            assert p not in tmp
            tmp[p]=tuple(map(int,v[:2]))
    assert j==len(obs) and not tmp

def collect(work):
    compile_table(work)
    obs=positions()
    print('eligible',len(obs),flush=True)
    def block(j):
        keys=list(obs)[j::4]
        return dict(zip(keys,tables({k:obs[k] for k in keys},work/'table'),strict=True))
    with ThreadPoolExecutor(4) as pool:
        tab={k:v for b in pool.map(block,range(4)) for k,v in b.items()}
    rows=[(*k,*p,*v) for k in obs for p,v in tab[k].items()]
    (work/'masks.gz').write_bytes(gzip.compress(encode(rows).encode(),mtime=0))
    print('positive',sum(bool(x) for x in tab.values()),'triples',len(rows))

def recover(file):
    data={}
    for r in gzip.open(file,'rt'):
        i,t,a,b,c,u,v=r.split()
        data.setdefault((int(i),int(t)),{})[a,b,c]=int(u),int(v)
    return data

if __name__=='__main__':collect(Path(sys.argv[1]))

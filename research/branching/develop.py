"""Historical conditional check. Replay both branches under the same four replacements."""
import sys,json,gzip,hashlib,struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from study import player,historical,ROOT
from rule import decision,proposal
sys.path.insert(0,str(ROOT/'research'))
from scout.collect import rpc,store

def run(binary,host,folder):
    games=list(historical(36))
    seeds=json.loads((ROOT/'research/reserve/results/draw.json').read_text())['seeds']
    folder.mkdir(exist_ok=True,parents=True)
    def shard(j):
        with player(binary) as ask,rpc([host]) as simulate,rpc(['node',ROOT/'research/prism/grid.mjs']) as verify:
            for i in range(j,len(games),4):
                f=folder/f'case-{i:03}.json'
                if f.exists():continue
                scans=[]
                case={'i':i,'scans':scans}
                g=games[i]
                for t in range(6,110):
                    o,d=g[t]['observation'],g[t]['decision']
                    v=ask(o,d)
                    if not v:continue
                    scans.append((t,v))
                    m=proposal(v)
                    if not m or 'grid' in case: continue
                    act=[d['inputs'],decision(o,m)['inputs']]
                    a,b,c,e=struct.unpack('<4Q',hashlib.sha256(f'branch-dev-{i}-{t}'.encode()).digest())
                    data=simulate(dict(seed=seeds[i],prefix=[r['decision']['inputs'] for r in g[:t]],observed=o,
                                      actions=act,worlds=[[x,y] for x in [a,b] for y in [c,e]]))
                    assert verify(dict(root=o,actions=act,grid=data))==160
                    case.update(t=t,actions=act,grid=data)
                f.write_text(json.dumps(case))
                print(i,case.get('t'),flush=True)
    with ThreadPoolExecutor(4) as pool: list(pool.map(shard,range(4)))
    store(folder/'pilot.jsonl.gz',[json.loads(p.read_text()) for p in sorted(folder.glob('case-*.json'))])
if __name__=='__main__':run(sys.argv[1],sys.argv[2],Path(sys.argv[3]))

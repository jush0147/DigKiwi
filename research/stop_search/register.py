"""The frozen V2 Wide player supplies positions. The solver never controls it."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import gzip,json,secrets,subprocess,sys,time
from inputs import HERE
import draw as previous

N=32
def hashes(binary,solver):
    return {name:sha256(Path(f).read_bytes()).hexdigest() for name,f in [('host',binary),('prove',solver)]}

def validate(seeds):
    assert len(seeds)==len(set(seeds))==N
    previous.N=N
    previous.validate(seeds)
    for p in [HERE.parent/'branching/results/draw.json']:
        assert set(seeds).isdisjoint(json.loads(p.read_bytes())['seeds'])
    # Look for additional literal IDs in this lineage. Limit to tracked text.
    matches=subprocess.run(['git','grep','-I','-l','-F','-f','-','HEAD','--', 'research',':!research/stop_search'],
                           text=True,input='\n'.join(seeds)+'\n',capture_output=True)
    assert matches.returncode==1 and not matches.stderr,(matches.stdout,matches.stderr)

def launch(mode,folder,binary,solver):
    manifest=folder/'draw.json'
    build=hashes(binary,solver)
    if mode=='draw':
        assert not subprocess.check_output(['git','status','--porcelain'])
        assert not manifest.exists()
        freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
        seeds=[str(secrets.randbits(64)) for _ in range(N)]
        record=dict(freeze=freeze,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,
                    binaries=build,check='branching/draw.validate + branching + git grep tracked research')
        folder.mkdir(exist_ok=True)
        with manifest.open('x') as f:f.write(json.dumps(record,indent=2)+'\n')
        validate(seeds)
        print('No overlap detected in the declared sources.')
        return
    record=json.loads(manifest.read_bytes())
    seeds=record['seeds']
    if mode=='play':
        assert build==record['binaries']
        assert subprocess.check_output(['git','show','HEAD:research/stop_search/blind/draw.json'])==manifest.read_bytes()
        assert not subprocess.check_output(['git','diff','--name-only',record['freeze'],'HEAD','--','.',':!research/stop_search/blind'])
        validate(seeds)
    else:assert mode=='repeat'
    def worker(i):
        output=folder/f'{i:02}.jsonl.gz'
        if output.exists():
            blob=gzip.decompress(output.read_bytes())
        else:
            blob=subprocess.check_output([binary,'--strategy','wide','--seed',seeds[i],'--limit','240','--trace'])
            tmp=output.with_suffix('.tmp')
            tmp.write_bytes(gzip.compress(blob,mtime=0))
            tmp.replace(output)
        end=previous.check(blob,seeds[i],'wide')
        assert len(blob.splitlines())==end['pieces']+1
        print(i,end['status'],end['pieces'],flush=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(worker,range(N)))
if __name__=='__main__':launch(sys.argv[1],Path(sys.argv[2]),*sys.argv[3:])

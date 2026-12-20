"""Register one complete paired experiment, without filtering or replacement."""
from datetime import datetime,timezone
from importlib.util import spec_from_file_location,module_from_spec
import argparse,secrets
from trial import (Path,ROOT,simulator,build,result,subprocess,ThreadPoolExecutor,gzip,json)

HERE=Path(__file__).resolve().parent
N=80
ARMS=('wide','branch')
SIZES={a:N for a in ARMS}

def jobs():
    for i in range(N):
        for a in ARMS: yield i,a

def name(i,a):
    return f'{i:03}-{a}.jsonl.gz'

def check(data,seed,arm):
    end=json.loads(data.splitlines()[-1])
    assert end['strategy']==arm and end['seed']==seed and arm in ARMS
    assert end['limit']==240 and end['source']=='reject' and end['bound'] is None
    assert end['status'] in ('finish','limit','topout','no_move')
    return end

def validate(seeds):
    spec=spec_from_file_location('reserve_draw',HERE.parent/'reserve/draw.py')
    reserve=module_from_spec(spec)
    spec.loader.exec_module(reserve)
    reserve.N=N
    reserve.validate(seeds)
    assert len(set(seeds))==N
    for f in ('lift','results'):
        assert set(seeds).isdisjoint(json.loads((reserve.HERE/f/'draw.json').read_bytes())['seeds'])

def main(host,solver,folder,raw,reproduce):
    folder.mkdir(exist_ok=True)
    manifest=folder/'draw.json'
    hashes=build(host,solver)
    if raw is None:
        assert not reproduce and not manifest.exists()
        assert not subprocess.check_output(['git','status','--porcelain'])
        freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
        seeds=[str(secrets.randbits(64)) for _ in range(N)]
        record=dict(freeze=freeze,time=datetime.now(timezone.utc).isoformat(),sizes=SIZES,
                    seeds=seeds,binaries=hashes)
        with manifest.open('x') as out: out.write(json.dumps(record,indent=2)+'\n')
        validate(seeds)
        return
    m=json.loads(manifest.read_bytes())
    assert m['sizes']==SIZES and (reproduce or hashes==m['binaries'])
    validate(m['seeds'])
    raw.mkdir(exist_ok=True,parents=True)
    if (raw/'draw.json').exists():
        assert (raw/'draw.json').read_bytes()==manifest.read_bytes()
        assert json.loads((raw/'build.json').read_bytes())==hashes
    else:
        assert not list(raw.iterdir())
        (raw/'build.json').write_text(json.dumps(hashes))
        (raw/'draw.json').write_bytes(manifest.read_bytes())
    def worker(j):
        with simulator(host,solver) as play:
            for i in range(j,N,4):
                sample=raw/f'{i:03}.json'
                if sample.exists(): continue
                pair=play(m['seeds'][i])
                for arm,game in zip(ARMS,pair[:2],strict=True):
                    data=result(game)
                    check(data,m['seeds'][i],arm)
                    (raw/name(i,arm)).write_bytes(gzip.compress(data,mtime=0))
                tmp=sample.with_suffix('.tmp')
                tmp.write_text(json.dumps(pair[2]))
                tmp.replace(sample)
                print(i,flush=True)
    with ThreadPoolExecutor(4) as pool: list(pool.map(worker,range(4)))

if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('host','solver','folder','--raw'): p.add_argument(key,type=Path)
    p.add_argument('--reproduce',action='store_true')
    main(**vars(p.parse_args()))

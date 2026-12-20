"""One prospective draw, one frozen program with four policies, four independent worker processes."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import resource
import secrets
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from relay import neon
from paired_diagnostics.corpus import check_fresh

N=120
ARMS=('wide',)
SIZES=dict.fromkeys(ARMS,N)
ORDERS=list(permutations(ARMS))


def jobs():
    for i in range(N):
        for a in ORDERS[i%len(ORDERS)]:
            yield i,a


def name(i,a):
    return f'{i:03}-{a}.jsonl.gz'


def check(data,seed,arm):
    end=json.loads(data.splitlines()[-1])
    assert arm in ARMS and end['strategy']==arm and end['seed']==seed
    assert end['source']=='reject' and end['limit']==240 and end['bound'] is None
    assert end['status'] in ('finish','topout','limit','no_move')
    assert end['pieces']<=240 and (end['status']!='limit' or end['pieces']==240)
    return end


def validate(seeds):
    assert len(seeds)==N
    fp='c21080becca86f05332d66d6f4574071e1b45ef2:research/first_principles/'
    for f in ('dev/dev_64.txt','blind/blind_256.txt'):
        assert set(seeds).isdisjoint(subprocess.check_output(['git','show',fp+f],text=True).splitlines())
    panel={str(int.from_bytes(sha256(f'DigKiwi/bag-cap/v1/{i}'.encode()).digest()[:8],'big'))
           for i in range(64)}
    assert set(seeds).isdisjoint(panel|{'13561664937333871548','8927141098130747419','15818451016100473251'})
    check_fresh(seeds)  # includes panel A, all Flux blocks plus its 64 extra draws
    assert set(seeds).isdisjoint(json.loads((HERE.parent/'relay/results/draw.json').read_bytes())['seeds'])
    # Panel B is an independent stream. Check all openings, including first-stage rejects.
    import numpy as np
    import hashlib
    key=bytes.fromhex('67e8d14403b50df8eb5942f277a2ac267013d202f6cf1b04a25453a4d4220716')
    ids=set(map(int,seeds))
    dev=hashlib.shake_256(b'neon-dev-01').digest(8*262144)
    assert ids.isdisjoint(np.frombuffer(dev,dtype='<u8').tolist())
    assert set(seeds).isdisjoint(json.loads((HERE.parent/'sprint3/development/calibration_seeds.json').read_bytes()))
    for study in ('sub160','sprint3','scout','prism','strata'):
        assert set(seeds).isdisjoint(json.loads((HERE.parent/study/'results/draw.json').read_bytes())['seeds'])
    digest=sha256()
    for i in range(256):
        data=hashlib.shake_256(f'neon-sprint-v1/{i}/'.encode()+key).digest(8*131072)
        digest.update(data)
        assert ids.isdisjoint(np.frombuffer(data,dtype='<u8').tolist())
    assert digest.hexdigest()=='370d2e8b57f810aaeb956974ae34a5c5f1e1a7b0792bccb956b17e302ca01b19'
    assert set(seeds).isdisjoint(neon.seeds())
    assert set(seeds).isdisjoint(json.loads((HERE.parent/'convert/results/draw.json').read_bytes())['seeds'])
    assert set(seeds).isdisjoint(json.loads((HERE.parent/'ledge/results/draw.json').read_bytes())['seeds'])
    for sub in ('results','wide'):
        previous=json.loads((HERE.parent/'reach'/sub/'draw.json').read_bytes())['seeds']
        assert set(seeds).isdisjoint(previous)


def play(task):
    i,a,seed,binary,raw=task
    dest=raw/name(i,a)
    cpu=dest.with_suffix('.cpu')
    if dest.exists():
        check(gzip.decompress(dest.read_bytes()),seed,a)
        assert float(cpu.read_text())>0
        return
    start=resource.getrusage(resource.RUSAGE_CHILDREN)
    blob=subprocess.check_output([binary,'--strategy',a,'--seed',seed,'--limit','240','--trace'])
    stop=resource.getrusage(resource.RUSAGE_CHILDREN)
    check(blob,seed,a)
    cpu.write_text(str((stop.ru_utime-start.ru_utime)+(stop.ru_stime-start.ru_stime)))
    tmp=dest.with_suffix('.partial')
    tmp.write_bytes(gzip.compress(blob,mtime=0))
    tmp.replace(dest)
    print(i,a,flush=True)


def run(folder,binary,raw,reproduce):
    hashes={"play":sha256(binary.read_bytes()).hexdigest()}
    manifest=folder/'draw.json'
    if raw is None:
        assert not reproduce and not subprocess.check_output(['git','status','--porcelain'])
        freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
        seeds=[str(secrets.randbits(64)) for _ in range(N)]
        validate(seeds)
        record=dict(diagnostic_key=secrets.token_hex(32),freeze=freeze,time=datetime.now(timezone.utc).isoformat(),binaries=hashes,
                    sizes=SIZES,seeds=seeds)
        folder.mkdir(exist_ok=True)
        with manifest.open('x') as f:
            f.write(json.dumps(record,indent=2)+'\n')
        return
    data=json.loads(manifest.read_bytes())
    validate(data['seeds'])
    assert data['sizes']==SIZES and (reproduce or hashes==data['binaries'])
    raw.mkdir(exist_ok=True,parents=True)
    if (raw/'draw.json').exists():
        assert (raw/'draw.json').read_bytes()==manifest.read_bytes()
        assert json.loads((raw/'hashes.json').read_bytes())==hashes
    else:
        assert not any(raw.iterdir())
        (raw/'hashes.json').write_text(json.dumps(hashes))
        (raw/'draw.json').write_bytes(manifest.read_bytes())
    tasks=[(i,a,data['seeds'][i],binary,raw) for i,a in jobs()]
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(play,tasks))


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument('--reproduce',action='store_true')
    run(**vars(p.parse_args()))

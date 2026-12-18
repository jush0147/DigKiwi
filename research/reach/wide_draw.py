"""Prospective two-binary Wide comparison, independent from the Reach draw."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess

from draw import HERE, check, check_fresh, name

N=48
ARMS=('wide','priority')


def jobs():
    for i in range(N):
        for a in ARMS if i%2==0 else ARMS[::-1]:
            yield i,a


def validate(seeds):
    assert len(seeds)==N
    old=json.loads((HERE/'results/draw.json').read_bytes())
    assert set(old['seeds']).isdisjoint(seeds)
    check_fresh(seeds)


def run(folder,control,treatment,raw,reproduce):
    binaries=dict(zip(ARMS,[control,treatment],strict=True))
    digests={a:sha256(b.read_bytes()).hexdigest() for a,b in binaries.items()}
    assert len(set(digests.values()))==2
    manifest=folder/'draw.json'
    if raw is None:
        assert not reproduce
        assert not subprocess.check_output(['git','status','--porcelain'])
        freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
        seeds=[str(secrets.randbits(64)) for _ in range(N)]
        validate(seeds)
        info=dict(freeze=freeze,time=datetime.now(timezone.utc).isoformat(),binaries=digests,
                  sizes={a:N for a in ARMS},seeds=seeds)
        with manifest.open('x') as f:
            f.write(json.dumps(info,indent=2)+'\n')
        return
    info=json.loads(manifest.read_bytes())
    validate(info['seeds'])
    assert reproduce or info['binaries']==digests
    raw.mkdir(parents=True,exist_ok=True)
    if (raw/'draw.json').exists():
        assert (raw/'draw.json').read_bytes()==manifest.read_bytes()
        assert (raw/'binaries.json').read_bytes()==json.dumps(digests).encode()
    else:
        assert not any(raw.iterdir())
        (raw/'binaries.json').write_text(json.dumps(digests))
        (raw/'draw.json').write_bytes(manifest.read_bytes())
    def play(pair):
        i,a=pair
        path=raw/name(i,a)
        seed=info['seeds'][i]
        if path.exists():
            check(gzip.decompress(path.read_bytes()),seed,'wide')
            return
        data=subprocess.check_output([binaries[a],'--strategy','wide','--seed',seed,
                                      '--limit','175','--trace'])
        check(data,seed,'wide')
        tmp=path.with_suffix('.partial')
        tmp.write_bytes(gzip.compress(data,mtime=0))
        tmp.replace(path)
        print(i,a,flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(play,jobs()))


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    for a in ('folder','control','treatment'):
        p.add_argument(a,type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument('--reproduce',action='store_true')
    run(**vars(p.parse_args()))

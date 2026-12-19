"""Repeat the overall winner's entire shard using the other build."""
from pathlib import Path
import sys
import time
import subprocess
import gzip
from games import cpu,load
from panels import save,sha
import study
import preflight


def main(root,report):
    assert __debug__
    best=min((load(f) for area in ['saved','complete'] for f in (root/area).glob('*.json')),
             key=lambda r:(r['game']['pieces'],r['spec']['panel'],r['spec']['index']))
    spec=best['spec']
    tag=spec['panel']+f"{spec['index']//study.SIZE:02}"
    binary=root/'generic/release'/preflight.EXE
    before,start=cpu(),time.time()
    raw=subprocess.check_output([binary,'screen'],input=study.panel_block(tag))
    assert raw==gzip.decompress((root/'shards'/(tag+'.bin.gz')).read_bytes())
    counts,locks=study.check(raw)
    save(report/'repeat.json',dict(tag=tag,spec=spec,counts=counts,locks=locks,sha256=sha(raw),
        binary=sha(binary.read_bytes()),start=start,end=time.time(),cpu_s=cpu()-before))


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))

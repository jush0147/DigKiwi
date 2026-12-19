"""Optional overlap of the frozen Runner reruns with the ongoing screen.

Only process known history confirmations and unconditional passes. The main
schedule subsequently checks hashes and reuses these exact same jobs. Avoid
concurrent writers to the same job by leaving the final shards to study.py.
"""
import gzip
import json
from pathlib import Path
import struct
import sys
import time

import games
from games import load
import study


def main(root):
    assert __debug__
    assert len(list((root/'saved').glob('*.json')))==631
    study.confirm(root,1)
    old={g['seed'] for g in games.saved()}
    for tag in study.JOBS[:-8]:
        path=root/'shards'/(tag+'.json')
        while not path.exists():
            time.sleep(4)
        if load(path)['counts'][-1]==0:
            continue
        raw=gzip.decompress((root/'shards'/(tag+'.bin.gz')).read_bytes())
        assert study.sha(raw)==load(path)['sha256']
        src=study.panel_block(tag)
        items=[]
        for v in json.loads(raw[study.SIZE:]):
            if v['stage']==study.PASS:
                i=v['i']
                seed=str(struct.unpack_from('<Q',src,i*8)[0])
                items.append(dict(panel=tag[0],index=study.limits(tag)[0]+i,reason='pass',
                                  stage=study.PASS,history=seed in old,seed=seed))
        games.batch(root/'complete',root/'native/release/digkiwi-play',items,1)


if __name__=='__main__':
    main(Path(sys.argv[1]))

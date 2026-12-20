"""Post hoc retest of overloaded worker outliers, one outstanding RPC at a time."""
import argparse
import gzip
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from draw import ARMS,N,name
from speed import measure,stats


def latency(folder,binary):
    results={}
    with ZipFile(folder/'games.zip') as z:
        for a in ARMS:
            all_turns=[]
            for i in range(N):
                data=map(json.loads,gzip.decompress(z.read(name(i,a))).splitlines()[:-1])
                all_turns.extend((i,t) for t in data if t['decision']['action']=='play')
            worst=sorted(all_turns,key=lambda x:-x[1]['wall_us'])[:64]
            saved=np.array([t['wall_us'] for _,t in all_turns])/1000
            cmd=binary/("sprint-decide" if a=="sprint" else "windows-decide")
            times,diff=measure(cmd,a,[t for _,t in worst])
            assert not diff
            results[a]=dict(n=len(all_turns),over250=int(sum(saved>250)),
                            slowest_64_serial=stats(np.array(times)),
                            samples=[dict(i=i,t=t['observation']['locked'],parallel_ms=t['wall_us']/1000,
                                          serial_ms=ms) for (i,t),ms in zip(worst,times,strict=True)])
            print(a,results[a]['over250'],results[a]['slowest_64_serial'])
    (folder/'latency.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    latency(**vars(p.parse_args()))

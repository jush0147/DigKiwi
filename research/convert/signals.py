"""Match the public decision probe to the offline pair, including abstentions."""
import argparse
from pathlib import Path

from collect import calls,read,pack


def run(folder,binary):
    jobs=read(folder/'jobs.jsonl.gz')
    data=calls(binary,[r['observed'] for r in jobs])
    saved=[]
    for r,(play,x,alt,elapsed) in zip(jobs,data,strict=True):
        wide,flux=r['actions']
        assert play['inputs']==(flux if x[0]==2 else wide)
        assert alt==flux or (alt is None and x[0]==0)
        saved.append(x)
    pack(folder/'signals.jsonl.gz',saved)
    print(len(jobs),'jobs',sum(v[0]!=0 for v in saved),'scored',sum(v[0]==2 for v in saved),'swaps')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    run(**vars(p.parse_args()))

"""Regression across old releases and the public caller."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile
from draw import HERE


def check(binary,output):
    report={}
    for arm,study,old in [('wide','relay','wide'),('convert','convert','convert')]:
        with ZipFile(HERE.parent/study/'results/games.zip') as z:
            *turns,end=map(json.loads,gzip.decompress(z.read('000-'+old+'.jsonl.gz')).splitlines())
        data=subprocess.check_output([binary/'digkiwi-play','--strategy',arm,'--trace','--limit','240',
                                      '--seed',end['seed']])
        *replay,last=map(json.loads,data.splitlines())
        assert last==end
        assert all(dict(x,wall_us=0)==dict(y,wall_us=0) for x,y in zip(turns,replay,strict=True))
        report[arm]=dict(seed=end['seed'],locks=len(replay))
    raw=subprocess.check_output([binary/'digkiwi-play','--strategy','flux','--uniform',
                                 '--seed','15818451016100473251','--trace'])
    *turns,end=map(json.loads,raw.splitlines())
    keys=sum(len(t['decision']['inputs']) for t in turns)
    assert end['status']=='finish' and end['pieces']==159
    report['flux_v2']=dict(seed=end['seed'],locks=len(turns),keys=keys)
    report['binaries']={f:sha256((binary/f).read_bytes()).hexdigest() for f in ('digkiwi-play','digkiwi-decide')}
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('binary',type=Path)
    p.add_argument('output',type=Path)
    check(**vars(p.parse_args()))

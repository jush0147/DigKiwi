"""A second OS draw, with the suffix generator and choices already fixed."""
import fork
import sys,csv
from pathlib import Path
folder=fork.HERE/'confirm'
first=fork.out
from concurrent.futures import ThreadPoolExecutor
import time,subprocess,json

def choices():
    with (fork.HERE/'results/letters.csv').open()as f:
        return [int(float(x['d12'])>0)for x in csv.DictReader(f)]
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='draw':
        print('selected',sum(choices()))
        fork.out=folder
        fork.draw()
    else:
        m=fork.json.loads((folder/'manifest.json').read_bytes())
        assert m['master']!=fork.json.loads((first/'manifest.json').read_bytes())['master']
        b=Path(sys.argv[2]).resolve()
        if mode=='play':
            assert not fork.git('status','--porcelain')
            assert not fork.git('diff','--name-only',m['freeze'],'HEAD','--','.',':!research/return_path/confirm/manifest.json')
            assert fork.mod['hashes'](b)==fork.json.loads((fork.src/'draw.json').read_bytes())['binaries']
        assert m['cases']==fork.generate(m['master'])
        def one(idx):
            result=json.loads(subprocess.check_output(['node',fork.HERE/'fork.mjs',b/'switch-host'],
                                      input=json.dumps(m['cases'][idx]),text=True))
            assert len(result)==24
            dest=folder/f'{idx:02}.json.gz'
            if mode=='play':fork.dump(dest,result)
            else:assert result==fork.read(dest)
        start=time.monotonic()
        with ThreadPoolExecutor(4)as p:
            for j,_ in enumerate(p.map(one,range(len(m['cases']))),1):
                if j%4==0 or j==39:print(mode,j,round(time.monotonic()-start,2),flush=True)

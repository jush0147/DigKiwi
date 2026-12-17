import gzip,hashlib,json,os,resource,subprocess,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
root=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()
assert not any(k.startswith(('NINE_','P1_','GEO_')) for k in os.environ)
def run(pair):
    i,arm=pair
    seed=str(int.from_bytes(hashlib.sha256(f'DigKiwi/A2/full/v1/{i}'.encode()).digest()[:8],'big'))
    name=root/f'{i}-{arm}'
    start=time.monotonic()
    with name.with_suffix('.tmp').open('wb') as out:
        p=subprocess.run(['prlimit','--cpu=900:900','--as=2147483648:2147483648','--',
            bins/('full-step' if arm=='template' else 'full-cache' if arm=='repeat' else 'full-'+arm),seed,'R6','skip-discarded'],env=dict(os.environ,GEO_MODE=arm),stdout=out)
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    row=dict(seed=seed,i=i,arm=arm,cpu=u.ru_utime+u.ru_stime,wall=time.monotonic()-start,status=p.returncode)
    name.with_suffix('.json').write_text(json.dumps(row)+'\n')
    p.check_returncode()
    name.with_suffix('.gz').write_bytes(gzip.compress(name.with_suffix('.tmp').read_bytes(),mtime=0))
    name.with_suffix('.tmp').unlink()
    return row
if __name__=='__main__':
    a,b=('repeat','template') if sys.argv[2:]==['extra'] else ('base','cache')
    with ProcessPoolExecutor(4) as ex:
        for row in ex.map(run,[(0,a),(0,b),(1,b),(1,a)]):print(row,flush=True)

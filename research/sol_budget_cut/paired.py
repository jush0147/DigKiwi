"""Two runs per source, alternating order, retaining the public decisions."""
from offline import *


def pair(i):
    seed=13922001000+i
    f=D/f'pair{i}.json.gz'
    assert 1<=i<=8 and not f.exists()
    results={}
    for label in (['cut','source'] if i%2 else ['source','cut']):
        t=time.monotonic()
        cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
        r=json.loads(subprocess.check_output([BIN,str(seed),label],cwd=ROOT))
        r['elapsed']=time.monotonic()-t
        u=resource.getrusage(resource.RUSAGE_CHILDREN)
        r['process_cpu']=u.ru_utime+u.ru_stime-cpu.ru_utime-cpu.ru_stime
        results[label]=r
    a,b=results['source'],results['cut']
    assert a['seed']==b['seed']==seed and not a['cut'] and b['cut']
    assert a['log'][:b['locks']]==b['log'][:b['locks']]
    assert (a['why']=='win')==(b['why']=='win')
    if b['why']=='geometry':
        assert b['log'][-1][:2]==a['log'][b['locks']][:2]
    else:
        assert a['log']==b['log']
    with gzip.open(f,'wt') as out:
        json.dump(results,out,separators=(',',':'))
    print(seed,a['locks'],b['locks'],a['process_cpu'],b['process_cpu'],b['checks'],flush=True)


if __name__=='__main__':
    for i in map(int,sys.argv[1:]):
        pair(i)

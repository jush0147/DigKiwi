"""After-freeze shortcut, compared against all archived development options."""
from policy5 import *
import numpy as np
def compare(build,src,dst):
    original=Path(__file__).resolve().parent
    (build/'schedule.h').write_text((original/'schedule.cpp').read_text().split('int main(')[0])
    subprocess.run(['g++','-std=c++20','-O3','-march=native','-Wall','-Wextra','-Iresearch/stop_search','-I'+str(build),
                    str(original/'gate.cpp'),'-o',str(build/'gate')],check=True)
    data=json.loads(gzip.decompress((src/'options.gz').read_bytes()))
    pair={(int(r['i']),int(r['t'])):int(r['ns']) for r in csv.DictReader((src/'profile.csv').open())}
    entries=[]
    prompts=[]
    for (i,tape),game in zip(tapes(),data,strict=True):
        for (o,d,opts),(k,t,dig,parsed) in zip(menus(tape,build),game,strict=True):
            assert (i,t,d)==(k,o['locked'],dig)
            qs=[];expected=[]
            for (_,m,q,f),(x,e,lo,hi) in zip(opts,parsed,strict=True):
                assert m==x and list(f)==e
                if f[0]>opts[0][3][0]:continue
                qs.append(q)
                expected.append(lo if select([parsed[0],(x,e,lo,hi)]) else 0)
            if len(qs)<2:continue
            entries.append((i,t,expected))
            prompts.extend([(len(qs),),*qs])
    lines=subprocess.check_output([build/'gate'],input=encode(rules())+TREE+encode(prompts),text=True).splitlines()
    rows=[];passed=0
    for (i,t,answers),line in zip(entries,lines,strict=True):
        ns,*computed=map(int,line.split())
        assert computed==answers
        passed+=sum(bool(z) for z in answers)
        rows.append(dict(i=i,t=t,n=len(computed),ns=ns,original=pair.get((i,t),0)))
    table(dst/'gate.csv',rows)
    timed=[r for r in rows if r['original']]
    assert len(timed)==len(pair)
    def summary(x):
        v=np.array(x)/1e6
        return dict(total_ms=float(v.sum()),median_p95_p99_max=np.percentile(v,[50,95,99,100]).tolist(),
                    over_250=int(np.sum(v>250)))
    result=dict(menus=len(rows),states=sum(r['n'] for r in rows),accepted=passed,
                n=len(timed),gate=summary([r['ns'] for r in timed]),
                original=summary([r['original'] for r in timed]))
    print(result)
    (dst/'gate.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':compare(*map(Path,sys.argv[1:]))

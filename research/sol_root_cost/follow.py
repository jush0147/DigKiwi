"""Post hoc. Force the frozen witness once, then switch to the original BC-4."""
from collect import *
from audit import transition
import statistics

certs=json.loads((HERE/'attainment.json').read_text())
archive=OUT/'follow.json.gz'


def run():
    requests=[]
    for i in range(1,17):
        r=json.load(gzip.open(file('val',i)))
        prefix=r['prefix']
        if prefix[-1]['choice']:
            proof=certs[str(r['seed'])]
            requests.append(json.dumps(dict(seed=r['seed'],o=prefix[-1]['o'],
                prefix=[v['inc'] for v in prefix[:-1]],lb=proof['lb'],path=proof['path'])))
    raw=subprocess.check_output([BIN,'follow'],cwd=ROOT,input='\n'.join(requests)+'\n',text=True)
    return list(map(json.loads,raw.splitlines()))


def measures(trace):
    v={}
    for n in (6,12,18):
        v[f'Z{n}']=trace[n-1][4]
        v[f'D{n}']=sum(t[3] for t in trace[:n])
    for k in 'ZD':
        v[k+'7_18']=v[k+'18']-v[k+'6']
    return v


def check(results):
    assert [str(c['seed']) for c in results]==list(certs)
    rows=[]
    for c in results:
        i=c['seed']%1000
        r=json.load(gzip.open(file('val',i)))
        o=r['prefix'][-1]['o']
        proof=certs[str(c['seed'])]
        deltas=[]
        assert c['seed']==r['seed'] and len(c['traces'])==4
        for (w,tr),ref in zip(c['traces'],r['results'],strict=True):
            assert w==ref['world'] and len(tr)==18 and tr[0][0]==o
            assert [t[1] for t in tr[:6]]==proof['path'] and tr[5][4]==proof['lb']
            base=ref['arms'][0]
            holes={}
            for trace in [base,tr]:
                z=0
                for t,(v,cmd,l,d,total,add) in enumerate(trace):
                    assert v['q']==base[t][0]['q'] and v['mask']==base[t][0]['mask']
                    lines,dug,cost,spawn=transition(v,cmd,trace[t+1][0] if t<17 else None)
                    z+=cost
                    assert (l,d,total,add)==(lines,dug,z,spawn)
                    for j,hole in enumerate(v['rows'][:v['g']]):
                        assert holes.setdefault(100-v['r']+v['g']-j,hole)==hole
            baseline=measures(base)
            deltas.append({k:v-baseline[k] for k,v in measures(tr).items()})
        rows.append(dict(seed=c['seed'],delta={k:statistics.mean(d[k] for d in deltas) for k in deltas[0]}))
    return dict(cpu=sum(c['cpu_ns'] for c in results)/1e9,rows=rows,
                mean={k:statistics.mean(row['delta'][k] for row in rows) for k in rows[0]['delta']})


if __name__=='__main__':
    assert __debug__
    path=HERE/'follow.json'
    if '--write' in sys.argv:
        assert not archive.exists()
        results=run()
        summary=check(results)
        archive.write_bytes(gzip.compress(json.dumps(results).encode(),mtime=0))
        path.write_text(json.dumps(summary,indent=2)+'\n')
    else:
        results=json.load(gzip.open(archive))
        summary=check(results)
        assert summary==json.loads(path.read_text())
        if '--compare' in sys.argv:
            for old,new in zip(results,run(),strict=True):
                assert old==dict(new,cpu_ns=old['cpu_ns'])
    print(summary)

"""Fixed conditional evaluation, no world selection. Keep uncertainty at source level."""
from screen import *


def selected():
    records=json.load(gzip.open(DATA/'val_screen.json.gz'))
    chosen=[]
    for rec,r in zip(records,inputs('val'),strict=True):
        assert rec['seed']==r['seed']
        for e in rec['events']:
            j=e['replace']
            if j is None:
                continue
            o=e['o']
            n=o['n']
            assert r['log'][n]==[o,resource_margin(o),e['inc']]
            assert e['check']['state']=='Open' and e['check']['actions'][0]['status']=='Excluded'
            assert e['alt']['actions'][j]['status']=='Open'
            chosen.append(dict(seed=rec['seed'],o=o,prefix=[x[2] for x in r['log'][:n]],inc=e['inc'],alt=e['keys'][j]))
            break
    return chosen[:6]


def run(req):
    raw=subprocess.check_output([BIN,'veto-pairs'],input=''.join(json.dumps(c)+'\n' for c in req),
                                text=True,cwd=ROOT)
    return list(map(json.loads,raw.splitlines()))


def verify(req,results):
    stats=[]
    for c,r in zip(req,results,strict=True):
        assert c['seed']==r['seed'] and len(r['results'])==4
        for j,pair in enumerate(r['results']):
            assert pair['world']==13973000000+100*(r['seed']%1000)+j
            holes={}
            pieces={}
            assert len(pair['arms'])==2
            row=[c['seed'],pair['world']]
            for cmd,arm in zip([c['inc'],c['alt']],pair['arms'],strict=True):
                log=arm['log']
                assert log[0][0]==c['o'] and log[0][3]==cmd
                for i,(o,status,nodes,k) in enumerate(log):
                    assert o['n']==i+c['o']['n']
                    for m,v in enumerate(o['q']):
                        assert pieces.setdefault(o['n']+m,v)==v
                    for m,v in enumerate(o['rows'][:o['g']]):
                        assert holes.setdefault(100-o['r']+o['g']-m,v)==v
                    if i+1<len(log):
                        assert status!='Excluded'
                        check_transition(o,k,log[i+1][0])
                if arm['why'] in ('geometry','source'):
                    assert arm['n']==o['n'] and arm['r']==o['r'] and status=='Excluded' and k is None
                    assert not possible(o,6)[0]
                else:
                    assert arm['n']==o['n']+1<=161 and arm['r']==o['r']-apply(o,k)[2]
                    assert arm['why'] in ('top','limit','win')
                    if arm['why']=='win':
                        assert arm['r']==0 and cmd!=c['inc']
                row.extend([arm['why'],arm['n']-c['o']['n'],arm['r'],arm['cpu_ns']/1e9])
            stats.append(row)
    return stats


if __name__=='__main__':
    assert __debug__
    req=selected()
    path=DATA/'pairs.json.gz'
    if '--write' in sys.argv:
        results=run(req)
        stats=verify(req,results)
        write(path,results)
    else:
        results=json.load(gzip.open(path))
        stats=verify(req,results)
        if '--compare' in sys.argv:
            current=run(req)
            verify(req,current)
            for data in (current,results):
                for rec in data:
                    for pair in rec['results']:
                        for a in pair['arms']:
                            del a['cpu_ns']
            assert results==current
    print(*stats,sep='\n')

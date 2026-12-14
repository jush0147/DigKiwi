"""Run the fixed, public-input witnesses on the four paired simulator streams."""
from collect import *
from audit import apply,BAG
from attain import refill


def run():
    certs=json.loads((HERE/'attainment.json').read_text())
    requests=[]
    expected=[]
    for i in range(1,17):
        r=json.load(gzip.open(file('val',i)))
        prefix=r['prefix']
        end=prefix[-1]
        if not end['choice']:
            continue
        o=end['o']
        proof=certs[str(r['seed'])]
        alt=end['set'][end['choice'][0]]
        assert proof['status']=='FOUND' and proof['lb']==alt['lb']<end['set'][0]['lb']
        assert proof['path'][0]==alt['cmd']
        req=dict(seed=r['seed'],prefix=[v['inc'] for v in prefix[:-1]],
                 worlds=[w['world'] for w in r['results']],path=proof['path'],lb=proof['lb'],
                 **{k:o[k] for k in ('rows','q','h','mask')})
        requests.append(json.dumps(req))
        trace=[]
        rows,g,h=o['rows'],o['g'],o['h']
        z=dug=0
        for t,cmd in enumerate(proof['path']):
            post,h,d,l,cost=apply(dict(o,rows=rows,g=g,h=h,q=o['q'][t:]),cmd)
            rows,g=refill(post,g-d,d,l)
            z+=cost
            dug+=d
            trace.append([dug,z,BAG[h],g,list(rows[g:])])
        expected.append(dict(seed=r['seed'],trace=trace))
    raw=subprocess.check_output([BIN.with_name('sol_root_replay')],input='\n'.join(requests)+'\n',text=True)
    assert list(map(json.loads,raw.splitlines()))==expected
    print(len(expected),'certificates, simulator agrees with independent lock, four streams each')
    for r in expected:
        print(r['seed'],r['trace'][-1])
    path=HERE/'replay.json'
    s=json.dumps(expected,indent=2)+'\n'
    if '--write' in sys.argv:
        path.write_text(s)
    else:
        assert path.read_text()==s


if __name__=='__main__':
    assert __debug__
    run()

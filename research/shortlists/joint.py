"""Group coincident losses. Query only the public state at the decision."""
from boards import *
def run(b,s,d):
    traces={}
    for i in range(64):
        traces[i]=[json.loads(z)['observation'] for z in gzip.decompress((s/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[:-1]]
    reports={(int(r['i']),int(r['t'])):int(r['loss']) for r in csv.DictReader((d/'continuations.csv').open()) if int(r['viable'])}
    events=Counter((i,t+k-1) for (i,t),k in reports.items() if k)
    jobs=[];meta=[]
    for (i,t),count in sorted(events.items()):
        tape=traces[i]
        o=tape[t]
        assert o['hold'] and o['remaining']>=15
        live=[];lost=[]
        for j in range(t-5,t+1):
            k=reports.get((i,j))
            if k is None or (k and j+k-1<t):continue
            n=4-tape[j]['remaining']+o['remaining']
            if n<=0:continue
            r=6+j-t
            assert 0<n<=min(r,o['garbage_rows']) and r-n<=2
            live.append((r,n))
            if k and j+k-1==t:lost.append((r,n))
        assert len(lost)==count
        for label,targets in [('lost',lost),('live',live)]:
            due=[max([0]+[n for r,n in targets if r<=x]) for x in range(7)]
            jobs.append((holes(o)[:due[-1]],o['current']+''.join(o['next']),o['hold'],o['garbage_rows'],len(cap(o)),*cap(o),*due))
            meta.append((o,due,dict(i=i,t=t,group=label,fresh=int((i,t) in reports),
                                    count=len(targets),targets=' '.join(f'{n}/{r}' for r,n in targets))))
    raw=subprocess.check_output([b/'joint'],input=encode([*rules(),*jobs]),text=True)
    cert=[];lookup=[];items=[]
    for line,(o,due,info) in zip(raw.splitlines(),meta,strict=True):
        grade,*moves=line.split()
        if info['count']==1:assert grade=='2'
        items.append(dict(info,grade=grade,moves=' '.join(moves)))
        if moves:
            lookup.append((len(items)-1,due))
            cert.append((o,'',moves))
    buttons=[]
    for j in range(0,len(lookup),128):
        for (idx,due),(steps,g,held) in zip(lookup[j:j+128],check(cert[j:j+128]),strict=True):
            assert len(steps)<=6
            assert all(sum(r['digs'] for r in steps[:x])>=n for x,n in enumerate(due))
            buttons.append([idx,[r['keys'] for r in steps]])
    assert all(x['grade']!='0' or y['grade']=='0' for x,y in zip(items[::2],items[1::2]))
    print('grouped',len(events),Counter((x['grade'],y['grade'],x['fresh']) for x,y in zip(items[::2],items[1::2])))
    table(d/'joint.csv',items)
    dump(d/'joint_keys.gz',json.dumps(buttons,separators=(',',':')).encode())
if __name__=='__main__':run(*map(Path,sys.argv[1:]))

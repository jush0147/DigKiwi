"""If joint success is impossible, check whether one placement keeps every option."""
from boards import *
def run(b,s,d):
    rows=list(csv.DictReader((d/'joint.csv').open()))
    tasks={};cases={}
    for z in rows:
        if z['grade']=='2':continue
        assert z['grade']=='0'
        i,t=int(z['i']),int(z['t'])
        if (i,t) not in cases:
            cases[i,t]=json.loads(gzip.decompress((s/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[t])['observation']
        o=cases[i,t]
        for item in z['targets'].split():
            n,r=map(int,item.split('/'))
            tasks[i,t,item]=(holes(o)[:n],o['current']+''.join(o['next']),o['hold'],o['garbage_rows'],len(cap(o)),*cap(o),r,n)
    raw=subprocess.check_output([b/'defer'],input=encode([*rules(),*tasks.values()]),text=True)
    dump(d/'individual.gz',raw.encode())
    answers={}
    for key,line in zip(tasks,raw.splitlines(),strict=True):
        options={}
        for block in line.split(' | ')[1:]:
            level,m,*v=block.split()
            options[m]=([m]+v if level=='2' else [])
        assert any(options.values())
        answers[key]=options
    certs={};out=[]
    for z in rows:
        if z['grade']=='2':continue
        i,t=int(z['i']),int(z['t'])
        group=[answers[i,t,a] for a in z['targets'].split()]
        hi=set.intersection(*(set(o) for o in group))
        lo=sorted(set.intersection(*({m for m,v in o.items() if v} for o in group)))
        result='defer' if lo else 'unknown' if hi else 'forced'
        if lo:
            for o,a in zip(group,z['targets'].split(),strict=True):
                certs[i,t,a,lo[0]]=(cases[i,t],'',o[lo[0]])
        out.append(dict(i=i,t=t,group=z['group'],targets=z['targets'],result=result,common=' '.join(lo),upper=' '.join(sorted(hi))))
    keys=[]
    jobs=list(certs.values());meta=list(certs)
    for j in range(0,len(jobs),128):
        for key,(steps,g,h) in zip(meta[j:j+128],check(jobs[j:j+128]),strict=True):
            n,r=map(int,key[2].split('/'))
            assert len(steps)<=r and sum(x['digs'] for x in steps)==n
            keys.append([key,[x['keys'] for x in steps]])
    same={}
    for (i,t,a,m),v in keys:assert same.setdefault((i,t,m),v[0])==v[0]
    print('option',Counter((w['group'],w['result']) for w in out),len(keys),sum(len(v) for _,v in keys))
    table(d/'defer.csv',out)
    dump(d/'defer_keys.gz',json.dumps(keys,separators=(',',':')).encode())
if __name__=='__main__':run(*map(Path,sys.argv[1:]))

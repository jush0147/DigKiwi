"""Resolve every attainable exposed-garbage count at the two-lock endpoint."""
from windows import *

def inspect(build,path):
    tasks=[]
    for e in census(build):
        if not e['lower']:continue
        tr=stream(e['panel'],e['i'])[e['t']:]
        base=tr[0][0]
        target=tr[2][0]
        if target['remaining']!=base['remaining']-1:continue
        for g in [max(3,e['g']-1),9]:
            q=task(dict(r=1,n=1),tr,2)
            assert q[-len(cap(target))-2]==target['garbage_rows']
            jobs=(*q[:6],*state(base),target['hold'],g,len(cap(target)),*cap(target))
            tasks.append((dict(e,late=target['garbage_rows'],early=g),jobs))
    data=batch(build,tasks,100000,['full'])
    print(Counter(x['result'] for x in data))
    out=[x for x in data if x['result']=='route']
    print(Counter((x['late'],x['early']) for x in out))
    table(path,out)


def independent(build,path):
    job=[]
    masks=Counter()
    for a in csv.DictReader(path.open()):
        masks[a['panel'],int(a['i']),int(a['t'])]|=1<<int(a['early'])
    keys=[]
    for e in census(build):
        if not e['lower']:continue
        key=e['panel'],e['i'],e['t']
        tr=stream(*key[:2])[key[2]:]
        if tr[2][0]['remaining']==tr[0][0]['remaining']:continue
        keys.append(key)
        job.append(task(dict(r=1,n=1),tr,2)[4:])
    raw=subprocess.check_output([build/'paircheck'],input=encode([*list(rules())[162:],*job]),text=True)
    mismatches=[]
    for key,upper in zip(keys,map(int,raw.splitlines()),strict=True):
        assert not (masks[key]&~upper)
        if masks[key]!=upper:mismatches.append((key,masks[key],upper))
    print('Two-lock upper',len(keys),'differences',len(mismatches),mismatches[:4],flush=True)
    dump(path.parent/'two.gz',raw.encode())
    return mismatches

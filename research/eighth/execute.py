"""From a public end choice to a key trace. Use the original paired host."""
from policy import *
sys.path.insert(1,str(BASE))
from follow import read,conditions,dump,ThreadPoolExecutor
from paired_stats import digs,measures,table
from shifted import audit
from second import Replay

def check(jobs):
    raw=subprocess.check_output(['node',HERE/'replay.mjs'],input=json.dumps(jobs),text=True)
    for (o,extra,path),line in zip(jobs,raw.splitlines(),strict=True):
        steps=json.loads(line)
        engine=Replay(o)
        held=o['hold']
        for piece,step in zip(o['current']+''.join(o['next'])+extra,steps):
            assert len(step['keys'])<=40
            held=engine.play(piece,held,step)
        assert len(steps)<=6+len(extra)
        yield steps,engine.g,held

def choices(data):
    selected=defaultdict(dict)
    jobs=[]; metadata=[]
    for (k,root,o,orig,old),(info,ends,masks,row) in zip(games(),data,strict=True):
        d=root['remaining']-o['remaining']
        src=packet(o,d)[0]
        for j in sorted({row['clean'],row['cover']}):
            e=ends[j]
            jobs.append((o,src[-1],e.path))
            metadata.append((k,d,j,e))
    for (k,d,j,e),(steps,g,held) in zip(metadata,check(jobs),strict=True):
        assert d+sum(x['digs'] for x in steps)==7 and steps[-1]['digs']
        assert d+sum(x['digs'] for x in steps[:5])>=6
        assert (tuple(steps[-1]['cap']),held,g)==(e.rows,e.held,e.g)
        selected[k][j]=[x['keys'] for x in steps]
    return selected

def play(data,folder,build,generate):
    src=BASE/'results'
    manifest=json.loads((src/'draw.json').read_bytes())
    selected=choices(data)
    lookup=defaultdict(lambda:[{},{}])
    for ((i,ix),root,o,orig,old),(_,_,_,row) in zip(games(),data,strict=True):
        ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        word=packet(o,root['remaining']-o['remaining'])[0][-4:]
        arm=ev['menu']['match'][word[:2]]
        for name in ('clean','cover'):
            if name=='cover' and row['clean']==row['cover']:continue
            routes=lookup[name,i][arm]
            assert word not in routes
            routes[word]=ev['plans'][arm]+selected[i,ix][row[name]]
    def job(key):
        name,i=key
        dest=folder/name/f'{i:02}.json.gz'
        dest.parent.mkdir(exist_ok=True,parents=True)
        ev,tape=read(src,i)
        t=ev['t']
        seeds=conditions(manifest['key'],i)
        payload=dict(seed=manifest['seeds'][i],o=json.loads(tape[t])['observation'],
                     prefix=[json.loads(r)['decision']['inputs'] for r in tape[:t]],
                     plans=ev['plans'],routes=lookup[key],
                     conditions=[(ix,*seeds[ix-1]) for ix,_ in ev['worlds'][1:]])
        if generate:
            raw=subprocess.check_output([build/'follow-host'],input=json.dumps(payload)+'\n',text=True)
            dump(dest,raw.encode())
        for (ix,pair),(j,after) in zip(ev['worlds'][1:],json.loads(gzip.decompress(dest.read_bytes())),strict=True):
            assert ix==j
            for k,(a,v) in enumerate(zip(pair,after,strict=True)):
                o=a['trace'][3][0]
                word=packet(o,payload['o']['remaining']-o['remaining'])[0][-4:] if v else None
                if v:
                    keys=lookup[key][k][word]
                    assert [p[1] for p in v['trace'][:len(keys)]]==keys
                    assert a['trace'][:3]==v['trace'][:3]
                    assert v['trace'][3][0]==o and measures(v)['joint']
                    assert digs(v,len(keys))==7 and digs(v,len(keys)-1)==6
    tasks=[(n,i) for n in ['clean','cover'] for i in range(64) if (BASE/f'diagnostic/{i:02}.json.gz').exists()]
    print('executing',len(tasks),flush=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(job,tasks))
    result={}
    for n in ['clean','cover']:
        dst=folder/n
        proof=json.loads(subprocess.check_output(['node',BASE/'check_follow.mjs',src,dst]))
        other=audit(src,dst)
        assert proof['shifts']==other['shifts'] and proof['forced_locks']==other['second_locks']
        proof.update(other)
        result[n]=proof
    assert result['clean']['forced']==333 and result['cover']['forced']==sum(q['clean']!=q['cover'] for *_,q in data)
    print(result)
    return result

if __name__=='__main__':play(load_data(Path(sys.argv[1])),Path(sys.argv[2]),Path(sys.argv[3]),True)

"""Exploratory execution of one deterministic winning suffix, if available."""
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
from pathlib import Path
import json,gzip,sys,subprocess
from study_run import HERE,ROOT,conditions,dump
from paired_stats import measures,table,interval
import numpy as np

def read(src,i):
    event=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
    rows=gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()
    return event,rows

def routes(src):
    evidence=src/'proofs.gz'
    data={}
    paths=[]
    for row in gzip.open(evidence,'rt'):
        tag,*v=row.split()
        if tag=='@':
            i,t=map(int,v)
            event,tape=read(src,i)
            m=event['menu']
            words=[''.join(w) for w in permutations(m['bag'])]
            data[f'{i},{t}']=dict(o=json.loads(tape[t])['observation'],words=words)
        else:
            paths.append((i,m['options'].index(v[3]),words[int(v[0]).bit_length()-1]))
    out=subprocess.check_output(['node',ROOT/'reveal_order/replay.mjs',evidence],input=json.dumps(data),text=True)
    lookup=defaultdict(lambda:[{},{}])
    for (i,arm,w),r in zip(paths,out.splitlines(),strict=True):
        name,word,steps=json.loads(r)
        assert name.startswith(f'{i},') and w==word and word not in lookup[i][arm]
        lookup[i][arm][w]=[x['keys'] for x in steps]
    return lookup

def run(src,dst,build):
    manifest=json.loads((src/'draw.json').read_bytes())
    lookup=routes(src)
    dst.mkdir(exist_ok=True)
    def job(i):
        dest=dst/f'{i:02}.json.gz'
        ev,tape=read(src,i)
        t=ev['t']
        seeds=conditions(manifest['key'],i)
        payload=dict(seed=manifest['seeds'][i],o=json.loads(tape[t])['observation'],
                     prefix=[json.loads(r)['decision']['inputs'] for r in tape[:t]],
                     plans=ev['plans'],routes=lookup[i],
                     conditions=[(ix,*seeds[ix-1]) for ix,_ in ev['worlds'][1:]])
        raw=subprocess.check_output([build/'follow-host'],input=json.dumps(payload)+'\n',text=True)
        dump(dest,raw.encode())
        print(i,'done',flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(job,lookup))

def combine(src,dst):
    lookup=routes(src)
    all_rows=[]
    g=defaultdict(list)
    per_arm=Counter()
    check=0
    for i in lookup:
        ev,tape=read(src,i)
        m=ev['menu']
        words=[''.join(w) for w in permutations(m['bag'])]
        played=json.loads(gzip.decompress((dst/f'{i:02}.json.gz').read_bytes()))
        for (index,pair),(ix,after) in zip(ev['worlds'][1:],played,strict=True):
            assert index==ix
            ab=''.join(pair[0]['trace'][2][0]['next'][3:])
            pick=m['match'][ab]
            r=dict(i=i,t=ev['t'],ab=ab)
            for name,k in [('match',pick),('reverse',1-pick)]:
                orig=pair[k]
                word=''.join(orig['trace'][4][0]['next'][1:])
                feasible=(m['masks'][k]>>words.index(word))&1
                assert feasible==int(after[k] is not None)
                route=after[k] or orig
                if feasible:
                    assert route['trace'][:3]==orig['trace'][:3]
                    keys=lookup[i][k][word]
                    assert [x[1] for x in route['trace'][:len(keys)]]==keys
                    per_arm[name]+=1
                before=measures(orig)
                forced=measures(route)
                assert forced['joint']==feasible
                for tag,vals in [('wide',before),('force',forced)]:
                    for metric,v in vals.items():r[name+'_'+tag+'_'+metric]=v
            all_rows.append(r)
            g[i].append(r)
        check+=1
    proof=json.loads(subprocess.check_output(['node',HERE/'check_follow.mjs',src,dst]))
    from shifted import audit
    second=audit(src,dst)
    assert proof["shifts"]==second["shifts"] and proof["forced_locks"]==second["second_locks"]
    proof.update(second)
    table(dst/'paired.csv',all_rows)
    stats=dict(starts=check,forced=per_arm,replay=proof)
    for metric in ('joint','d8','d10','d16','d24','ge15','ge16'):
        def contrast(fn):
            return interval([np.mean([fn(r) for r in group]) for group in g.values()])
        def value(r,arm,policy):
            return r[arm+'_'+policy+'_'+metric]
        def interaction(r,policy):
            return (value(r,'match',policy)-value(r,'reverse',policy))/2
        d=stats[metric]={}
        for policy in ['wide','force']:
            d[policy]=dict(gain=contrast(lambda r:interaction(r,policy)))
            for arm in ['match','reverse']:
                d[policy][arm]=float(np.mean([value(r,arm,policy) for r in all_rows]))
        d['interaction_change']=contrast(lambda r:interaction(r,'force')-interaction(r,'wide'))
        d['force_on_match']=contrast(lambda r:value(r,'match','force')-value(r,'match','wide'))
    (dst/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(check,stats['forced'],stats['d24'])

if __name__=='__main__':
    mode,src,dst,*build=sys.argv[1:]
    if mode=='run':run(Path(src),Path(dst),Path(build[0]))
    else:
        assert mode=='combine'
        combine(Path(src),Path(dst))

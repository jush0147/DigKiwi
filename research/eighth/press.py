"""Intervene a second time, using only public observations at dig seven."""
from compare import *
from collections import defaultdict
from policy import PAIRS

def query(o,t):
    assert 8<=t<=10 and o['hold']
    g=o['garbage_rows']
    h=(1023^o['rows'][g-1]).bit_length()-1
    cap=o['rows'][g:]
    while cap and not cap[-1]:cap.pop()
    src=(o['current']+''.join(o['next']))[:12-t]
    return (2,h,o['hold'],src,g,len(cap),*cap)

def experiment(build,src,dst,generate):
    data=load_data(build)
    summary=results(data,src)
    base=BASE/'results'
    manifest=json.loads((base/'draw.json').read_bytes())
    evs={}
    stored={}
    for tag in ['clean','cover']:
        for f in (src/tag).glob('*.json.gz'):
            i=int(f.name[:2])
            if i not in evs:evs[i]=read(base,i)
            for ix,pair in json.loads(gzip.decompress(f.read_bytes())):
                for arm,v in enumerate(pair):
                    if v:stored[i,ix,tag]=(arm,v)
    items=[]; requests=[]; expected=[]
    for row,(_,ends,masks,score) in zip(summary,data,strict=True):
        i,ix=row['i'],row['draw']
        arm,v=stored.get((i,ix,'cover'),stored[i,ix,'clean'])
        t=row['cover_t7']
        o=v['trace'][t][0]
        a=query(o,t)
        requests.append(a)
        expected.append((masks[score['cover']][0]>>PAIRS.index(a[3][-2:]))&1)
        items.append((i,ix,arm,v,t,o))
    paths=reach(build,requests)
    assert [int(bool(p)) for p in paths]==expected
    good=iter(check([(item[-1],'',p) for item,p in zip(items,paths) if p]))
    jobs=defaultdict(lambda:dict(routes=[{},{}],append=[{},{}]))
    forced={}
    for (i,ix,arm,v,t,o),p in zip(items,paths,strict=True):
        if not p:continue
        steps,_,_=next(good)
        assert sum(a['digs'] for a in steps)==steps[-1]['digs']==1
        prefix=[x[1] for x in v['trace'][:t]]
        keys=[x['keys'] for x in steps]
        word=packet(v['trace'][3][0],digs(v,3))[0][-4:]
        assert word not in jobs[i]['routes'][arm]
        jobs[i]['routes'][arm][word]=prefix
        jobs[i]['append'][arm][word]=dict(o=o,keys=keys)
        forced[i,ix]=prefix+keys
    assert next(good,None) is None
    print('feasible',len(forced),flush=True)
    folder=dst/'press' if generate else src/'press'
    if generate:
        folder.mkdir(exist_ok=True,parents=True)
        def run(i):
            ev,tape=evs[i]
            seeds=conditions(manifest['key'],i)
            t=ev['t']
            payload=dict(seed=manifest['seeds'][i],o=json.loads(tape[t])['observation'],
                         prefix=[json.loads(r)['decision']['inputs'] for r in tape[:t]],
                         plans=ev['plans'],**jobs[i],
                         conditions=[(ix,*seeds[ix-1]) for ix,_ in ev['worlds'][1:]])
            raw=subprocess.check_output([build/'press-host'],input=json.dumps(payload)+'\n',text=True)
            dump(folder/f'{i:02}.json.gz',raw.encode())
        with ThreadPoolExecutor(4) as pool:list(pool.map(run,evs))
    proof=json.loads(subprocess.check_output(['node',BASE/'check_follow.mjs',base,folder]))
    other=audit(base,folder)
    assert proof['shifts']==other['shifts'] and proof['forced_locks']==other['second_locks']
    assert proof['forced']==len(forced)
    proof.update(other)
    replayed={}
    for f in folder.glob('*.json.gz'):
        for ix,pair in json.loads(gzip.decompress(f.read_bytes())):
            for k,v in enumerate(pair):
                if v:replayed[int(f.name[:2]),ix,k]=v
    for row,(i,ix,arm,v,t,o),ok in zip(summary,items,expected,strict=True):
        g=replayed.pop((i,ix,arm)) if ok else v
        assert g['trace'][:t]==v['trace'][:t] and g['trace'][t][0]==o
        assert len(g['trace'])==24
        if ok:
            plan=forced[i,ix]
            assert [a[1] for a in g['trace'][:len(plan)]]==plan
            assert digs(g,len(plan))==8 and digs(g,len(plan)-1)==7
        ds=[digs(g,n) for n in range(25)]
        row['possible']=ok
        for j in range(8,25):row[f'press_d{j}']=ds[j]
        for j in range(7,11):row[f'press_t{j}']=ds.index(j) if j in ds else 25
    assert not replayed
    table(dst/'press.csv',summary)
    out=dict(replay=proof)
    for key,group in [('all',summary),('late',[r for r in summary if r['late']]),
                      ('possible',[r for r in summary if r['possible']])]:
        out[key]=dict(n=len(group),both=sum(r['possible'] and r['cover_t8']<=12 for r in group),
                      outcomes=aggregate(group,('wide','cover','press')))
    (dst/'press.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(out['all']['outcomes']['press'],flush=True)

if __name__=='__main__':experiment(*map(Path,sys.argv[1:4]),'--generate' in sys.argv)

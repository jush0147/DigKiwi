"""Regenerate choices, audit prefix equality and replay every lock twice."""
from crossed import *
from shifted import audit as second_audit
from tempfile import TemporaryDirectory

def trajectories(src,j):
    return json.loads(gzip.decompress((src/f'{j:03}.json.gz').read_bytes()))

def check_all(src,build):
    manifest=json.loads((src/'draw.json').read_bytes())
    inputs=[int(x) for v in manifest['cells'] for group in ('pieces','holes') for x in v[group]]
    assert len(inputs)==len(set(inputs))==798
    old=json.loads((ROOT/'option_value/results/draw.json').read_bytes())
    prior=set(map(int,old['seeds']))
    for v in manifest['cells']:prior.update(conditions(old['key'],v['i'])[v['ix']-1])
    assert prior.isdisjoint(inputs)
    design=HERE/'design'
    regenerated=build/'audit-design'
    save(build,regenerated)
    for file in design.iterdir():
        clone=regenerated/file.name
        if file.suffix=='.gz':assert gzip.decompress(file.read_bytes())==gzip.decompress(clone.read_bytes())
        else:assert file.read_bytes()==clone.read_bytes()
    designs=json.loads((design/'plans.json').read_bytes())
    endpoints=list(parse(gzip.open(design/'ends.gz','rt')))
    grouped=defaultdict(list)
    statuses=Counter()
    for d,(j,job),ends in zip(designs,jobs(manifest),endpoints,strict=True):
        by_cell=trajectories(src,j)
        assert len(by_cell)==9
        for cell,group in enumerate(by_cell):
            # The pinned second checker takes any list of worlds per start.
            grouped[d['i']].append([9*j+cell,group])
            for idx,game in enumerate(group):
                statuses[game['status']]+=1
                assert game['trace'][0][0]==job['o']
                if not idx:continue
                n=d['u']-d['t']
                assert digs(game,n-1)==0 and digs(game,n)==1
                e=ends[d['selected'][idx-1]][0]
                assert match(e,game['trace'][n][0])
            a,b=(group[k]['trace'][d['u']-d['t']][0] for k in d['arm'][1:3])
            for field in ('locked','remaining','hold','current','next','garbage_rows'):
                assert a[field]==b[field]
            assert a['rows'][:a['garbage_rows']]==b['rows'][:b['garbage_rows']]
            assert sum(x.bit_count() for x in a['rows'])==sum(x.bit_count() for x in b['rows'])
    result=json.loads(subprocess.check_output(['node',HERE/'replay.mjs',src,design]))
    with TemporaryDirectory(dir=build) as tmp:
        for i,group in grouped.items():dump(Path(tmp)/f'{i:02}.json.gz',json.dumps(group).encode())
        other=second_audit(ROOT/'option_value/results',Path(tmp))
    converted=sorted([[ix//9,ix%9,k,j] for i,ix,k,j in other['shifts']])
    assert result['locks']==other['second_locks'] and converted==sorted(result['shifts'])
    result.update(second_locks=other['second_locks'],status=statuses,games=len(grouped))
    return result

if __name__=='__main__':
    src,build,dst=map(Path,sys.argv[1:])
    out=check_all(src,build)
    print(out)
    (dst/'verified.json').write_text(json.dumps(out,indent=2)+'\n')

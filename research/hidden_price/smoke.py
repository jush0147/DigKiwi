"""Development replays on three old starts, with no new draws."""
from trials import base,game,here,Path,sys,json,gzip
root=here.parent/'safe_finish'/'blind'
out=Path(sys.argv[1])
out.mkdir()
seeds=json.load(open(root/'draw.json'))['seeds']
for i in [0,9,3]:
    game(Path(sys.argv[2]),out,i,seeds[i],'play')
    name=f'{i:02d}.jsonl.gz'
    tr=list(map(json.loads,gzip.open(root/name)))
    again=list(map(json.loads,gzip.open(out/name)))
    for x in tr+again:x.pop('wall_us',None)
    assert tr==again
    for v in base['read'](out/f'{i:02d}.json.gz'):
        if 'policies' in v:print(i,v['t'],tr[-1]['pieces'],[p['fork']['pieces']for p in v['policies']],flush=True)

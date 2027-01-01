"""Pre-trial self test, four starts from #431. Writes only to a new directory."""
from trials import base,game,here,Path,sys,json,gzip
root=here.parent/'lost_chances'/'blind'
out=Path(sys.argv[1])
out.mkdir()
seeds=json.load(open(root/'draw.json'))['seeds']
for i,row in enumerate(gzip.open(root/'wide.jsonl.gz')):
    if i not in (24,61,69,95):continue
    tr=json.loads(row)
    game(Path(sys.argv[2]),out,i,seeds[i],'play')
    again=list(map(json.loads,gzip.open(out/f'{i:02d}.jsonl.gz')))
    for x in tr+again:x.pop('wall_us',None)
    assert tr==again
    for v in base['read'](out/f'{i:02d}.json.gz'):
        for p in v['certs']:print(i,v['t'],p['h'],tr[-1]['pieces'],p['fork']['pieces'])

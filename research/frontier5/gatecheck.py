"""Retrospective equivalence on all registered prefixes. No timing inference."""
from policy5 import *
def verify(src,build,dst):
    rows=[];prompts=[];entries=[];selections={}
    for i,tape in tapes(src):
        alt,_=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        selections[i]=alt
        if alt:tape=tape[:alt['t']+1]
        for o,d,opts in menus(tape,build):
            filtered=[a for a in opts if a[3][0]<=opts[0][3][0]]
            if len(filtered)<2:continue
            prompts.extend([(len(filtered),),*(x[2] for x in filtered)])
            entries.append((i,o['locked'],filtered))
    results=subprocess.check_output([build/'gate'],input=encode(rules())+TREE+encode(prompts),text=True)
    choices={}
    for (i,t,opts),line in zip(entries,results.splitlines(),strict=True):
        _,*lo=map(int,line.split())
        assert len(opts)==len(lo)
        candidates=[(-C[envelope(v)][4],-v.bit_count(),a[3],a[1],v) for v,a in zip(lo,opts) if v]
        if candidates:
            assert i not in choices
            best=min(candidates)
            choices[i]=t,best[-2],best[-1]
    for i,alt in selections.items():
        assert choices.get(i)==((alt['t'],alt['move'],alt['after'][0]) if alt else None)
        rows.append(dict(i=i,changed=int(bool(alt)),t=alt['t'] if alt else None,
                         menus=sum(j==i for j,_,_ in entries),
                         states=sum(len(g) for j,_,g in entries if j==i)))
    table(dst/'agreement.csv',rows)
    print(len(rows),len(choices),len(entries),sum(r['states'] for r in rows))
if __name__=='__main__':verify(*map(Path,sys.argv[1:]))

"""Run a fresh Nine decision for each public second-turn observation on a known success branch."""
from dev import *
def move(t):return t['decision']['path'][1:-1].split(', ')
def advance(o,a,c):
    q=o['current_and_next_five']
    r,h=s.lock(o['board_bottom_up'],o['hold'],q[0],a)
    assert o['bag_mask']>>s.BAG.index(c)&1
    m=(o['bag_mask']^(1<<s.BAG.index(c))) or 127
    return dict(board_bottom_up=r,hold=h,current_and_next_five=q[1:]+c,garbage=sum('G' in x for x in r),
                revealed=o['revealed']+1,bag_mask=m,deadline=' '*10)
if __name__=='__main__':
    results=[]; checks=[]
    for i in (1,2,4,15,17,18):
        o,paths,row=get(i)
        t=load(here/f'layers-dev-{i}.json')['raw']
        for k in sorted({w[0] for w,p in paths}):
            a=advance(o,move(t),k)
            relevant=[(w,p) for w,p in paths if w[0]==k and advance(o,p[0],k)==a]
            if not relevant:continue
            assert all(p[1]==relevant[0][1][1] for w,p in relevant)
            b=trial(a,[])
            label=dict(id=i,reveal=k,public=a,pick=move(b),decision=b['decision'],layer=b['LAYER'][0],
                       events=[w for w,p in relevant],witness=relevant[0][1][1])
            label['same']=all(advance(a,move(b),w[1])==advance(a,p[1],w[1]) for w,p in relevant)
            print(i,k,label['same'],label['events'],flush=True)
            if not label['same']:
                for w,p in relevant:
                    z=advance(a,move(b),w[1])
                    checks.append(ask(f'{i}-{w}',z['board_bottom_up'],z['hold'],z['current_and_next_five']))
            results.append(label)
            (dev/'second.json').write_text(json.dumps(results,separators=(',',':'))+'\n')
    with (dev/'second-in.jsonl').open('w') as f:
        for x in checks: print(json.dumps(x),file=f)
    if checks:subprocess.run([bin,'--eval-jsonl',dev/'second-in.jsonl',dev/'second-out.jsonl','10000'],check=True)

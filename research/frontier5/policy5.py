"""One schedule-preserving substitution. Public arguments only."""
from options import *
TREE=(Path(__file__).resolve().parent/'dev/tree.txt').read_text()

def select(opts):
    (old,base,l,u),*alts=opts
    if not l:return
    # Even an optimistic view of Wide must be contained in the constructive
    # schedules of the alternative. Demand a separate gain at lock five.
    candidates=[(m,f,a,b) for m,f,a,b in alts if a and f[0]<=base[0] and subset(u,a)
                and C[envelope(a)][4]>C[envelope(u)][4]]
    if not candidates:return
    m,f,a,b=min(candidates,key=lambda v:(-C[envelope(v[2])][4],-v[2].bit_count(),v[1],v[0]))
    return dict(old=old,move=m,base=base,score=f,saved=base[0]-f[0],before=[l,u],after=[a,b])

def propose(history,build,full=False):
    rows=[dict(observation=o,decision=d) for o,d in history]
    groups=[]
    for o,d,opts in menus(rows,build,full):
        if not full:
            opts=[z for z in opts if z[3][0]<=opts[0][3][0]]
        if len(opts)>1:groups.append((o,d,opts))
    for o,dig,opts in annotate(groups,build,TREE,full):
        chosen=select(opts)
        if not chosen:continue
        t=o['locked']
        assert history[t][0]==o
        (steps,g,held),=check([(o,'',[chosen['move']])])
        assert steps[0]['piece']==history[t][1]['piece'] and steps[0]['digs']==dig
        chosen.update(t=t,dig=dig,keys=steps[0]['keys'])
        return json.loads(json.dumps(chosen))

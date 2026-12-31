"""Separate shape generator and replay simulator for the detailed examples."""
from pathlib import Path
from collections import Counter
import sys,json
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'row_frontier'))
from surface import placements
sys.path.insert(0,str(here.parent/'last_chance'))
from physical import TYPES,landings
from verify import advance


def holes(o):
    h=[(m^1023).bit_length()-1 for m in reversed(o['rows'][:o['garbage_rows']])]
    while len(h)<o['remaining']:h.append((h[-1]+4)%10)
    return h


def relaxed(o,p):
    q=o['current']+''.join(o['next'])+p
    h=holes(o)
    successes=Counter()
    depths=Counter()
    def visit(a,t,d,r,first):
        if first=='pass':depths[d]+=1
        if d==6:
            successes[first]+=1
            return
        cur=q[t]
        for use,left in sorted({(r,cur),(cur,r)}):
            for dig in range(int(t!=d),2):
                for b,id in placements(a,h[d],use,dig):
                    visit(b,t+1,d+dig,left,first or '/'.join(map(str,id)))
    a=o['rows'][o['garbage_rows']:]
    while a and not a[-1]:a.pop()
    visit(tuple(a),0,0,o['hold'],'')
    visit(tuple(a),1,0,q[0] if o['hold']=='O' else o['hold'],'pass')
    return dict(paths=successes,pass_by_digs=[depths[i] for i in range(7)])


def check(c):
    o=c['o']
    q=o['current']+''.join(o['next'])
    h=holes(o)
    g=o['garbage_rows']
    x=o['current'] if o['hold']=='O' else o['hold']
    digs=[cells for cells in landings(tuple(o['rows']),g,x,False) if cells[0][0]==g-1]
    assert digs
    for route in c['routes']:
        state=o
        for j,v in enumerate(route['steps']):
            assert v['piece']==(state['hold'] if v['keys'][0]=='Hold' else state['current'])
            new=advance(state,v['keys'],(q+route['p']+TYPES)[j:],h[o['remaining']-state['remaining']:])
            assert state['remaining']-new['remaining']==v['digs']
            assert v['cap']==[m for m in new['rows'][new['garbage_rows']:] if m]
            state=new
        assert state['remaining']==o['remaining']-6
    return dict(game=c['game'],t=c['t'],immediate=digs,relaxed={p:relaxed(o,p) for p in c['pool']})

if __name__=='__main__':
    print(json.dumps([check(c) for c in json.load(open(sys.argv[1]))],indent=2))

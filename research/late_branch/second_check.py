"""Check both game traces, including the first Hold, with another movement engine."""
from pathlib import Path
from collections import Counter
import json,gzip,sys
sys.path.insert(0,'../exit_cost')
from check import Game,sim,ids

def replay(trace,remaining,q,h):
    for t,(o,inputs) in enumerate(trace):
        assert o['locked']==t and 1<=len(inputs)<=40 and inputs[-1]=='HD'
        g=o['garbage_rows']
        assert g<=o['remaining']
        for i,p in enumerate([o['current']]+o['next'],t+int(bool(o['hold']))):
            assert q.setdefault(i,p)==p
        for j,v in enumerate(reversed(o['rows'][:g]),100-o['remaining']):
            assert h.setdefault(j,v)==v and v.bit_count()==9
        hold=o['hold']
        player=Game(o)
        player.start(o['current'])
        used=int(inputs[0]=='Hold')
        if used:
            p=hold or o['next'][0]
            hold=o['current']
            player.start(p)
        assert player.active_y==sim.PIECE_DEFS[player.active_piece_id]['spawn'][1]
        for key in inputs[used:]:
            if key in ('SD','HD'):
                player.update_ghost_piece()
                player.active_y,player.active_x=player.ghost_y,player.ghost_x
            elif key in ('Left','Right'):
                assert player.move_current_block(1 if key=='Right' else -1)
            else:assert player.rotate_current_block(dict(CCW=-1,CW=1,Rot180=2)[key])
        rows=list(o['rows'])
        for r,bits in enumerate(sim.PIECE_DEFS[player.active_piece_id]['blocks'][player.active_rot]):
            for j,c in enumerate(bits):
                if c:
                    y,x=19-r-player.active_y,j+player.active_x
                    assert 0<=y<20 and 0<=x<10 and not rows[y]>>x&1
                    rows[y]|=1<<x
        dig=rows[:g].count(1023)
        assert dig<=1
        left=o['remaining']-dig
        if t+1==len(trace):
            assert left==remaining
            continue
        nxt=trace[t+1][0]
        assert nxt['remaining']==left and nxt['hold']==hold
        target=min(left,9 if 1023 not in rows else max(3,g-dig) if dig else g)
        assert target==nxt['garbage_rows']
        added=target-g+dig
        kept=[r for r in rows if r!=1023]+[0]*rows.count(1023)
        assert not any(kept[20-added:])
        assert nxt['rows'][added:]==kept[:20-added]
        assert left
    return len(trace)

def run(n=64):
    stats=Counter()
    for i in range(n):
        *rows,end=map(json.loads,gzip.open(f'blind/{i:02}.jsonl.gz'))
        plans=json.load(gzip.open(f'blind/{i:02}.json.gz'))
        old=[(v['observation'],v['decision']['inputs'])for v in rows]
        q,h={},{}
        stats['wide']+=replay(old,100-end['cleared'],q,h)
        before=len(q),len(h)
        f=plans['first']
        if f:
            alt=plans['fork']
            trace=old[:f['t']]+alt['trace']
            stats['changed']+=replay(trace,alt['remaining'],q,h)
            stats['paired']+=1
            stats['common_pieces']+=min(before[0],len(trace)+6)
            stats['common_holes']+=min(before[1],100-alt['remaining'])
        assert all(len(set(q[j]for j in range(i,min(i+7,len(q)))))==min(7,len(q)-i)for i in range(0,len(q),7))
        assert all(h[i]!=h[i-1]for i in range(1,len(h)))
    return stats
if __name__=='__main__':print(json.dumps(run(*map(int,sys.argv[1:])),indent=2))

"""Check every forced trace one step at a time with the replay reconstructor.
Each lock must be visible and the cap must fit after refill. This inductively
keeps the deadline empty, including before the shifted spawn.
"""
import sys,json,gzip
from pathlib import Path
from panel import ROOT
from second import Game,sim

def audit(src,dst):
    shifts=[]
    locks=0
    for i in range(len(json.loads((src/'draw.json').read_bytes())['seeds'])):
        f=dst/f'{i:02}.json.gz'
        if not f.exists():continue
        for ix,pair in json.loads(gzip.decompress(f.read_bytes())):
            for k,a in enumerate(pair):
                if not a: continue
                trace=a['trace']
                for j,(o,inputs) in enumerate(trace):
                    engine=Game(o)
                    p=o['current']
                    engine.start(p)
                    if engine.active_y!=sim.PIECE_DEFS[engine.active_piece_id]['spawn'][1]:
                        shifts.append([i,ix,k,j])
                    keys=inputs[:]
                    if keys[0]=='Hold':
                        p=o['hold']
                        engine.start(p)
                        keys.pop(0)
                    assert keys[-1]=='HD'
                    for key in keys:
                        if key in ['HD','SD']:
                            engine.update_ghost_piece()
                            engine.active_y=engine.ghost_y
                            engine.active_x=engine.ghost_x
                        elif key in ['Left','Right']:
                            assert engine.move_current_block(1 if key=='Right' else -1)
                        else:
                            assert engine.rotate_current_block(dict(CW=1,CCW=-1,Rot180=2)[key])
                    shape=sim.PIECE_DEFS[engine.active_piece_id]['blocks'][engine.active_rot]
                    rows=o['rows'][:]
                    for y,row in enumerate(shape):
                        for x,v in enumerate(row):
                            if v:
                                r,c=19-y-engine.active_y,x+engine.active_x
                                assert 0<=r<20 and 0<=c<10 and not rows[r]>>c&1
                                rows[r]|=1<<c
                    g=o['garbage_rows']
                    digs=rows[:g].count(1023)
                    new=o['remaining']-digs
                    g-=digs
                    target=min(new,9 if 1023 not in rows else g+int(digs>0 and g<3))
                    kept=[r for r in rows if r!=1023]+[0]*rows.count(1023)
                    assert not any(kept[20-target+g:])
                    if j+1<len(trace):
                        after=trace[j+1][0]
                        assert new==after['remaining'] and target==after['garbage_rows']
                        assert kept[:20-target+g]==after['rows'][target-g:]
                    else:assert new==a['remaining']
                    locks+=1
    return dict(second_locks=locks,shifts=shifts)

if __name__=='__main__':print(audit(*map(Path,sys.argv[1:])))

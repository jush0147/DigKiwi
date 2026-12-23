"""What do the boards of a player look like? covered.py LOG..   logs of exit_value log"""
import sys, numpy as np
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')])
for n in sys.argv[1:]:
    r=np.fromfile(f'{n}',R)
    cap=r['cap']; full=cap.copy()
    for k in (10,20,40): full|=full>>np.uint64(k)
    cells=(cap[:,None]>>np.arange(60,dtype='u8')&np.uint64(1)).sum(1); hid=((full&~cap)[:,None]>>np.arange(60,dtype='u8')&np.uint64(1)).sum(1)
    h=(full[:,None]>>np.arange(60,dtype='u8')&np.uint64(1)).reshape(-1,6,10).sum(1)
    print(f'{n} boards {len(r)}  blocks {cells.mean():.2f}  covered empty cells {hid.mean():.3f}  boards with any {np.mean(hid>0):.3f}  highest column {h.max(1).mean():.2f}')

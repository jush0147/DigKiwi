"""coef.py T FILE..    The numbers of `Slowly::LUCKY` for a tilt of T, from the futures of step nine, as `price_race.py` learns them."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, price_race as p
P=p.learn(np.arange(len(p.R)),1,1)
for b,g,W,N in P: print('        ['+', '.join(f'{v:.4f}' for v in (b[0,0],b[1,0],b[0,1],b[1,1],b[0,2],b[1,2],g[0],g[1],W[0,0],W[1,1],W[0,1],N[0,0],N[1,1],N[0,1]))+'],')

"""Gap in rows of the lock CCW to the lock 180 (positive: 180 is cheaper), by number of locks played on, and the mean of exp(-T c) by future after the last."""
import sys, numpy as np
for f in sys.argv[1:]:
    for l in open(f):
        p=l.rstrip('\n').split('\t'); d=dict(x.split('=') for x in p[2:]); n=len(d[[k for k in d if k.startswith('e')][0]].split(','))
        k=[x[1:].rsplit('@',1)[0] for x in d if x.startswith('f')][0]
        print('U='+p[1], n,'futures;', '  '.join(f"@{i}: {float(d[f'f{k}@{i}'].split(',')[1])-float(d[f'f{k}@{i}'].split(',')[0]):+.2f}±{float(d[f's{k}@{i}'].split(',')[1])/n**.5:.2f}" for i in (0,2,4,6,8,10,12)))
        a,b=[np.array(d[f'e{k}@{i}'].split(','),float) for i in (0,1)]
        print('   spread of the cost by future: 180 %.2f, CCW %.2f; share of futures where 180 is cheaper %.2f; cheapest tenth %.2f and %.2f'%(a.std(),b.std(),(a<b).mean(),np.sort(a)[:n//10].mean(),np.sort(b)[:n//10].mean()))

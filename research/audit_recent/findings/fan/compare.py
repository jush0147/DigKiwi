"""fan 10 minus the published fan 3 (small+big judge, width 180): python3 compare.py"""
import csv, numpy as np
new={r[0]:float(r[2]) for r in csv.reader(open('fan10.csv'))}; old={r[3]:float(r[5]) for r in csv.reader(open('fan3.csv'))}
d=np.array([new[s]-old[s] for s in new]); h=2.3646*d.std(ddof=1)/len(d)**.5
print(d.round(2),f'mean {d.mean():.3f} [{d.mean()-h:.3f}, {d.mean()+h:.3f}], fan 10 mean {np.mean(list(new.values())):.2f}, fan 3 mean {np.mean([old[s] for s in new]):.2f}')

"""Astra 2 #205. A single foot over the well can be supported above."""
from public10 import *
def run(build):
    # Newly revealed source tail is irrelevant here. Complete a legal bag.
    o=dict(locked=7,hold='I',current='S',next=list('ZOJTL'),remaining=80,
           garbage_rows=7,rows=[1022,1021,1019,1015,1007,991,767,767,639,16]+[0]*10)
    d=dict(piece='S',rotation=1,column=7,row=7)
    for flags in ([],['full']):
        raw=solve(build,[(o,d)],flags)
        line,=[l for l in raw.splitlines() if l.startswith('1 ')]
        a,m,grade,lo,hi,g,*cap=line.split()
        assert m=='3,1,7,0' and grade=='2' and cap==['144'],line
    (steps,g,h),=check([(o,'',[m])])
    assert steps[0]['cap']==[144] and g==7 and steps[0]['digs']==0
    print('S supported above the hole',steps[0])
if __name__=='__main__':run(Path(sys.argv[1]))

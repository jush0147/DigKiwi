"""Discovery only. The selected example is re-enumerated from the opening in native.py."""
import subprocess
from safety import *

def sample():
    for i in range(5):
        for j in range(1,10):
            if i==j:continue
            for n in (1,4,2):
                b=[1<<i|1<<j]+[1<<i]*(n-1)
                for h in range(1,9):
                    if h in (i,j):continue
                    for w in ('OJLZ','OJLS','OLJZ','OLJS','OJLT','OLJT','OIJL','OJTL','OJTZ','OZTL','OSJL','OILJ','IJLZ','IJLT','IJLS'):
                        yield (b,h,w,'OIT')

def main():
    data=list(sample())
    assert len(data)==11700
    if 'all' not in sys.argv:data=data[:78]
    with open('target/scan-input','w')as f:
        for v in data:print(json.dumps(v),file=f)
    with open('target/scan-input')as f:
        process=subprocess.Popen(['target/release/refill-safety'],stdin=f,stdout=subprocess.PIPE)
        for row in map(json.loads,process.stdout):
            for key,d in jobs([row]):
                t=Tree(d)
                pre=next(iter(d))[0][:2]
                active={p[-1]for p in t.reset if p[:-1]==pre}
                if not active:continue
                tab=tables(t,pre,None)
                _,rest=exchanges(tab,active)
                if not rest:continue
                st=Counter()
                if local(t,pre,None,active,st)==2:
                    j=key[1]
                    print(j,key[3],*data[j][:3],flush=True)
        assert not process.wait()
if __name__=='__main__':main()

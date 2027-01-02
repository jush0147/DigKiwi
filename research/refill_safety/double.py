"""Take each distinct reachable opening and z in the discovery file through full moves."""
import subprocess
from safety import *

def unpack(b):
    return [b>>i&1023 for i in range(0,b.bit_length(),10)]

def samples():
    paths=list(map(json.loads,open('target/openings')))
    seen=set()
    for line in open('target/multi'):
        i,w,h,z,*_=line.split()
        key=(int(i),w,h,int(z))
        if key in seen:continue
        seen.add(key)
        path=paths[int(i)]
        req=[0,len(seen),94,path[-1][2],'O'+w[:6],list(map(int,h)),w[-1]]
        yield req,[w[0],'O',unpack(int(z))]

def generate():
    pairs=list(samples())
    data=''.join(json.dumps(req)+'\n' for req,z in pairs)
    for tag,args in [('fast',[]),('slow',['slow'])]:
        r=subprocess.run(['../sixth_preview/target/release/sixth-preview',*args],input=data,text=True,check=True,capture_output=True)
        with open('target/double-'+tag,'w') as f:
            for row,(req,z) in zip(map(json.loads,r.stdout.splitlines()),pairs,strict=True):
                j,=[j for j,v in enumerate(row[3])if v[:3]==z]
                assert row[1]==req[1] and not row[4]['upper']
                row[0]=j
                row[3]=[row[3][j]]
                print(json.dumps(row,separators=(',',':')),file=f)

def rows():
    for a,b in zip(map(json.loads,open('target/double-fast')),map(json.loads,open('target/double-slow')),strict=True):
        assert a[:4]==b[:4] and a[3][0][-1]
        yield a
if __name__=='__main__':
    if 'deep' in sys.argv:generate()
    sweep('double',rows(),[1,2,3])

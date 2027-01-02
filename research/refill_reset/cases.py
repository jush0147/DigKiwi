"""From a blank opening to G=3 after six digs. Both bags are specified completely."""
from pathlib import Path
import sys,json,subprocess
sys.path[:0]=['../refill_stream']
from stream import jobs, Tree, union, bits, maximal, mass, sizes

CASES={
    # First bag (initial O is held), holes 1..9, caps after locks 1..6, second bag, focal z.
    'turn':('OIJSLTZ','062384727',[[1,1,1],[113,1,1],[119,3,1],[127,15,1],[15,1],[63,33]],'SOJTZIL',24),
    'delay':('OILTJZS','018642375',[[1,1,1],[15,1,1],[911,1,1],[975,193,1],[225,1],[231,3]],'ZOTJLSI',24),
    'three':('OISLTZJ','023754931',[[1,1,1],[7,3,1],[15,15,1],[399,143,1],[495,207,1],[511,255,1]],'LOJTZIS',38),
    'seam':('OIJLSTZ','012683279',[[1,1,1],[3,7,1],[31,7,1],[127,39,1],[39,1],[63,17]],'ITJSLZO',16)
}
def worlds(tag):
    last=int(CASES[tag][1][-1])
    return [10*x+y for x in range(10)if x!=last for y in range(10)if x!=y]

def request(tag):
    a,h,board,b,j=CASES[tag]
    assert sorted(a)==sorted(b)==list('IJLOSTZ') and a[0]=='O'
    assert len(h)==9 and all(i!=j for i,j in zip(h,h[1:]))
    return [0,0,94,board[-1],a[0]+b[:6],list(map(int,h[6:])),b[6]]

def save(name,rows):
    with open('target/'+name,'w') as f:
        for row in rows:print(json.dumps(row,separators=(',',':')),file=f)

def read(name):
    with open('target/'+name)as f:yield from map(json.loads,f)

def run(exe,rows,extra=()):
    data=''.join(json.dumps(r)+'\n'for r in rows)
    p=subprocess.run([exe,*extra],input=data,capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stderr[-800:])
    return list(map(json.loads,p.stdout.splitlines()))

def primary(deep):
    if deep:
        for name,args in [('fast',()),('serial',('slow',))]:
            save(name,run('../sixth_preview/target/release/sixth-preview',map(request,CASES),args))
    for tag,r,s in zip(CASES,read('fast'),read('serial'),strict=True):
        assert r[:4]==s[:4] and not r[4]['upper'] and not s[4]['upper']
        assert r[2]==request(tag)[-1]
        print(tag,'roots',len(r[3]),'success rows',sum(len(z[3])for z in r[3]),'cells',r[4]['cells'])

if __name__=='__main__':primary(sys.argv[1]=='deep')

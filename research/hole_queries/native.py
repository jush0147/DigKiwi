"""Recover the old game histories, generate and replay the illustrative cases."""
import sys
import subprocess
from concurrent.futures import ThreadPoolExecutor
from views import *

CASES = {
    'memory': (7,159,8,'JOLOIJZ','LST',[6,3,2],16),
    'fork': (61,67,16,'OZSISOI','JLTZ',[2,4,8],60),
    'retain': (3,43,7,'OLSTIJZ','IJLOSTZ',[4,8,6],77),
    'six': (3,43,32,'OLTSJIZ','IJLOSTZ',[4,8,6],77),
}
BIN = SRC.parent / 'target/release'

def worlds(h):
    return [10*x+y for x in range(10) if x!=h[-1] for y in range(10) if y!=x]

def targets():
    rows={(a,k):roots for a,k,u,roots,stat in source('routes')}
    stress={i:r for a,i,u,r,c in source('cases') if i in (607,652)}
    return {tag:(stress[652 if tag=='retain' else 607] if a==3 else rows[a,k])[z]
            for tag,(a,k,z,*_) in CASES.items()}

def save(name,rows):
    with open('target/'+name,'w') as f:
        for row in rows:
            print(json.dumps(row,separators=(',',':')),file=f)

def read(name):
    with open('target/'+name) as f:
        yield from map(json.loads,f)

def run(binary,inp,out):
    with open('target/'+inp,'rb') as src,open('target/'+out,'wb') as dst:
        subprocess.run([BIN/binary],stdin=src,stdout=dst,check=True)

def generate():
    sys.path[:0]=['../sixth_preview','../one_pause']
    from examples import opening
    starts=[]
    def one(tag):
        run('witness',tag+'.in',tag+'.out')
    for tag,z in targets().items():
        a,k,idx,w,us,h,left=CASES[tag]
        steps,pieces,holes,board=opening(a,k,False)
        if tag in ('six','retain'):
            assert pieces[-7:]=='OTJSZIL' and w[0]=='O' and steps[-1][3]
            pieces=pieces[:-7]+w
        assert holes[-3:]==h and len(holes)==103-left and pieces[-6:]==w[1:]
        n=len(pieces)%7
        assert ''.join(sorted(set('IJLOSTZ')-set(pieces[len(pieces)-n:])))==us
        p,saved,after,paths=z
        steps.append([3,h[0],p,p!=w[1],board,False,after])
        assert len(after)<=5
        starts.append([tag,steps,pieces,holes,saved+w[2:]])
        save(tag+'.in',([str(xy),steps,saved+w[2:],us,h+list(divmod(xy,10)),left]
                        for xy in worlds(h)))
    save('starts',starts)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(one,CASES))
    save('found',([tag,*row] for tag in CASES for row in read(tag+'.out')))

if __name__=='__main__' and sys.argv[1:] == ['build']:
    generate()

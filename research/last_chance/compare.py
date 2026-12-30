"""Route-for-route and window-for-window comparison on the old evaluation tape."""
from make import panel,poses,LIFE,TYPES
from entries import precursors
from pathlib import Path
from functools import cache
from collections import Counter
import sys,json,csv,hashlib

shapes=dict(poses())

def records(path):
    f=open(path,'rb')
    for line in f:
        head,name=line.split()
        assert head==b'B'
        rows=[]
        for row in f:
            if row.startswith(b'R '):rows.append(row)
            else:
                end,case,*values=row.split()
                assert end==b'E'and case==name
                v=list(map(int,values))
                assert v[2]==1 and v[1]==len(rows)
                yield name.decode(),rows,v
                break
        else:raise AssertionError('truncated')

@cache
def effect(a,h,action):
    p,r,x,y=action
    if y==-1:
        masks=precursors(TYPES[p],r,x,h)
        z=sum(m<<(10*i)for i,m in enumerate(a[:5]))
        if all(z&m for m in masks):return None
    m=shapes[p,r,x]
    b=list(a)+[0]*max(0,len(m)+y-len(a))
    for i,v in enumerate(m):
        if i+y<0:
            assert v==1<<h
        else:
            assert not b[i+y]&v
            b[i+y]|=v
    return tuple(v for v in b if v!=1023)

def excluded(a,h,row):
    w=list(map(int,row[2:].split()))
    i=0
    for j in range(0,len(w),4):
        p=tuple(w[j:j+4])
        a=effect(a,h[i],p)
        if a is None:return True
        i+=p[3]==-1
    assert i==len(h)
    return False

def digest(routes):
    z=hashlib.sha256()
    for r in routes:z.update(r)
    return z.hexdigest()

def compare(where,out):
    counts=Counter()
    lost=[]
    with open(out,'w') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow('case,geo,one_step,gravity,old_visits,band_visits,band_subproblems,reverse_visits,combined_visits,combined_subproblems,geo_sha256,reverse_sha256'.split(','))
        files=[records(where/name)for name in ['old','reg4','reg1','reg2']]
        for case,*rows in zip(panel(),*files,strict=True):
            k,_,a,h,q=case
            assert all(row[0]==k for row in rows)
            (_,geo,v),(_,geo4,g),(_,move,m),(_,move4,b)=rows
            assert geo==geo4 and move==move4
            local=[s for s in geo if not excluded(tuple(a),h,s)]
            assert set(move)<=set(local)
            assert len(set(geo))==len(geo)
            counts['windows']+=1
            for name,ls in zip(['supported','one_step','gravity'],[geo,local,move]):
                counts[name+'_routes']+=len(ls)
                counts[name+'_windows']+=bool(ls)
            if geo and not move:lost.append([k,len(geo),len(local)])
            nums=dict(old=v[0],band=g[0],band_sub=sum(g[6::2]),reverse=m[0],combined=b[0],combined_sub=sum(b[6::2]))
            counts.update(nums)
            writer.writerow([k,len(geo),len(local),len(move),*nums.values(),digest(geo),digest(move)])
    assert counts['windows']==827 and counts['gravity_windows']==147
    return dict(totals=counts,lost=lost)

if __name__=='__main__':
    folder=Path(sys.argv[1])
    print(json.dumps(compare(folder,folder/'windows.csv'),indent=2))

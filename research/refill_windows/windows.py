"""Identify distinct full nine-row windows in previously released games."""
import csv,gzip,json,lzma,sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,'../nine_seams')
from extract import games

def archival():
    for name,file in games():
        _,*rows,end=map(json.loads,gzip.open(file))
        assert end['status']=='finish'
        out=[]
        for s in rows:
            g=s['g']
            out.append((100-s['remaining'],g,''.join(str((1023^x).bit_length()-1)
                         for x in reversed(s['rows'][:g])),sum(x.bit_count() for x in s['rows'][g:])))
        yield (name[-1] if name!='159' else 'Flux'),name,out

def ff():
    # Use FF only, all 4096 games. Decode previously stored commands, not hidden futures.
    for line in lzma.open('../overlap/trial.xz','rt'):
        if line.startswith('S '):
            _,seed,pieces,holes=line.split()
            states=[]
        if line.startswith('D '):
            _,i,d,g,held,a,b,n,p,t,*_=line.split()
            d,g,a=int(d),int(g),int(a)
            assert len(states)==int(i)
            states.append((d,g,holes[d:d+g],int(b,16).bit_count(),held,pieces[a:a+6],b,p,t))
        if line.startswith('A FF '):
            yield 'FF',seed,[states[int(i)] for i in line.split()[4:]]

def gather(group,name,rows):
    prev=t0=0
    init=rows[0][2]
    assert rows[0][:2]==(0,9)
    for t,(u,v) in enumerate(zip(rows,rows[1:]),1):
        d,g,holes,m=u[:4]
        after,G,H,M=v[:4]
        dig=after-d
        assert dig in (0,1)
        lines,r=divmod(m+4-dig-M,10)
        assert not r and lines>=0
        new=G-g+dig
        assert holes[dig:]==H[:g-dig]
        want=9-g if not lines+dig else int(dig==1 and g==3)
        assert new==min(want,100-d-g)
        if new==0 or G!=9:continue
        assert not lines+dig and 3<=g<=8
        j=d-prev
        old=max(0,9-j)
        assert j>=1 and g==max(9-j,3) and init[9-old:]==H[:old]
        assert new==min(j,6)
        yield [group,name,t,t-t0,d,j,old,g,new,m,M],u,v
        init=H
        prev,t0=d,t

def run():
    result={}
    with open('target/windows.csv','w') as out,open('target/pairs','w') as pairs:
        w=csv.writer(out,lineterminator='\n')
        w.writerow('source game t span d advanced shared before added cells0 cells1'.split())
        for sources in (archival(),ff()):
            for group,name,rows in sources:
                z=result.setdefault(group,dict(games=0,events=0,already=0,avg_shared=0,counts=Counter()))
                z['games']+=1
                z['already']+=sum(a[1]==b[1]==9 and a[0]==b[0] and b[3]==a[3]+4 for a,b in zip(rows,rows[1:]))
                for fields,u,v in gather(group,name,rows):
                    w.writerow(fields)
                    z['events']+=1
                    z['avg_shared']+=fields[6]
                    z['counts'][fields[5]]+=1
                    if group=='FF':
                        print(name,fields[2],fields[6],u[2],*u[4:],v[2],*v[4:],file=pairs)
    for z in result.values():
        z['avg_shared']/=z['events']
        z['counts']=dict(sorted(z['counts'].items()))
    print(json.dumps(result,indent=2))

if __name__=='__main__':run()

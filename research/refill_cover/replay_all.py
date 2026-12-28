"""Start empty. Materialize actual instructions only after selecting each policy."""
from analyze import each, routes, rows, pack
from audit import invoke
from collections import defaultdict
import sys,json,lzma
sys.path.insert(0,'../multi_return')
from replay import run,pad,event

def first():
    # Recover all intermediate boards for the same paths as source.py.
    import source
    pre=source.beginnings()
    ways=defaultdict(list)
    with lzma.open('../dig_languages/evidence/table.xz','rt') as f:
        for line in f:
            u,b,j,*z=map(int,line.split())
            for x,v,r in zip(z[::3],z[1::3],z[2::3],strict=True):
                if r:ways[u,b,source.P[j],str(x)].append(v)
    origins={}
    for s in open('target/places'):
        v,m,b=map(int,s.split())
        origins[b]=(v,m)
    out={}
    for b,a,_,_ in each():
        v,m=origins[b]
        h=next(x for x in range(10) if m>>x&1 and x!=int(a[0]))
        w,g=pre[v,h]
        frontier={0:()}
        u=0
        for p,x in zip(w,g,strict=True):
            frontier={t:path+((p,t),) for s,path in frontier.items() for t in ways[u,s,p,x]}
            u|=1<<source.P.index(p)
        out[b,a]=('O'+w,g+a,frontier[v]+(('O',b),))
    return out

def policy(b,a,w,bit):
    r=routes(b,a,w)
    if (b,a,w)==(7679,'947','LSTJIOZ'):
        order=[next(z for z in r if z[-1][1]==1<<i) for i in (3,4,6)]
    else:
        order=sorted(r,key=lambda z:(-len(r[z]),z))
    valid=sorted(set().union(*r.values()))
    assert len(valid)==81
    for s in valid:
        if (b,a,w)==(7679,'947','LSTJIOZ'):
            if bit:
                v=(394175 if s[0]=='6' else 64) if s[1] in '34' else (16 if s[0]=='3' else 8)
                path=next(z for z in r if z[-1][1]==v)
            else:path=next(z for z in order if str(z[-1][1].bit_length()-1) not in s)
        else:
            path=next(z for z in order if s in r[z])
        yield s,path+r[path][s]

def make(bit):
    pre=first()
    for b,a,w,_ in each():
        if bit and (b,a,w)!=(7679,'947','LSTJIOZ'):continue
        bag,h9,start=pre[b,a]
        for s,tail in policy(b,a,w,bit):
            path=start+tail
            before=0
            hold=w[0]
            cmds=[]
            holes=h9+s
            for i,(p,v) in enumerate(path):
                if i<7:
                    use=i==0 or i==6
                else:
                    c=w[i-6]
                    use=hold==p
                    if use:hold=c
                    else:assert c==p
                x=int(holes[i-int(i>=7)])
                g=9-i if i<7 else 16-i
                cmds.append((before,g,p,x,v,use))
                before=v
            yield f'{b}.{a}.{w}.{s}',bag+w,holes,cmds

def play(bit):
    suffix='-bit' if bit else ''
    raw=list(make(bit))
    groups=defaultdict(set)
    for tag,bag,holes,cmds in raw:
        for b,g,p,x,_,_ in cmds:groups[x].add((b,g,p))
    keys={}
    for x,items in sorted(groups.items()):
        queries=sorted(items)
        for (b,g,p),table in zip(queries,invoke('witness',[[rows(b),g,p] for b,g,p in queries],
                                                'witness',str(x)),strict=True):
            for d,z,k,_ in table:
                if d==(p!='O'):
                    keys[b,g,p,x,pack(z)]=k
    peak=count=0
    common={}
    with open('target/replays'+suffix,'w') as out,open('target/demo'+suffix,'w') as demo:
        for i in range(0,len(raw),256):
            items=[]
            for tag,word,h,cmds in raw[i:i+256]:
                seq=[('H' if use else '')+keys[b,g,p,x,v] for b,g,p,x,v,use in cmds]
                t=tag.rsplit('.',1)[0]
                assert common.setdefault(t,seq[:7])==seq[:7]
                pieces,holes=pad(word,h)
                item=dict(tag=tag,pieces=pieces,garbage=holes,keys=seq)
                items.append(item)
                print(json.dumps(item,separators=(',',':')),file=out)
                if t=='7679.947.LSTJIOZ':
                    print(h,word,*seq,cmds[9][4],file=demo)
            checks=run(items)
            for tag,word,h,cmds in raw[i:i+256]:
                path=checks[tag]
                assert len(path)==13 and path[-1][:2]==[11,4]
                assert ''.join(map(event,path[:-1]))=='DDDDDDZDDDDD'
                assert path[7][3:6]==[word[7],word[8],list(word[9:14])]
                for (b,g,p,x,v,use),r,z in zip(cmds,path[:-1],path[1:],strict=True):
                    assert (pack(r[2]),r[1],r[6],pack(z[2]))==(b,g,p,v)
                    peak=max(peak,g+r[9])
                count+=1
    print('interfaces',len(common),'complete replays',count,'locks',12*count,'max height before clears',peak)
    print('scalar movement queries',sum(map(len,groups.values())))

if __name__=='__main__':
    play(False)
    play(True)

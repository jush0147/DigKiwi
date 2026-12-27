"""One proposed lock. Match per-row populations, burial and observable resources."""
from roots3 import *
from collections import Counter

def cost(c):
    seen=0;n=0
    for x in reversed(c):
        n+=(seen&~x).bit_count()
        seen|=x
    return n

def read(b,rows,which='same'):
    jobs=[];obs=[]
    for r in rows:
        o,d=r['observation'],r['decision']
        if not(6<=o['locked'] and o['hold'] and o['remaining']>=25 and d['action']=='play'):continue
        h,q,u,g,n,*c=job(o)
        dig=int(d['row']==g-1)
        if g<5+dig:continue
        p=PIECES.index(d['piece'])
        jobs.append((h[0],u,q[0],g,n,*c,p,d['rotation'],d['column'],d['row']-g))
        carry=u if d['piece']==q[0] else q[0]
        mask=sum(1<<PIECES.index(p) for p in pool(o))
        obs.append((o,h[dig:dig+5],q[1:],carry,mask,dig))
    raw=subprocess.check_output([b/'single','full'],input=encode([*rules(),*jobs]),text=True)
    blocks=raw.split('@ 1\n')
    assert not blocks.pop()
    for info,blk in zip(obs,blocks,strict=True):
        o,h,q,u,mask,dig=info
        opts=[]
        for line in blk.splitlines():
            k,m,g,*c=line.split()
            c=list(map(int,c))
            opts.append(dict(original=int(k),m=m,g=int(g),cap=c,cost=cost(c)))
        a,=[z for z in opts if z['original']]
        def ok(x):
            if a['g']!=x['g'] or x['cap']==a['cap']:return False
            def shape(z):return [v.bit_count()for v in z['cap']]
            if which=='area':return sum(shape(a))==sum(shape(x)) and x['cost']<=a['cost']
            return shape(a)==shape(x) and (which=='any' or x['cost']==a['cost'])
        alt=[v for v in opts if ok(v)]
        if alt:yield dict(t=o['locked'],h=h,q=q,held=u,mask=mask,dig=dig,opts=[a,*alt])

def submit(b,menus,flags=()):
    def request(z,a):
        return (z['h'],z['q'],z['held'],z['mask'],a['g'],len(a['cap']),*a['cap'])
    raw=subprocess.check_output([b/'finish',*flags],input=encode([*rules(),*[request(z,a)for z in menus for a in z['opts']]]),text=True)
    it=iter(raw.splitlines())
    for z in menus:
        for a in z['opts']:
            a['paths']={};a['exact']={}
            a['mask']=0
            for line in it:
                tag,*v=line.split()
                if tag=='@':
                    a['nodes'],a['us']=map(int,v)
                    break
                if tag=='P':
                    k,m,*moves=v
                    key=' '.join([k,*moves])
                    assert key not in a['exact']
                    a['exact'][key]=int(m)
                elif tag=='T':
                    a.setdefault('witness',{}).setdefault(key,{})[v[0]]=v[1:]
                elif tag=='C':
                    k,m,*plan=v
                    a['paths'][k]=dict(mask=int(m),path=plan)
                    a['mask']|=int(m)
                else:
                    assert tag=='W'
                    word,*moves=v
                    a['paths'][k].setdefault('tail',{})[word]=moves
            assert 'us' in a
    assert next(it,None)is None
    return menus

def panel(b,s,d,n,which):
    def one(i):return submit(b,list(read(b,tape(s,i),which)))
    with ThreadPoolExecutor(4)as ex:groups=list(ex.map(one,range(n)))
    R.write(d,groups)
    total=[m for group in groups for m in group]
    print('menus',len(total))
    ts=[sum(a['us'] for a in z['opts'])for z in total]
    print('cpu us',sum(ts),np.quantile(ts,[.5,.95,.99,1]))
    for k in range(6):
        def can(a,x):
            return [True,bool(a['paths'] and x['paths']),bool(a['paths'].keys() & x['paths'].keys()),
                    bool(a['paths'] and a['paths'].keys()<=x['paths'].keys()),bool(a['paths'] and a['paths'].keys()==x['paths'].keys()),
                    a['mask']>0][k]
        for direction in [1,-1]:
            def gate(z):
                a,*others=z['opts']
                return any(can(a,x) and (x['mask'].bit_count()-a['mask'].bit_count())*direction>0 and not ((a['mask']&~x['mask']) if direction==1 else (x['mask']&~a['mask']))for x in others)
            print(k,direction,sum(any(map(gate,g))for g in groups),sum(map(gate,total)))
if __name__=='__main__':panel(Path(sys.argv[1]),PRE/'blind',Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4])

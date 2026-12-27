"""Match decisions and constructive policies to the exhaustive reference."""
from jobs9 import *
from release import validate,table,PIECES,suffix,pool,csv,json,gzip,subprocess,np,ThreadPoolExecutor
from verify_forks import save
from paired_forks import digs
from statistics import mean
from collections import Counter

def run(b,s,d,truth):
    data=inputs(s,d)
    v=R.read(d/'events.gz')
    before={int(r['i']):r for r in csv.DictReader((truth/'release.csv').open()) if int(r['used'])}
    assert list(data)==list(before)
    cmd=encode([*rules(),*data.values()])
    def query(k,mode='probe'):
        return subprocess.check_output([b/'fast',str(k),'1','1',mode],text=True,input=cmd).splitlines()
    measures=[]
    for k in (0,1,2,3):
        for i,line in zip(data,query(k),strict=True):
            a,n,x,y,u,w,m,h,*c=line.split()
            lo,hi,low,high=map(int,(x,y,u,w))
            r=before[i]
            assert n==r['n'] and lo==int(r['lo1']) and hi==int(r['hi1'])
            assert low<=int(r['lo0'])<=int(r['hi0'])<=high
            if a=='R':assert int(r['lo0'])>int(r['hi1'])
            elif a=='Z':assert int(r['hi0'])==0
            elif a=='K':assert 0<int(r['hi0'])==int(r['lo1'])
            else:assert a=='?'
            keys='tests nodes checks rejected bfs queries excluded visits cache keep_us cpu_us'.split()
            measures.append(dict(i=i,k=k,answer=a,n=int(n),keep_lo=lo,keep_hi=hi,free_lo=low,free_hi=high,
                                 keep_move=m,witness=h,**dict(zip(keys,map(int,c),strict=True))))
    table(d/'probes.csv',measures)
    it=iter(query(2,'policy'))
    builds=[];work=[];routes=[]
    for i,r in before.items():
        t=v[i]['t']
        z=tape(s,i)[t]
        o=z['observation']
        lines=[];wins=set()
        possible=set(suffix(pool(o),3))
        for line in it:
            if line.startswith('@'):break
            path,reserve=line.split(' /')
            tag,k,word,*moves=path.split()
            assert tag=='W' and k=='0' and not reserve and word in possible-wins
            assert 6<=len(moves)<=9 and moves[-1].endswith(',-1')
            wins.add(word)
            lines.append([0,word,moves,[]])
        tag,n,x,y,*counts=line.split()
        assert tag=='@' and int(n)==len(possible) and n==r['n']
        assert int(x)==len(lines) and x==r['lo0'] and y==r['hi0']
        builds.append(dict(i=i,n=int(n),lo=int(x),hi=int(y),**dict(zip(
            'nodes visits checks bfs cpu_us'.split(),map(int,counts),strict=True))))
        routes.append((i,lines))
        work.append((i,o,v[i]['due'],z['decision'],lines))
    assert next(it,None) is None
    table(d/'builds.csv',builds)
    certificates=validate(work)
    R.write(d/'winning.gz',routes)
    R.write(d/'buttons.gz',certificates)
    lookup={(i,word,tuple(moves)):keys for i,word,moves,keys in certificates}
    books={}
    for i,lines in routes:
        book={};seen={}
        for k,word,moves,p in lines:
            keys=lookup[i,word[:len(moves)-6],tuple(moves)]
            for t,(m,a) in enumerate(zip(moves,keys,strict=True)):
                key=str(t)+word[:min(t,3)]
                assert seen.setdefault(key,m)==m and book.setdefault(key,a)==a
        if book:books[str(i)]=book
    R.write(d/'books.gz',books)
    print('eligible, positive, words, replays',len(before),len(books),sum(z['lo'] for z in builds),len(certificates))
    for k in range(4):
        a=[z for z in measures if z['k']==k]
        print('projection',k,np.quantile([r['cpu_us']for r in a],[.5,.95,1]),Counter(z['answer']for z in a))
    return books

def forks(b,s,d,books,audit):
    events=R.read(d/'events.gz')
    seeds=json.loads((s/'draw.json').read_bytes())['seeds']
    (d/'forks').mkdir(exist_ok=True)
    def one(i):
        f=f'{i:02}.json.gz'
        if audit:data=R.read(s/'forks'/f)
        elif str(i) not in books:data=[]
        else:
            t=events[i]['t']
            a=tape(s,i)
            job=dict(seed=seeds[i],o=a[t]['observation'],prefix=[r['decision']['inputs']for r in a[:t]],policy=books[str(i)])
            raw=subprocess.check_output([b/'nine-host'],input=json.dumps(job)+'\n',text=True)
            data=[[t,[json.loads(raw)]]]
        R.write(d/'forks'/f,data)
    with ThreadPoolExecutor(4)as ex:list(ex.map(one,range(len(seeds))))
    save(s,d,['forks'],d/'fork_audit.json')

def count(o):
    return sum(x.bit_count()for x in o['rows'][o['garbage_rows']:])

def scores(s,d):
    events=R.read(d/'events.gz')
    groups={int(z['i']):z['answer']for z in csv.DictReader((d/'probes.csv').open())if z['k']=='2'}
    books=R.read(d/'books.gz')
    rows=[]
    for i,v in enumerate(events):
        *a,end=[json.loads(x)for x in gzip.open(s/f'{i:02}.jsonl.gz')]
        w=dict(trace=[[z['observation'],z['decision']['inputs']]for z in a if z['decision']['action']=='play'],
               status=end['status'],pieces=end['pieces'],remaining=100-end['cleared'])
        z=R.read(d/'forks'/f'{i:02}.json.gz')
        book=books.get(str(i))
        assert bool(z)==bool(book)
        turn=v['t'] if v else None
        if z:
            (t,(arm,)),=z
            assert t==turn and arm['trace'][0][0]==a[t]['observation']
            word=''
            for j,(obs,keys) in enumerate(arm['trace'][:9]):
                if 1<=j<=3:word+=obs['next'][4]
                picked=book.get(str(j)+word)
                if not picked:
                    assert j==arm['used']
                    break
                assert j<arm['used'] and keys==picked
        else:arm=w
        def score(x):return x['pieces']if x['status']=='finish'else 241
        r=dict(i=i,t=turn,answer=groups.get(i,'-'),used=arm.get('used',0),wide=score(w),new=score(arm),
               base_status=w['status'],status=arm['status'],saved=score(w)-score(arm),
               key_delta=sum(len(k) for o,k in arm['trace'])-sum(len(k)for o,k in w['trace'][turn or 0:]) if z else 0)
        if turn is not None:
            w['trace']=w['trace'][turn:]
            root=w['trace'][0][0]
            for j in range(1,25):
                for name,p in [('w',w),('p',arm)]:r[name+str(j)]=digs(root,p,j)
                r['delta'+str(j)]=r['p'+str(j)]-r['w'+str(j)]
            for name,p in [('w',w),('p',arm)]:
                if len(p['trace'])>9:
                    c=count(p['trace'][9][0])
                    used=count(root)+36-r[name+'9']-c
                    assert used>=0 and used%10==0
                    r[name+'cells']=c
                    r[name+'lines']=used//10
        else:
            for j in range(1,25):
                for key in ('p','w','delta'):r[key+str(j)]=0
        for key in ('wcells','wlines','pcells','plines'):r.setdefault(key,'')
        r.update(target_delta=int(r['p9']>=6)-int(r['w9']>=6),sustain=r['delta24']-r['delta9'])
        rows.append(r)
    table(d/'paired.csv',rows)
    return rows

if __name__=='__main__':
    b,d=map(Path,sys.argv[1:3])
    for j,s in enumerate([PREV/'blind',E/'blind']):
        dst=d/f'dev{j}'
        dst.mkdir(parents=True,exist_ok=True)
        R.write(dst/'events.gz',R.read(s/'events.gz'))
        run(b,s,dst,E/'dev' if j==0 else s)

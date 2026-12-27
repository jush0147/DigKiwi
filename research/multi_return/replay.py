"""Check every source observation by actual inputs. Expose only the visible prefix in forks."""
import subprocess,json
from history import games,events,positions
P='IJLOSTZ'
keys=dict(Hold='H',Left='l',Right='r',CW='>',CCW='<',Rot180='2',SD='v',HD='!')
def legal(word,holes):
    assert all(a!=b for a,b in zip(holes,holes[1:]))
    assert word[:2] not in ('SZ','ZS')
    for i in range(0,len(word),7):
        bag=word[i:i+7]
        assert len(set(bag))==len(bag)
def pad(word,holes):
    legal(word,holes)
    if len(word)%7:
        word+=''.join(sorted(set(P)-set(word[-(len(word)%7):])))
    word+=P*3
    while len(holes)<100:holes+=str((int(holes[-1])+1)%10)
    legal(word,holes)
    return word,holes
def prefix(name,num,g,n,tag,extra='',moves=()):
    w=''
    h={}
    cmds=[]
    for t,rec in enumerate(g[:n+1]):
        o=rec['observation']
        q=o['current']+''.join(o['next'])
        count=t+6+int(bool(o['hold']))
        assert count-len(w) in (1,2,6)
        w+=q[-(count-len(w)):]
        assert w[-6:]==q and len(w)==count
        for i,row in enumerate(reversed(o['rows'][:o['garbage_rows']]),100-o['remaining']):
            x=(row^1023).bit_length()-1
            assert row==1023^(1<<x) and h.setdefault(i,str(x))==str(x)
        if t<n:cmds.append(''.join(keys[k] for k in rec['decision']['inputs']))
    holes=''.join(h[i] for i in range(len(h)))
    w,holes=pad(w+extra,holes)
    return dict(tag=tag,keys=cmds+list(moves),pieces=w,garbage=holes)

def run(items):
    z=subprocess.run(['target/release/verify'],input=''.join(json.dumps(a)+'\n' for a in items),
                     text=True,capture_output=True)
    assert z.returncode==0,z.stderr[-600:]
    out={}
    for case,line in zip(items,z.stdout.splitlines(),strict=True):
        tag,path,end=json.loads(line)
        assert case['tag']==tag and len(case['keys'])==len(path)
        out[tag]=path+[end]
    return out

def event(row):return 'D' if row[8] else 'C' if row[7] else 'Z'
def clocks(path,t):
    s=''.join(event(a) for a in path[:t])
    return [(i,9-s[i:].count('D'),2-(t-i-s[i:].count('D')))
            for i,r in enumerate(path[:t]) if r[1]==9 and (not i or path[i-1][1]<9)]
def dump(f,r):print(json.dumps(r,separators=(',',':')),file=f)
def all_games():
    count=locks=peak=0
    with open('target/audit','w') as f:
        for name,num,g in games():
            tag=name+'.'+str(num)
            item=prefix(name,num,g,len(g),tag)
            path=run([item])[tag]
            s=events(g)
            for rec,row,e in zip(g,path[:-1],s,strict=True):
                o=rec['observation']
                d,m,b,h,c,q,p,lines,dug,ht=row
                assert (100-d,m,h,c,q,p)==(o['remaining'],o['garbage_rows'],o['hold'],o['current'],o['next'],rec['decision']['piece'])
                assert b==o['rows'][m:m+9] and event(row)==e
                peak=max(ht,peak)
            assert path[-1][:2]==[100,0]
            assert positions(g,s)==[j for j,row in enumerate(path) if row[1]==9 and (j==0 or path[j-1][1]<9)]
            count+=1
            locks+=len(g)
            dump(f,[tag,len(g),max(a[9] for a in path[:-1]),s])
    print('verified source games',count,'locks',locks,'peak',peak)

def forge():
    roots=list(map(json.loads,open('target/roots')))
    a=roots[225]
    name,i,t=a['id']
    g=next(g for s,j,g in games() if (s,j)==(name,i))
    z=subprocess.check_output(['target/release/missing'],text=True,input=json.dumps(a))
    items=[]
    for cut,ok,word,moves in map(json.loads,z.splitlines()):
        assert ok
        items.append(prefix(name,i,g,t,str(cut),word,moves))
    paths=run(items)
    for item in items:
        tag=item['tag']
        path=paths[tag]
        s=''.join(map(event,path[t:-1]))
        records=clocks(path,t+10)
        print('missing',tag,s,records[-2:],path[-1][:4])
        assert records[-2:]==[(t,1,0),(t+int(tag)+1,1+int(tag),1)]
        assert path[-1][1]==9
    return items,paths

def forks():
    name,num,t='prep_timing',64,154
    g=next(g for src,i,g in games() if (src,i)==(name,num))
    a=json.loads(open('target/roots').readlines()[6801])
    assert a['id']==[name,num,t]
    search=subprocess.run(['target/release/multi-return','trace'],input=json.dumps(a),text=True,capture_output=True,check=True)
    first={}
    for (_,q,d,p),hist in map(json.loads,search.stderr.splitlines()):
        if (p,d) in ((9,5),(4,6)):
            first[q]=[k for u,k in hist]
        if d==6:assert p<5
    assert set(first)==set(P)|{''}
    items=[]
    for q in P:
        for mode in ('original','exchange'):
            for take in ('dig','prepare'):
                tag='.'.join([q,mode,take])
                z=prefix(name,num,g,t,tag,q,first['' if take=='dig' else q])
                assert z['keys'][146:148]==['Hll<!','Hrrr2r!']
                if mode=='exchange':z['keys'][146:148]=['rrr2r!','Hll<!']
                items.append(z)
    out=run(items)
    for q in P:
        for take in ('dig','prepare'):
            x,y=(out['.'.join([q,v,take])] for v in ('original','exchange'))
            assert x[150:]==y[150:]
            assert clocks(x,t)[-2:]==[(148,5,0),(150,6,1)]
            assert clocks(y,t)[-2:]==[(147,4,0),(150,6,1)]
            if q=='I' and take=='prepare':
                for j in range(146,161):
                    print(j,'g',x[j][1],y[j][1],x[j][3:7],y[j][3:7],x[j][2][:4],y[j][2][:4])
            assert ''.join(map(event,x[t:-1]))==('DDDDD' if take=='dig' else 'DDDDZDD') or (take=='prepare' and ''.join(map(event,x[t:-1]))=='DDDDCDD')
        assert out[q+'.original.dig'][158][:6]==out[q+'.original.prepare'][158][:6]
    assert len({tuple(a['keys'][t:t+4]) for a in items})==1
    print('fork common',items[0]['keys'][t:t+4])
    for case in items:
        if 'original' in case['tag']:print(case['tag'],case['keys'][t+4:])
    return items,out
if __name__=='__main__':
    all_games()
    with open('target/replays','w') as f:
        for items,paths in [forge(),forks()]:
            for a in items:dump(f,[a,paths[a['tag']]])

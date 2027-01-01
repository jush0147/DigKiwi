"""Rebuild both trade-offs bottom up from a second landing enumerator."""
from collections import Counter,defaultdict
from game_data import games
from report import supported,intersection
from validate import words,weight,scripts,TYPES
import sys,json,hashlib

def pareto(ps):
    keep=[]
    for p in sorted(ps, reverse=True):
        if not keep or p[1]>keep[-1][1]:
            keep.append(p)
    return keep

def solve(entries,o,peek):
    bag=words(o)
    n=o['garbage_rows']+2
    known={}
    dp=defaultdict(lambda:defaultdict(set))
    for path,show,i,t in entries:
        k=tuple(path)
        assert len(k)==max(show,n-5)
        for j in range(1,len(k)+1):
            assert known.setdefault(k[:j],peek or j>=show)==(peek or j>=show)
        hole=i%10
        mass=weight(hole)
        hist=(bag[i//10],hole)
        assert not dp[k][hist]
        dp[k][hist].add((int(t<=n)*mass,mass))
    first={}
    by_first={}
    for k in sorted(known,key=len,reverse=True):
        parent=k[:-1]
        groups=defaultdict(lambda:[(0,0)])
        for (w,h),row in dp[k].items():
            tag=(w[:len(parent)],h if known.get(parent)else -1)
            groups[tag]=pareto((e+x,l+y)for e,l in groups[tag]for x,y in row)
            if len(k)==1 and not known[k]:
                by_first.setdefault(k[0],{})[w]=pareto(row)
        for tag,options in groups.items():
            dp[parent][tag].update(options)
        if not parent:
            first[k[0]]=groups['',-1]
    return pareto(dp[()]['',-1]),first,by_first

def verify(i,file,js):
    t={14:141,19:56,48:120}[i]
    _,tr,_,rows,_=next(games(ids=[i]))
    o=tr[t]['observation']
    v=next(x for x in rows if x['t']==t)
    raw=json.load(open(file))
    js=json.load(open(js))
    entries=raw['entries']
    assert entries==sorted(js['entries'])
    p,m,details=solve(entries,o,False)
    _,peek,_=solve(entries,o,True)
    assert p==list(map(tuple,v['pairs']))
    assert m=={k:list(map(tuple,pts))for k,_,pts in v['moves']}
    assert peek=={k:[(e,l)]for k,e,l in v['earlyR']}
    check=Counter()
    out=[]
    tie=intersection(p[0],p[-1])
    for plan,(e,l) in zip(js['plans'],p,strict=True):
        assert (plan['e'],plan['l'])==(e,l)
        win=scripts(o,plan,[e,l],check)
        k,={path[0]for _,path in plan['worlds']}
        assert (e,l)in m[k]
        out.append(dict(e=e,l=l,key=k,letter=TYPES[k>>12],rotation=(k>>9)&3,
                        x=(k>>5)&15,y=(k&31)-1,buttons=plan['program']['0//?'],
                        atTie=str(((1-tie)*e+tie*l)/v['unit']),
                        early=sorted(j for j,path in plan['worlds']if len(path)<=v['g']+2),
                        late=sorted(win)))
    summary=dict(i=i,observation=o,unit=v['unit'],words=words(o),outer=raw['stats'],
                 entries=len(entries),entryDigest=hashlib.sha256(json.dumps(entries,separators=(',',':')).encode()).hexdigest(),
                 replay=check,moves=v['moves'],afterLockOne=v['earlyR'],byFirstLetter=details,
                 supported=supported(p),tie=str(tie),points=out)
    print(json.dumps(summary,indent=2,sort_keys=True))
if __name__=='__main__':verify(int(sys.argv[1]),*sys.argv[2:])

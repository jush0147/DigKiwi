"""Optimize again from path prefixes. Reconstruct one causal policy on selected roots."""
from collections import defaultdict,Counter
from itertools import product
from pathlib import Path
import csv, json, subprocess, sys
P='IJLOSTZ'
cases=[76,236,418,688,1312,1574,1734,1838]
def mass(x):return 1 if x in [0,9] else 2
def transcripts(a):
    def extend(s,bag):
        if len(s)==len(a['holes'])-2:yield s
        else:
            if not bag:bag=set(P)
            for p in sorted(bag):yield from extend(s+p,bag-{p})
    for x in range(10):
        if x!=int(a['holes'][-1]):
            for tail in extend('',set(a['q'])):yield (x,tail)
def solve(i,a,expected):
    p=subprocess.run('target/release/double-return lazy 2 trace'.split(),input=json.dumps(a)+'\n',
                     text=True,capture_output=True,check=True)
    # (x,q) -> b -> r -> c -> s -> path
    tree=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(dict))))
    scenarios=set(transcripts(a))
    for row in p.stderr.splitlines():
        (j,k,x,*draws),path=json.loads(row)
        head=''.join(P[y] for y in draws if y<7)
        b,c=map(tuple,path[:2])
        for y,t in scenarios:
            if x==y and t.startswith(head):tree[x,t[0]][b][t[1:2]][c][t[2:]]=(j,k,path)
    def opt(options):return max(options,key=len,default={})
    cert={}
    for (x,q),bs in tree.items():
        choices=[]
        for b,rs in bs.items():
            group={}
            for r,cs in rs.items():
                for s,path in opt(cs.values()).items():group[x,q+r+s]=path
            choices.append(group)
        cert.update(opt(choices))
    assert int(expected['den'])==sum(mass(x) for x,t in scenarios)
    assert int(expected['all'])==sum(mass(x) for x,t in cert)
    for (x,t),(j,k,path) in sorted(cert.items()):
        print(json.dumps(dict(a,idx=i,x=x,tail=t,flags=[j,k],path=path),separators=(',',':')))
def verify():
    seen={}
    cnt=Counter()
    lines=Counter()
    for l in open('target/replay'):
        i,x,tail,steps=json.loads(l)
        for j,row in enumerate(steps):
            obs=(i,j,x,tail[:j]) if j else (i,)
            assert seen.setdefault(obs,row)==row
        cnt[i]+=1
        lines[i]+=len(steps)
        if (i,x,tail) in [(76,2,'TZJ'),(236,0,'I'),(418,0,'J'),(688,0,'LIJ')]:
            print(i,x,tail)
            for s in steps:print(*s)
    print(dict(cnt),sum(cnt.values()),sum(lines.values()))
if __name__=='__main__':
    if sys.argv[1]=='solve':
        data=list(csv.DictReader(open('points.csv')))
        a=list(map(json.loads,open('target/roots')))
        for i in cases:solve(i,a[i],data[i])
    else:verify()

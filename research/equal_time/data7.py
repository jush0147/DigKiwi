from pathlib import Path
from collections import Counter,defaultdict
import sys,subprocess,json,gzip,csv
from dataclasses import dataclass
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OLD=ROOT/'eighth'
sys.path.insert(1,str(OLD))
from execute import check,PIECES,rules,encode,End,digs,table,dump,conditions
from press import query

def cases():
    available={}
    for f in sorted((OLD/'results/press').glob('*.json.gz')):
        for ix,pair in json.loads(gzip.decompress(f.read_bytes())):
            for k,g in enumerate(pair):
                if g:available[int(f.name[:2]),ix]=(k,g)
    for row in csv.DictReader((OLD/'results/press.csv').open()):
        if not int(row['possible']):continue
        i,ix,t,u=map(lambda name:int(row[name]),('i','draw','press_t7','press_t8'))
        arm,g=available.pop((i,ix))
        assert (digs(g,t),digs(g,u-1),digs(g,u))==(7,7,8)
        yield (i,ix),t,u,arm,g
    assert not available

def packet(o,k):
    g=o['garbage_rows']
    assert g>=3 and o['hold'] and o['remaining']>=9
    hs=[(1023^r).bit_length()-1 for r in o['rows'][:g][::-1]]
    assert all(r.bit_count()==9 for r in o['rows'][:g])
    rows=o['rows'][g:]
    while rows and not rows[-1]:rows.pop()
    q=o['current']+''.join(o['next'])
    assert 1<=k<=len(q)==6
    return (hs[0],o['hold'],q[:k],g,len(rows),*rows)

def requests():
    result=[]
    for k,t,u,arm,g in cases():
        o=g['trace'][t][0]
        result.append(packet(o,u-t))
    return encode([*rules(),*result])

def parse(lines):
    rows=[]
    for line in lines:
        if line.startswith('@'):
            ends=[]
            rows.append((int(line.split()[1]),ends))
            continue
        left,right=line.split('|')
        held,g,count,*moves=left.split()
        e=End(len(moves),held,int(g),tuple(map(int,right.split())),2,tuple(moves),())
        ends.append((e,int(count)))
    for count,ends in rows:
        assert 0<count==len(ends)
        yield ends

def match(e,o):
    return (e.held,e.g)==(o['hold'],o['garbage_rows']) and list(e.rows)+[0]*(20-e.g-len(e.rows))==o['rows'][e.g:]

def groups(lines):
    for case,ends in zip(cases(),parse(lines),strict=True):
        key,t,u,arm,game=case
        o=game['trace'][t][0]
        actual=game['trace'][u][0]
        j,=[a for a,(e,n) in enumerate(ends) if match(e,actual)]
        yield case,o,ends,j

if __name__=='__main__':
    if len(sys.argv)==1:print(requests(),end='')
    else:
        result=[]
        for case,o,ends,j in groups(open(sys.argv[1])):
            a=ends[j][0]
            same=[e for e,_ in ends if (e.g,e.held)==(a.g,a.held)]
            area=lambda e:sum(r.bit_count() for r in e.rows)
            result.append((a.t,len(ends),len(same),sum(area(e)==area(a) for e in same),sum(n for e,n in ends)))
        for r in zip(*result):print(len(r),sum(r),max(r),Counter(min(v,6) for v in r))

def public_cases(build):
    # Derive the old clock and board from the public packet alone.
    from position import reach
    refs=list(cases())
    obs=[g['trace'][t][0] for _,t,_,_,g in refs]
    paths=reach(build,[query(o,case[1]) for o,case in zip(obs,refs,strict=True)])
    replay=check([(o,'',p) for o,p in zip(obs,paths,strict=True)])
    for case,o,path,(steps,height,held) in zip(refs,obs,paths,replay,strict=True):
        _,t,u,_,g=case
        assert t+len(path)==u and path
        e=End(len(path),held,height,tuple(steps[-1]['cap']),2,tuple(path),())
        assert match(e,g['trace'][u][0])
        yield case,o,e

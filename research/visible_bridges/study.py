"""Fixed no-stop offline trajectories and exact shadow questions at true refills."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
from concurrent.futures import ThreadPoolExecutor
import sys,csv,json,itertools,statistics,subprocess,lzma,math
import extract,analyze
T=Path('target')
def run(cmd,**kw):subprocess.run(cmd,check=True,**kw)
def generate(seeds):
    run(['cargo','build','--locked','--release','--manifest-path','../../Cargo.toml','-p','blockfish',
         '--features','convert-study,block-stacker','--bin','digkiwi-play','--target-dir','target'])
    def game(s):
        with (T/s).open('wb') as out:
            run(['target/release/digkiwi-play','--seed',s,'--strategy','wide_v2','--trace','--limit','320'],stdout=out,timeout=180)
    with ThreadPoolExecutor(4) as pool:list(pool.map(game,seeds))
    with lzma.open(T/'fresh.xz','wt',preset=3) as dst:
        for s in seeds:
            for line in (T/s).read_text().splitlines():
                r=json.loads(line)
                r.pop('wall_us',None)
                print(json.dumps(r,separators=(',',':')),file=dst)
def audit(file,seeds):
    records=[]
    with lzma.open(file,'rt') as f:
        for s in seeds:
            tape={};holes={};nr=0;ret=0;previous=9;filled=0
            for line in f:
                x=json.loads(line)
                if 'status' in x:
                    assert x['seed']==s and x['strategy']=='wide_v2' and x['source']=='reject'
                    assert x['pieces']+int(x['status']=='no_move')==nr
                    records.append(dict(seed=s,pieces=x['pieces'],status=x['status'],returns=ret))
                    break
                o=x['observation']
                g=o['garbage_rows'];d=100-o['remaining']
                assert o['locked']==nr and x['spawned']==d+g>=filled
                assert all(c==' ' for c in x['deadline'])
                filled=d+g
                for j,p in enumerate([o['current']]+o['next']):
                    assert tape.setdefault(nr+int(o['hold']!=None)+j,p)==p
                for j,row in enumerate(reversed(o['rows'][:g])):
                    assert (row^1023).bit_count()==1 and holes.setdefault(d+j,row)==row
                nr+=1;ret+=int(previous<9==g);previous=g
            assert all(holes[i]!=holes[i-1] for i in range(1,len(holes)))
            assert all(len({tape[j] for j in range(i,min(i+7,len(tape)))})==min(7,len(tape)-i) for i in range(0,len(tape),7))
        assert not f.read()
    assert len(records)==len(seeds)
    return records
def batch(tag):
    run(['cargo','build','--release','--locked'])
    with open(T/(tag+'.jsonl')) as src, open(T/(tag+'.out'),'w') as out:
        run(['target/release/solve'],stdin=src,stdout=out,timeout=900)
    rows=[analyze.calc(a,b) for a,b in analyze.pairs(tag)]
    analyze.summary(rows,tag)
    (T/(tag+'.xz.out')).write_bytes(lzma.compress((T/(tag+'.out')).read_bytes(),preset=3))
    return rows
def grouped(records,rows):
    keys=['fixed','two','hole','piece','live','oracle']
    for j,r in enumerate(records):
        items=[z for z in rows if int(z['id'].split('.')[1])==j]
        r['eligible']=len(items)
        r['opportunity']=sum(z['live']>0 for z in items)
        r['improve']=sum(z['live']>z['fixed'] for z in items)
        r['advantage2']=sum(z['live']>z['two'] for z in items)
        for k in keys:r[k]=sum((Fraction(z[k],z['den']) for z in items),Fraction())
    assert sum(r['eligible'] for r in records)==len(rows)
    with (T/'games.csv').open('w') as dst:
        csvout=csv.DictWriter(dst,fieldnames=list(records[0]),lineterminator='\n')
        csvout.writeheader()
        csvout.writerows(records)
    print('all games',len(records),dict(Counter(r['status'] for r in records)),sum(r['returns'] for r in records),'returns')
    print('at most 159/161',*[sum(r['status']=='finish' and r['pieces']<=k for r in records) for k in [159,161]])
    print('openings with at least one',[(k,sum(r[k]>0 for r in records)) for k in ['eligible','opportunity','improve','advantage2']])
    def report(name,v):
        av=statistics.mean(v);rad=1.96*statistics.stdev(v)/math.sqrt(len(v))
        print(name,float(av),av-rad,av+rad)
    for k in keys:report(k,[r[k] for r in records])
    for a,b in [('live','fixed'),('live','two'),('live','hole'),('oracle','live')]:
        report(a+'-'+b,[r[a]-r[b] for r in records])
if __name__=='__main__':
    assert __debug__
    T.mkdir(exist_ok=True)
    if '--old' in sys.argv:
        extract.extract([Path('../bag_certificates/'+x+'.xz') for x in ['trial','obs']],'old')
        batch('old')
    else:
        seeds=Path('seeds.txt').read_text().splitlines()
        assert len(seeds)==len(set(seeds))==128
        if '--generate' in sys.argv:generate(seeds)
        f=T/'fresh.xz' if '--generate' in sys.argv else Path('fresh.xz')
        if Path('fresh.xz').exists():assert lzma.open(f).read()==lzma.open('fresh.xz').read()
        records=audit(f,seeds)
        extract.extract([f],'fresh')
        grouped(records,batch('fresh'))

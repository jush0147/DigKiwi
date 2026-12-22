"""Regenerate the registered sample or replay its archived full public transcripts."""
import csv,sys,lzma,json,time,resource,subprocess,statistics
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from math import sqrt

modes=['Stock','Aligned','Direct','Both']
def analyze(base,seeds):
    def read(f):
        with (base/f).open() as fp:return list(csv.DictReader(fp))
    data=read('trial.csv')
    runs={(r['seed'],r['target'],r['mode']):r for r in data}
    assert len(data)==len(runs)
    calls=defaultdict(list)
    wide={}
    for r in read('calls.csv'):
        if r['mode']=='Wide':
            wide[r['seed'],int(r['lock'])]=int(r['cpu_ns'])
        else:calls[r['seed'],r['target'],r['mode']].append((int(r['lock']),r['outcome'],int(r['nodes']),int(r['cpu_ns'])))
    for k,r in runs.items():
        s,t,m=k
        z=calls[k]
        assert int(r['calls'])==len(z)
        assert sum(x[2] for x in z)==int(r['nodes'])
        assert sum(x[3] for x in z)==int(r['cpu_ns'])
        assert sum(wide[s,i] for i in range(int(r['stop']),int(r['prod'])))==int(r['saved_ns'])
        assert int(r['false_stops'])==0
        if m in ('Direct','Both'):
            other='Stock' if m=='Direct' else 'Aligned'
            assert [x[:3] for x in z]==[x[:3] for x in calls[s,t,other]]
            assert r['stop']==runs[s,t,other]['stop']
    def ci(v):
        a=statistics.mean(v);rad=1.96*statistics.stdev(v)/sqrt(len(v))
        return [round(x,5) for x in (a,a-rad,a+rad)]
    basearms=[runs[s,'159','Stock'] for s in seeds]
    assert len(set(seeds))==len(seeds)
    print('N',len(seeds),'status',dict(Counter(x['status'] for x in basearms)),
          'at most 161',sum(x['status']=='finish' and int(x['pieces'])<=161 for x in basearms),
          'at most 159',sum(x['status']=='finish' and int(x['pieces'])<=159 for x in basearms))
    for m in modes:
        print(m,'feasible observations',sum(int(r['checks']) for r in data if r['mode']==m),
              'false',sum(int(r['false_stops']) for r in data if r['mode']==m))
    for t in ('159','161'):
        g={m:[runs[s,t,m] for s in seeds] for m in modes}
        print('T',t,'prod',statistics.mean(int(x['prod']) for x in g['Stock']))
        def cpu(x):return int(x['cpu_ns'])/1e6
        def net(x):return int(x['saved_ns'])/1e6-cpu(x)
        for m,group in g.items():
            assert Counter(x['order'] for x in group)=={str(i):len(seeds)//4 for i in range(4)}
            print(m,'earlier than prod',sum(int(x['stop'])<int(x['prod']) for x in group),
                  'stop',ci([int(x['stop']) for x in group]),'cpu',ci(list(map(cpu,group))),
                  'saved',round(statistics.mean(int(x['saved_ns']) for x in group)/1e6,5),
                  'net',ci(list(map(net,group))),'max cert',max(int(x['peak_ns']) for x in group)/1e6)
        for a,b in [('Both','Stock'),('Both','Direct'),('Both','Aligned'),('Direct','Stock'),('Aligned','Stock')]:
            def diff(f):return [f(u)-f(v) for u,v in zip(g[a],g[b])]
            ds=diff(lambda v:int(v['stop']))
            print(a,b,'delta stop',ci(ds),'earlier/same/later',sum(x<0 for x in ds),ds.count(0),sum(x>0 for x in ds),
                  'delta cpu',ci(diff(cpu)),'delta net',ci(diff(net)))
def run():
    assert __debug__
    base=Path('target');d=base/'blind';d.mkdir(parents=True,exist_ok=True)
    def command(a,**kw):subprocess.run(a,check=True,**kw)
    seeds=Path('seeds.txt').read_text().splitlines()
    assert len(set(seeds))==len(seeds)==96
    if '--score' in sys.argv:analyze(Path('.'),seeds);return
    command(['python3','make.py'])
    command(['cargo','build','--locked','--release','--bin','trial'])
    def path(s):return d/(s+'.jsonl')
    if '--archive' in sys.argv:
        with lzma.open('trial.xz','rb') as f:
            for s in seeds:
                with path(s).open('wb') as dst:
                    for line in f:
                        dst.write(line)
                        if b'"status"' in line:
                            assert json.loads(line)['seed']==s
                            break
            assert not f.read()
    else:
        command(['cargo','build','--locked','--release','--manifest-path','../../Cargo.toml','-p','blockfish',
                 '--features','convert-study,block-stacker','--bin','digkiwi-play','--target-dir','target'])
        def one(s):
            with path(s).open('wb') as dst:
                command(['target/release/digkiwi-play','--seed',s,'--strategy','wide_v2','--trace','--limit','320'],timeout=180,stdout=dst)
        with ThreadPoolExecutor(4) as pool:list(pool.map(one,seeds))
    raw=bytearray()
    for s in seeds:
        rows=[json.loads(line) for line in path(s).read_bytes().splitlines()]
        final=rows[-1]
        assert final['seed']==s and final['source']=='reject' and final['strategy']=='wide_v2'
        assert final['status'] in ('topout','finish','no_move','limit')
        assert final['pieces']+int(final['status']=='no_move')==len(rows)-1
        tape={};holes={};shown=0
        for i,x in enumerate(rows[:-1]):
            o=x['observation'];g=o['garbage_rows'];dig=100-o['remaining']
            assert o['locked']==i and g+dig==x['spawned']>=shown
            shown=g+dig
            for j,p in enumerate([o['current']]+o['next']):
                assert tape.setdefault(i+(o['hold'] is not None)+j,p)==p
            for j,row in enumerate(reversed(o['rows'][:g])):
                h=1023^row
                assert h.bit_count()==1 and holes.setdefault(dig+j,h)==h
            x.pop('wall_us',None)
        assert all(holes[i]!=holes[i-1] for i in range(1,len(holes)))
        assert all(len({tape[j] for j in range(i,min(i+7,len(tape)))})==min(7,len(tape)-i) for i in range(0,len(tape),7))
        for r in rows:raw.extend((json.dumps(r,separators=(',',':'))+'\n').encode())
    if Path('trial.xz').exists():assert raw==lzma.open('trial.xz').read()
    (base/'trial.xz').write_bytes(lzma.compress(raw,preset=3))
    with (base/'trial.csv').open('wb') as dst:
        command(['target/release/trial',*[str(path(s)) for s in seeds]],timeout=900,stdout=dst)
    if Path('trial.csv').exists():
        for name in ['trial.csv','calls.csv']:
            def no_time(file):
                with file.open() as fp:return [{k:v for k,v in r.items() if not k.endswith('_ns')} for r in csv.DictReader(fp)]
            assert no_time(Path(name))==no_time(base/name)
    analyze(base,seeds)
if __name__=='__main__':run()

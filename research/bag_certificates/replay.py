"""Schedule the registered #83 sample, preserving order and all denominators."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse, csv, json, lzma, subprocess, resource, time

seeds=Path('../inc_fast_srs/blind_seeds_128.txt').read_text().splitlines()[1:]
trace=Path('target/traces')
def compact():
    old={r['seed']:int(r['pieces']) for r in csv.DictReader(open('../inc_fast_srs/blind_128.csv'))}
    assert set(old)==set(seeds) and len(set(seeds))==128
    data=bytearray()
    for seed in seeds:
        lines=(trace/f'{seed}.jsonl').read_text().splitlines()
        assert len(lines)==old[seed]+1
        pieces={}
        holes={}
        for i,line in enumerate(lines):
            r=json.loads(line)
            if i==old[seed]:
                assert r['pieces']==i and r['seed']==seed and r['status']=='finish'
                assert r['strategy']=='wide_v2' and r['source']=='reject'
                assert len(holes)==100
            else:
                del r['wall_us']
                o=r['observation']
                g,d=o['garbage_rows'],100-o['remaining']
                assert o['locked']==i and d+g==r['spawned']
                assert all(c==' ' for c in r['deadline'])
                a=i+(o['hold'] is not None)
                for j,p in enumerate([o['current']]+o['next']):
                    assert pieces.setdefault(a+j,p)==p
                for j,row in enumerate(reversed(o['rows'][:g])):
                    h=1023^row
                    assert h.bit_count()==1 and holes.setdefault(d+j,h)==h
                if i:
                    assert (g,d)==(ng,nd)
                    assert a>last and a-last<=2
                last=a
                nextobs=json.loads(lines[i+1]).get('observation')
                if nextobs:
                    nd=100-nextobs['remaining']
                    assert nd-d in (0,1)
                    added=4-(nd-d)
                    lost=sum(x.bit_count() for x in o['rows'][g:])+added-sum(x.bit_count() for x in nextobs['rows'][nextobs['garbage_rows']:])
                    assert 0<=lost<=40 and lost%10==0
                    ng=min(100-nd,9 if not lost and nd==d else max(3,g-(nd-d)))
            data.extend((json.dumps(r,separators=(',',':'))+'\n').encode())
        assert all(holes[t]!=holes[t-1] for t in range(1,100))
        assert all(len({pieces[j] for j in range(i,min(i+7,len(pieces)))})==min(7,len(pieces)-i) for i in range(0,len(pieces),7))
    Path('target/obs.xz').write_bytes(lzma.compress(data,preset=3))

def restore():
    trace.mkdir(parents=True,exist_ok=True)
    with lzma.open('obs.xz','rb') as f:
        for seed in seeds:
            with (trace/f'{seed}.jsonl').open('wb') as out:
                for l in f:
                    out.write(l)
                    if b'"status"' in l:
                        assert json.loads(l)['seed']==seed
                        break
        assert not f.read()

def run():
    def worker(i):
        paths=[str(trace/f'{s}.jsonl') for s in seeds[32*i:32*i+32]]
        with open(f'target/events{i}.csv','wb') as out:
            subprocess.run(['target/release/test_bags',*paths],stdout=out,check=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(worker,range(4)))
    with open('target/events.csv','wb') as dst:
        for i in range(4):
            a=Path(f'target/events{i}.csv').read_bytes().splitlines(keepends=True)
            dst.writelines(a[int(i>0):])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=('restore','compact','run'))
    globals()[p.parse_args().mode]()

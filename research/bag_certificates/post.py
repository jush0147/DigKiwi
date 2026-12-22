"""Post-hoc ablation on fixed blind transcripts. Only gates at lookup time change."""
from pathlib import Path
from collections import Counter
import csv, subprocess, json, lzma, statistics
def edit(a,b):
    global src
    assert src.count(a)==1
    src=src.replace(a,b)
def build():
    global src
    subprocess.run(['python3','make.py'],check=True)
    src=Path('target/time_engine.rs').read_text()
    edit('struct GameCache {','''#[derive(Clone)]
struct GameCache {
    extra:FxHashSet<GlobalFailKey>,
    gate:bool,
    hits:usize,''')
    edit('align: false, failed:', 'extra:FxHashSet::default(), gate:false, hits:0, align: false, failed:')
    edit('self.failed.clear();','self.failed.clear();self.extra.clear();')
    edit('if self.cache.failed.contains(&fk) { return Ok(None); }','''let raw=GlobalFailKey{mask:s.mask,spare:s.spare,
            abs_draw_next:self.base_abs_draw+u16::from(s.depth)+1,..fk};
        if self.cache.failed.contains(&raw) { return Ok(None); }
        if self.cache.gate && self.cache.extra.contains(&fk) {
            self.cache.hits+=1; return Ok(None);
        }''')
    edit('self.cache.failed.insert(fk);','self.cache.failed.insert(raw); self.cache.extra.insert(fk);')
    Path('target/gate.rs').write_text(src)
    subprocess.run(['cargo','build','--locked','--release','--bin','gate'],check=True)
    folder=Path('target/post')
    folder.mkdir(exist_ok=True)
    seeds=Path('seeds.txt').read_text().splitlines()
    with lzma.open('trial.xz','rb') as f:
        for s in seeds:
            with (folder/s).open('wb') as out:
                for l in f:
                    out.write(l)
                    if b'"status"' in l:
                        assert json.loads(l)['seed']==s
                        break
    with open('target/gate.csv','wb') as out:
        subprocess.run(['target/release/gate',*[str(folder/s) for s in seeds]],stdout=out,check=True)
def report():
    samples=list(csv.DictReader(open('trial.csv')))
    ref={(r['seed'],r['target'],r['mode']):r for r in samples}
    seeds=Path('seeds.txt').read_text().splitlines()
    a=list(csv.DictReader(open('target/gate.csv')))
    v={(r['seed'],r['target'],r['gate']):r for r in a}
    assert len(v)==len(a)==96*14
    for t in ['159','161']:
        for m in ['never','return','other','always']:
            g=[v[s,t,m] for s in seeds]
            if m in ['never','always']:
                for r in g:
                    z=ref[r['seed'],t,'Stock' if m=='never' else 'Aligned']
                    assert all(z[k]==r[k] for k in ['calls','nodes','stop'])
            print(t,m,'earlier by locks vs never',dict(sorted(Counter(int(v[s,t,'never']['stop'])-int(v[s,t,m]['stop']) for s in seeds).items())),
                  'earlier by locks vs always',dict(sorted(Counter(int(v[s,t,'always']['stop'])-int(v[s,t,m]['stop']) for s in seeds).items())),
                  'total saved vs never',sum(int(v[s,t,'never']['stop'])-int(v[s,t,m]['stop']) for s in seeds),
                  'gains at return',sum(int(r['at_return']) for r in g if int(r['stop'])<int(v[r['seed'],t,'never']['stop'])),
                  'requests with extra hits at return and elsewhere',sum(int(r['hit_ret']) for r in g),sum(int(r['hit_other']) for r in g))
        for m,b in [('cut_stock','never'), ('cut_aligned','always'), ('once','never'), ('once','always'), ('cut_aligned','cut_stock')]:
            diff=[int(v[s,t,m]['stop'])-int(v[s,t,b]['stop']) for s in seeds]
            print(t,m,'minus',b,'delay',dict(sorted(Counter(diff).items())),'total',sum(diff))
        print('interaction',Counter(int(v[s,t,'return']['stop'])+int(v[s,t,'other']['stop'])-int(v[s,t,'never']['stop'])-int(v[s,t,'always']['stop']) for s in seeds))
if __name__=='__main__':build();report()

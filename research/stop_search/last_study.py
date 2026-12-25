"""Second prospective check. The solver and the patch under test never see seeds."""
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from confirm import confirm
from evaluate import HERE, positions, parse, validate, rules, line, encode
from register import launch, validate as check_seeds, hashes
from summary import metrics


def register(mode, folder, work):
    host = work/'build/release/digkiwi-play'
    solver = work/'solve'
    manifest = folder/'draw.json'
    if mode == 'draw':
        launch('draw',folder,host,solver)
        record = json.loads(manifest.read_bytes())
        record['binaries']['last'] = hashes(host,work/'last')['prove']
        record['check'] += ' + stop_search/blind'
        manifest.write_text(json.dumps(record,indent=2)+'\n')
    record = json.loads(manifest.read_bytes())
    if mode in ('draw','play'):
        assert record['binaries'] == dict(hashes(host,solver), last=hashes(host,work/'last')['prove'])
        assert set(record['seeds']).isdisjoint(json.loads((HERE/'blind/draw.json').read_bytes())['seeds'])
    if mode == 'play':
        assert folder.resolve() == HERE/'last'
        assert not subprocess.check_output(['git','status','--porcelain'])
        assert subprocess.check_output(['git','show','HEAD:research/stop_search/last/draw.json'])==manifest.read_bytes()
        assert not subprocess.check_output(['git','diff','--name-only',record['freeze'],'HEAD','--',
                                            '.',':!research/stop_search/last'])
        check_seeds(record['seeds'])
    if mode!='draw':
        launch('repeat',folder,host,solver)


def save(folder,name,fields,rows):
    with (folder/name).open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(fields.split())
        w.writerows(rows)


def measure(folder,work):
    subprocess.run(['node',HERE/'baseline.mjs',folder],check=True)
    obs=positions(folder)
    buf=encode([*rules(),*map(line,obs.values())])
    answers={}
    timeline=[]
    times={'defer':[], 'last':[]}
    def execute(name,mode,rep):
        cmd=[work/name,mode]+(['dump'] if rep==0 else [])
        rows,roots,paths=parse(subprocess.check_output(cmd,input=buf,text=True))
        assert len(rows)==len(obs)
        return rows,roots,paths
    for rep in range(4):
        for k in (['defer','last'] if rep%2==0 else ['last','defer']):
            raw=execute('solve' if k=='defer' else 'last','defer',rep)
            answers.setdefault(k,raw)
            assert [r[1:] for r in raw[0]]==[r[1:] for r in answers[k][0]]
            times[k].append([r[0] for r in raw[0]])
            for (i,t),row in zip(obs,raw[0]):
                timeline.append([k,rep,i,t,*row])
            print(k,rep,len(obs),sum(times[k][-1])/1e9,flush=True)
    answers['full']=execute('solve','full',0)
    patched=execute('last','full',0)
    validate(answers,obs,False)
    assert dict((j,v) for j,v in patched[1].items() if v)==dict((j,v) for j,v in answers['full'][1].items() if v)
    assert [r[1:3] for r in answers['defer'][0]]==[r[1:3] for r in answers['last'][0]]
    assert answers['defer'][2]==answers['last'][2]
    save(folder,'timing.csv','mode pass game locked ns pick bits states offers checks bfs triples visited deferred retry all24',timeline)
    ref=[(*k,a,*v) for j,k in enumerate(obs) for a,v in answers['full'][1][j].items()]
    save(folder,'reference.csv','game locked move F R',ref)
    paths=[(*k,w,*v) for j,k in enumerate(obs) for w,v in answers['defer'][2][j].items()]
    (folder/'paths.gz').write_bytes(gzip.compress(encode(paths).encode(),mtime=0))
    confirm(folder)
    summary={'positions':len(obs),'roots':len(ref)}
    sums=np.zeros((32,2))
    games=np.array([i for i,t in obs])
    ms={}
    for j,name in enumerate(times):
        ms[name]=np.median(times[name],axis=0)/1e6
        sums[:,j]=np.bincount(games,weights=ms[name],minlength=32)
        m=summary[name]=metrics(ms[name])
        m['states']=sum(r[3] for r in answers[name][0])
        m['offers']=sum(r[4] for r in answers[name][0])
        m['worst']=list(obs)[int(ms[name].argmax())]
    per_game=[]
    for i,v in enumerate(sums):
        end=json.loads(gzip.decompress((folder/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[-1])
        per_game.append([i,int(sum(games==i)),*v,end['seed'],end['status'],end['pieces']])
    save(folder,'by_game.csv','game positions defer_ms last_ms seed baseline_status baseline_pieces',per_game)
    for label in ('open','zero'):
        summary[label]=sum(r[1]==label for r in answers['defer'][0])
    summary['positive']=len(obs)-summary['open']-summary['zero']
    draws=sums[np.random.default_rng(156157).integers(32,size=(10000,32))].sum(axis=1)
    summary.update(ratio=sums[:,1].sum()/sums[:,0].sum(),
                   ci95=np.quantile(draws[:,1]/draws[:,0],[.025,.975]).tolist(),
                   faster_games=int(sum(sums[:,1]<sums[:,0])),
                   slower_positions=int(sum(ms['last']>ms['defer'])))
    print(summary)
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':
    mode,folder,work=sys.argv[1:]
    assert mode in ('draw','play','repeat','measure')
    if mode=='measure':
        measure(Path(folder),Path(work))
    else:
        register(mode,Path(folder),Path(work))

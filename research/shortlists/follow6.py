"""Post hoc. Find the last opportunity to meet each realized deadline."""
from census import *
from forms import geometry
def audit6(b,s,d,out):
    jobs=[];track=[]
    for i in range(64):
        rows=[json.loads(z) for z in gzip.open(s/f'{i:02}.jsonl.gz')][:-1]
        for _,t,q in windows(i,rows):
            flat=[]
            for x in rows[t:t+6]:
                a=x['decision']
                flat.extend([PIECES.index(a['piece']),a['rotation'],a['column'],a['row']-x['observation']['garbage_rows']])
            jobs.append((*q,*flat))
            track.append((i,t,rows[t]['observation'],int(rows[t]['observation']['remaining']-rows[t+6]['observation']['remaining']>=4)))
    rule=list(rules())
    def calc(part):
        return subprocess.check_output([b/'follow6'],input=encode([*rule,*part]),text=True).splitlines()
    with ThreadPoolExecutor(4) as p:
        raw=[x for ls in p.map(calc,(jobs[j:j+96] for j in range(0,len(jobs),96))) for x in ls]
    a=list(csv.DictReader((d/'atlas.csv').open()))
    masks=gzip.decompress((d/'atlas.gz').read_bytes()).decode().splitlines()
    report=[];paths=[];meta=[];chosen=[]
    for (i,t,o,hit),z,line,ref,mask in zip(track,jobs,raw,a,masks,strict=True):
        assert (int(ref['i']),int(ref['t']))==(i,t)
        r,*v=line.split()
        k=int(r)
        assert bool(v)==bool(int(ref['realized']))==(k>=0)
        assert bool(hit)==(k==len(v))
        # Check the actual first move against the mask implementation.
        pf,rot,x,y=z[-24:-20]
        norm=min(j for j in range(4) if geometry(PIECES[pf],j)==geometry(PIECES[pf],rot))
        key=f'{pf},{norm},{x},{y}'
        m,u=parse(mask)
        assert bool(m.get(key,0)&code(z[1][-2:]))==(k>=1)
        report.append(dict(i=i,t=t,viable=int(k>=0),wide=hit,loss=k+1 if k>=0 and not hit else 0))
        if v:
            paths.append((o,'',v))
            meta.append((i,t,k,v))
    for j in range(0,len(paths),192):
        for info,(steps,g,held) in zip(meta[j:j+192],check(paths[j:j+192]),strict=True):
            assert sum(r['digs'] for r in steps)==4 and len(steps)<=6
            chosen.append((*info,[st['keys'] for st in steps]))
    dump(out/'continuations.gz',json.dumps(chosen,separators=(',',':')).encode())
    table(out/'continuations.csv',report)
    print('follow-up',len(report),len(chosen),sum(len(v[-1]) for v in chosen),Counter(z['loss'] for z in report if z['viable']))
if __name__=='__main__':audit6(*map(Path,sys.argv[1:]))

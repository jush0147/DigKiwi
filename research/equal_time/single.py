"""Inspect the first eligible public observation, before reading its outcome."""
from crossed import *
from study_run import validate,generate

def eligible(o,d):
    return (6<=o['locked']<110 and o['hold'] and o['remaining']>=20 and
            4<=o['garbage_rows']<=9 and d['action']=='play')

def request(o,d):
    return (*packet(o,1),PIECES.index(d['piece']),d['rotation'],d['column'],d['row']-o['garbage_rows'])

def feature(rows,h):
    return End(1,'',0,rows,2,(),()).burden(h)

def proposals(history,build,full=False):
    visits=[(o,d) for o,d in history if eligible(o,d)]
    raw=subprocess.check_output([build/'single']+(['full'] if full else []),text=True,
        input=encode([*rules(),*(request(o,d) for o,d in visits)]))
    groups=raw.split('@ ')
    assert len(groups)==len(visits)+1
    for i,(o,d) in enumerate(visits):
        found=groups[i+1][0]
        assert found=='1'
        g=o['garbage_rows']
        dig=int(d['row']==g-1)
        h=(1023^o['rows'][g-1-dig]).bit_length()-1
        entries=[]
        for line in groups[i].splitlines()[int(i>0):]:
            orig,move,ng,*rows=line.split()
            score=feature(tuple(map(int,rows)),h)
            entries.append((score,int(ng),move,int(orig)))
        (base,garbage,old,_),=[v for v in entries if v[-1]]
        alt=[v for v in entries if v[1]==garbage and v[0][1]==base[1] and v[0][0]<base[0]]
        if alt:
            score,_,move,_=min(alt)
            yield dict(t=o['locked'],dig=dig,base=base,score=score,old=old,move=move,saved=base[0]-score[0])

def history(rows):
    return [(r['observation'],r['decision']) for r in rows]

def census(build):
    by=[]
    for j in range(64):
        tape=gzip.decompress((ROOT/f'option_value/results/{j:02}.jsonl.gz').read_bytes())
        rows=[json.loads(x) for x in tape.splitlines()[:-1]]
        by.append(list(proposals(history(rows),build)))
    for dig in (1,0,None):
        for saved in (1,2,3):
            n=[sum((dig is None or a['dig']==dig) and a['saved']>=saved for a in group) for group in by]
            print(dig,saved,sum(n),sum(v>0 for v in n))
if __name__=='__main__':census(Path(sys.argv[1]))

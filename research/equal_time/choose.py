"""Fix the eighth-dig clock, vary the terminal board, never use unseen draws."""
from data7 import *

ARMS=['free','press','shape','clean','access']
def after(o,e):
    holes=[(1023^r).bit_length()-1 for r in o['rows'][:o['garbage_rows']][::-1]]
    rest=(o['current']+''.join(o['next']))[e.t:]
    return (holes[1],holes[2],e.held,rest,e.g,len(e.rows),*e.rows)

def rank(o,ends,base,grades):
    a=ends[base][0]
    h=after(o,a)[0]
    score=[e.burden(h) for e,n in ends]
    # Stable ties keep the reference if it attains the same score.
    def clean(j):return (*score[j],int(j!=base))
    same=[j for j,(e,n) in enumerate(ends)
          if e.held==a.held and e.g==a.g and score[j][1]==score[base][1]]
    ids=range(len(ends))
    return dict(press=base,shape=min(same,key=clean),clean=min(ids,key=clean),
                access=min(ids,key=lambda j:(-grades[j],clean(j))))

def solve(build):
    panels=list(public_cases(build))
    payload=encode([*rules(),*(packet(o,e.t) for case,o,e in panels)])
    raw=subprocess.check_output([build/'enumerate'],text=True,input=payload)
    assert raw==subprocess.check_output([build/'enumerate','full'],text=True,input=payload)
    data=[]
    for (case,o,a),ends in zip(panels,parse(raw.splitlines()),strict=True):
        j,=[k for k,(e,n) in enumerate(ends) if (e.held,e.g,e.rows)==(a.held,a.g,a.rows)]
        data.append((case,o,ends,j))
    q=encode([*rules(),*(after(o,e) for _,o,ends,_ in data for e,n in ends)])
    grades=subprocess.check_output([build/'access'],text=True,input=q)
    assert grades==subprocess.check_output([build/'access','full'],text=True,input=q)
    vals=iter(map(int,grades.split()))
    jobs=[]; paths=[]; output=[]; stats=[]
    for index,(case,o,ends,base) in enumerate(data):
        (i,ix),t,u,k,game=case
        scores=[next(vals) for _ in ends]
        pick=rank(o,ends,base,scores)
        selected=sorted(set(pick.values()))
        a=ends[base][0]
        h=after(o,a)[0]
        assert len(a.path)==u-t
        item=dict(i=i,ix=ix,t=t,u=u,k=k,selected=selected,
                  arm=[0]+[1+selected.index(pick[z]) for z in ARMS[1:]],plans=[[]])
        output.append(item)
        for j,(e,n) in enumerate(ends):
            hidden,area,block,rough,_=e.burden(h)
            stats.append(dict(i=i,ix=ix,id=j,held=e.held,g=e.g,area=area,buried=hidden,
                              blocked=block,rough=rough,access=scores[j],paths=n,
                              selected=' '.join(z for z in pick if pick[z]==j)))
            assert (sum(r.bit_count() for r in o['rows'][o['garbage_rows']:])+4*e.t-1-area)%10==0
            if j in selected:
                jobs.append((o,'',e.path))
                paths.append((index,j,e))
    assert next(vals,None) is None
    for (index,j,e),(steps,g,held) in zip(paths,check(jobs),strict=True):
        assert sum(x['digs'] for x in steps)==steps[-1]['digs']==1
        assert (tuple(steps[-1]['cap']),held,g)==(e.rows,e.held,e.g)
        a=output[index]
        assert a['selected'][len(a['plans'])-1]==j
        a['plans'].append([v['keys'] for v in steps])
    return output,stats,raw,grades

def save(build,dst):
    out,stats,raw,grades=solve(build)
    dst.mkdir(exist_ok=True,parents=True)
    dump(dst/'ends.gz',raw.encode())
    table(dst/'choices.csv',stats)
    (dst/'plans.json').write_text(json.dumps(out,separators=(',',':'))+'\n')
    print('cases',len(out),'unique trajectories per draw',sum(len(r['plans']) for r in out))
    print('changes vs press',dict(zip(ARMS,[sum(a!=r['arm'][1] for r in out for a in [r['arm'][i]]) for i in range(5)])))
if __name__=='__main__':save(*map(Path,sys.argv[1:]))

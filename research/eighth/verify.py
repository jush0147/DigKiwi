"""Reconstruct concrete sources and replay all constructive rescue certificates."""
from compare import *
from any_bag import possible,probes,shape_cost,floor_cost,rescue
from hold_count import orders


def words(hold,prefix,steps):
    # Consume the remaining *known* source first. Infer the outgoing Hold.
    for p,q in zip(steps,prefix):
        if p!=q:
            assert p==hold
            hold=q
    parts=steps[len(prefix):]
    # Use the second H occurrence (if any) to swap out H for a spare letter.
    seen=set()
    tape=''
    for p in parts:
        if p in seen:
            assert p==hold
            tape+=next(x for x in PIECES if x not in parts)
        else:tape+=p
        seen.add(p)
    assert len(tape)==len(set(tape))
    tape+=''.join(x for x in PIECES if x not in tape)
    return hold,parts,tape

def witnesses(data,actual,other):
    cases3={k:(r,o) for k,r,o,g,_ in games()}
    todo=[]; records=[]; report=[]
    for k,lim,h,ends,tape in probes(data):
        r,o=cases3[k]
        level,a,extra=actual[k]
        alt,b,new=other.get(k,(level,a,extra))
        assert level<=alt
        floor=min(e.t+floor_cost(e.rows,h) for e in ends)
        shape=min(e.t+shape_cost(e.rows,h) for e in ends)
        assert shape<=lim or alt==0
        entry=dict(i=k[0],draw=k[1],wide8=lim,ends=len(ends),floor=floor,shape=shape,
                   recorded=level,any_bag=alt,t7='',t8='',recorded_bag=tape[10:17],
                   example_bag='',incoming='',word='',incoming_note='',orders='')
        report.append(entry)
        assert sorted(tape[10:17])==sorted(PIECES)
        if not alt:continue
        assert alt==2 and b.level==2
        path=(*b.path,*new)
        played=''.join(PIECES[int(t.split(',')[0])] for t in new)
        hold,w,example=words(b.held,tape[b.t:10],played)
        if level==2:example=tape[10:17]
        entry.update(t7=b.t,t8=3+len(path),example_bag=example,incoming=hold if w else '',word=w,incoming_note='unused' if not w else 'at lock 11',
                     orders=orders(PIECES,hold,w))
        assert entry['orders'] and entry['t8']<=lim and (entry['t8']>=11 or level==2),entry
        stream=tape[9]+example
        assert 6+len(stream)>=len(path)
        todo.append((o,stream,path))
        records.append((k,r['remaining']-o['remaining'],b,entry))
    proofs=[]
    for (k,d,e,entry),(steps,g,hold) in zip(records,check(todo),strict=True):
        ds=[s['digs'] for s in steps]
        assert d+sum(ds[:5])>=6 and d+sum(ds[:e.t-3])==7 and ds[e.t-4]
        assert d+sum(ds)==8 and ds[-1] and tuple(steps[e.t-4]['cap'])==e.rows
        proofs.append(dict(i=k[0],draw=k[1],bag=entry['example_bag'],steps=steps))
    return report,proofs

def archive(data,folder,build,target,generate):
    proofs=play(data,folder,build,generate)
    rows=results(data,folder)
    table(target/'outcomes.csv',rows)
    cases0=[(info,ends) for info,ends,_,_ in data]
    found=rescue(cases0,build)
    print('recorded',Counter(v[0] for v in found.values()),flush=True)
    other=possible(cases0,build,found)
    cases123,examples=witnesses(cases0,found,other)
    assert {r['recorded'] for r in cases123}=={0,1,2}
    table(target/'rescue.csv',cases123)
    dump(target/'proofs.json.gz',(json.dumps(examples,separators=(',',':'))+'\n').encode())
    summary=dict(replays=proofs,oracle_paths=len(examples),
                 oracle_locks=sum(len(a['steps']) for a in examples),
                 games=len(set(r['i'] for r in rows)),probes=len(rows),
                 paths=sum(i['paths'] for i,*_ in data),ends=sum(len(e) for _,e,*_ in data),
                 constructive=sum(r['constructive'] for r in rows),
                 different_masks=Counter(len(set(a for a,b in m)) for _,_,m,_ in data),
                 fresh_pairs={k:sum(r[k] for r in rows) for k in
                   ['clean_hits','fixed','adaptive','oracle','upper_fixed','upper_adaptive','upper_oracle']},
                 counts={str((s,t)):sum(a['recorded']==s and a['any_bag']==t for a in cases123)
                         for s,t in sorted(set((r['recorded'],r['any_bag']) for r in cases123))},
                 probes_by_game=Counter(r['i'] for r in rows))
    groups=dict(all=rows,late=[r for r in rows if r['late']],
                changed=[r for r in rows if r['clean']!=r['cover']])
    for k,v in groups.items():summary[k]=dict(n=len(v),games=len(set(r['i'] for r in v)),paths=aggregate(v))
    print(summary['counts'],summary['fresh_pairs'],flush=True)
    (target/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')

if __name__=='__main__':
    build,src,target=map(Path,sys.argv[1:4])
    target.mkdir(exist_ok=True,parents=True)
    data=load_data(build)
    # Full forward reachability, without relying on reverseCheck.
    assert parse((build/'check').open())==[(dict(info,ns=0),e) for info,e,*_ in data]
    assert (build/'matrix2').read_bytes()==(build/'matrix').read_bytes()
    for name in ['public','matrix']:
        dump(target/(name+'.gz'),(build/name).read_bytes())
    archive(data,src,build,target,'--generate' in sys.argv)

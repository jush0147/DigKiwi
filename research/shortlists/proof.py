from boards import *

def shapes():
    # Name a scalar occupied shape in the existing replay language.
    for p,r,x,anchor,bits in list(rules())[:162]:
        for y in range(-1,21):
            yield f'{PIECES[p]}/{y}/{bits}', f'{p},{r},{x},{y}'

def upper(build,jobs,motion):
    mapping=dict(shapes())
    cmd=[build/'outer']+(['sky'] if motion else [])
    raw=subprocess.check_output(cmd,input=encode([*list(rules())[162:],*jobs]),text=True)
    for a,line in zip(jobs,raw.splitlines(),strict=True):
        head,*paths=line.split(' | ')
        q,n=head.split()
        assert q==a[1]
        yield int(n),[[mapping[m] for m in z.split()] for z in paths]

def proof(build,dst):
    i,t=9,51
    f=ROOT/'frontier5/blind'/f'{i:02}.jsonl.gz'
    rows=[json.loads(s) for s in gzip.decompress(f.read_bytes()).splitlines()[:-1]]
    o=rows[t]['observation']
    job=next(z for z in windows(i,rows) if z[1]==t)
    h,q,hold,mask,g,n,*a=job[-1]
    assert (h,q,hold,g,n,a)==('6164','ZLJOZL','I',6,2,[527,5])
    assert mask.bit_count()==42
    line,=batch(build,[job])
    m,nodes,u,w=unpack(line)
    assert u==w and '/' not in line
    words=[letters(x) for x in indices(mask)]
    tests=[(h,q[:4]+s,hold,n,*a) for s in words]
    rows={};replays=[];keys=[]
    for word,(k,actual),(b,loose) in zip(words,upper(build,tests,True),upper(build,tests,False),strict=True):
        sets=[{p[0] for p in v} for v in (actual,loose)]
        legal={z for z in m if m[z]&code(word)}
        assert legal<=sets[0]<=sets[1]
        rows[word]=dict(actions=sorted(legal),sky=sorted(sets[0]),ground=sorted(sets[1]),visits=[k,b])
        for path in actual:
            if path[0] in legal:
                v=dict(o,next=list(q[1:4]+word))
                replays.append((v,'',path));keys.append((word,path))
    subset=['TO','ZI','JT','LT']
    for field in ('actions','sky','ground'):
        print(field,sum(rows[z]['actions']!=rows[z][field] for z in words),[rows[z][field] for z in subset])
    print(line,len(keys))
    for (s,p),(steps,ng,held) in zip(keys,check(replays),strict=True):
        assert sum(st['digs'] for st in steps)==4 and len(steps)<=6
        rows[s].setdefault('proofs',[]).append([p,[st['keys'] for st in steps]])
    from census import solve,reduce,or_
    assert all(v['sky']==v['actions'] for v in rows.values())
    assert all({path[0] for path,_ in v.get('proofs',[])}==set(v['actions']) for v in rows.values())
    assert all(not set(rows[x]['sky'])&set(rows[y]['sky']) for x,y in combinations(subset,2))
    assert solve(m,u)==(4,15,19) and u.bit_count()==23
    opt=[max(sum(any(k in a['actions'] for k in group) for a in rows.values())
             for group in combinations(m,j)) for j in range(1,5)]
    assert opt==[15,19,22,23]
    ground=defaultdict(int)
    for word,v in rows.items():
        for k in v['ground']:ground[k]|=code(word)
    assert solve(ground,reduce(or_,ground.values()))==(2,23,26)
    dst.mkdir(exist_ok=True,parents=True)
    (dst/'proof.json').write_text(json.dumps(dict(o=o,optimal=opt,disjoint=subset,words=rows),indent=1)+'\n')

if __name__=='__main__':proof(*map(Path,sys.argv[1:]))

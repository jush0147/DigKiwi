"""Give certificates for the value of information on 027, lock 73."""
from collections import defaultdict, Counter
from itertools import combinations,combinations_with_replacement
from math import log2
from pathlib import Path
import json,subprocess,sys
from data import HERE,encode,forms,panel,packet
from independent import wordlist

def optimize(allowed,pattern,group):
    # The first three actions are a trie. At a reveal node split the words,
    # then choose one common action for every word in each information set.
    children=defaultdict(set)
    for path in allowed:
        for j in range(3):children[path[:j]].add(path[j])
    def visit(path,ws):
        t=len(path)
        if t==3:return {w:path for w in ws if w in allowed[path]}
        subsets=defaultdict(list)
        for w in ws:subsets[w[:int(pattern[t])]].append(w)
        out={}
        for sub in subsets.values():
            candidates=(visit(path+(m,),sub) for m in sorted(children[path]))
            out.update(max(candidates,key=len))
        return out
    return visit((),group)

def index(rows):
    result=defaultdict(set)
    for r in rows:
        i,t,w,*moves=r.split()
        assert (i,t)==('27','73')
        result[tuple(moves[:3])].add(w)
    return result

def compute(binary,folder):
    o=panel()[27,73]
    cfg=packet(o)
    words=wordlist(cfg[2])
    data=encode([*forms(),(27,73,*cfg,2**24-1)])
    full=subprocess.check_output([binary],text=True,input=data).splitlines()
    outer=index(full)
    other={}
    for row in (folder/'matrix-027-73.txt').read_text().splitlines():
        x,y,z,a,b,c=row.split()
        if int(c):other[x,y,z]={w for j,w in enumerate(words) if int(c)>>j&1}
    assert other==outer
    executable=subprocess.check_output(['node',HERE/'select.mjs'],text=True,
        input=json.dumps(dict(initial=o,rows=full))).splitlines()
    inner=index(executable)
    lookup={}
    for row in executable:
        i,t,w,*moves=row.split()
        lookup[w,tuple(moves[:3])]=moves
    # A second movement search admits arbitrary single-row descents. Whenever
    # a prefix is missing from the lower certificate for w, it must disprove
    # *every* supported suffix, even those unreachable at earlier steps.
    missing=[r.split()[2:] for r in full]
    missing=[v for v in missing if (v[0],tuple(v[1:4])) not in lookup]
    blocked=json.loads(subprocess.check_output(['node',HERE/'reach.mjs'],text=True,
                       input=json.dumps(dict(o=o,paths=missing))))
    assert len(blocked)==len(missing) and -1 not in blocked
    (folder/'playable.txt').write_text(encode([(*k,sum(1<<words.index(w) for w in inner.get(k,())))
                                               for k in sorted(outer)]))
    (folder/'playable-routes.txt').write_text('\n'.join(executable)+'\n')
    by_move=defaultdict(set)
    for moves,ws in outer.items():by_move[moves[0]].update(ws)
    first=sorted(by_move,key=lambda p:-len(by_move[p]))
    best=first[0]
    assert best=='2,3,6,-1' and len(by_move[first[1]])==16
    assert set(words)-by_move[best]=={'LZSI','ZLSI'}
    grouped={}
    for w in ['SZIL','SZLI','ZSIL','ZSLI']:
        grouped[w]=sorted(' '.join(path[1:]) for path,s in outer.items() if path[0]==best and w in s)
    assert grouped['SZIL']==grouped['ZSIL'] and grouped['SZLI']==grouped['ZSLI']
    assert not set(grouped['SZIL'])&set(grouped['SZLI'])
    totals={}
    trees={}
    def keep(name,paths):
        trees[name]={w:lookup[w,paths[w]] for w in words if w in paths}
    for pat in map(''.join,combinations_with_replacement('0123',3)):
        cert=optimize(inner,pat,words)
        u=len(optimize(outer,pat,words))
        assert len(cert)<=u
        totals[pat]=[len(cert),u]
        keep(pat,cert)
    assert totals['012']==[20,20] and totals['123']==[22,23]
    # Width counts successful distinct three-move prefixes, not search nodes.
    width={}
    for size in (1,2):
        subsets=({k:inner[k] for k in ks} for ks in combinations(inner,size)
                 if len({k[0] for k in ks})==1)
        width[size]=max(len(optimize(m,'012',words)) for m in subsets)
    width[3]=totals['012'][0]
    assert width=={1:16,2:18,3:20}
    for size in (1,2,3):
        paths={}
        for w in words:
            third='0,0,4,1'
            if size>=2 and w[:2] in ['SL','LS']:third='6,0,6,1'
            if size==3 and w[:2] in ['IZ','ZI']:third='6,0,4,1'
            path=best,'5,1,5,-1',third
            if w in inner[path]:paths[w]=path
        assert len(paths)==width[size]
        keep('width'+str(size),paths)
    # An explicitly counterfactual partition. Check each branch using ordinary
    # reveal timing. Each tree by itself works on the indicated subset.
    special=[w for w in words if w[-1]=='I' and 'Z' in w[:2]]
    assert len(special)==24-totals['012'][0]
    for j in [0,1]:
        sub=[w for w in words if (w in special)==bool(j)]
        cert=optimize(inner,'012',sub)
        assert len(cert)==len(sub)
        keep('oracle'+str(j),cert)
    result=dict(initial=o,words=words,all_routes=len(full),
        supported_prefixes=len(outer),witnessed_prefixes=len(inner),
        mask_matches_matrix=True,first_move_counts={p:len(by_move[p]) for p in first},
        best_excludes=sorted(set(words)-by_move[best]),moves_2_3_after_best=grouped,
        joint_exact_and_relaxed=totals,strict_width=width,
        witnessed_word_prefix_pairs=len(lookup),missing_routes=len(missing),
        blocked_at_lock=dict(sorted(Counter(j+1 for j in blocked).items())),hypothetical_signal_1=special,
        minimum_entropy_bits=round(-sum(p*log2(p) for p in [4/24,20/24]),8))
    (folder/'case.json').write_text(json.dumps(result,indent=2)+'\n')
    (folder/'certificates.json').write_text(json.dumps(trees,indent=2)+'\n')
    print('word cover',totals)

if __name__=='__main__':compute(sys.argv[1],Path(sys.argv[2]))

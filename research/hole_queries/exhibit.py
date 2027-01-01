"""Verify four complete native tables and issue actual policies for each U."""
import sys
from collections import defaultdict
from itertools import combinations, combinations_with_replacement
from native import read, save, run, targets, CASES, worlds
from views import union, bits, trie, maximal
from cuts import cover, analyze, levels
from slots import demand, count

def plans(node,root=True):
    # Produce one decision per support. Terminal leaves can be traced to a route.
    if isinstance(node,int):
        return {node:None}
    choices={}
    for action,t in node.items():
        for subset,next_tree in plans(t,False).items():
            choices.setdefault(subset,(action,next_tree))
    options={s:choices[s] for s in maximal(choices)}
    if root:
        return [(s,options[s]) for s in cover(options)]
    pair={}
    for a,b in combinations_with_replacement(options,2):
        pair.setdefault(a|b,[(a,options[a]),(b,options[b])])
    return {s:pair[s] for s in maximal(pair)}

def retain_plan(paths):
    # One state before lock 1. At most two states per common action prefix.
    # Child 1 at lock 1 reserves a slot for SO. ST gets one slot from
    # each of children 0 and 1. Those slots split into four third messages.
    root=trie(paths)
    s=('S',127,15,4)
    t=('T',15,4)
    o=('O',127,15,4,6,6)
    lv=levels(paths,3)[1]
    allw=union(paths.values())
    assert allw==lv[s,t] and all(m!=allw for p,m in lv.items() if p!=(s,t))
    assert lv[s,o].bit_count()==19 and len(lv)==9
    solo={p:m for p,m in paths.items() if p[:2]==(s,t)}
    pair={p:m for p,m in paths.items() if p[:2] in ((s,t),(s,o))}
    costs=demand(root[s][t])
    print('ST alone, coverage by third messages', [count(costs,i) for i in range(1,6)])
    print('ST alone, coverage by memory states', [count(demand(trie(solo),i),2) for i in (1,2,3)])
    assert [count(costs,i) for i in range(1,6)]==[19,25,29,33,34]
    assert count(demand(trie(solo),2),2)==33 and count(demand(trie(solo),3),2)==34
    assert count(demand(trie(pair),2),2)==34
    def units(child):
        choices={}
        for action,v in child.items():
            for w,plan in plans(v,False).items():
                choices.setdefault(w,(action,plan))
        return [(w,choices[w]) for w in maximal(choices)]
    # The two possible ST messages each carry two third choices.
    for stack in combinations(units(root[s][t]),4):
        m=union(x[0] for x in stack)
        rest=list(bits(allw & ~m))
        if rest!=[58,59,78,89]:
            continue
        for v,plan in units(root[s][o]):
            if m|v==allw:
                print('ST groups', [list(bits(x[0])) for x in stack], 'SO rescues',rest)
                a,b=stack[:2],stack[2:]
                y,z=union(x[0] for x in a),union(x[0] for x in b)
                return [(y,(s,[(y,(t,a))])),(z|v,(s,[(z,(t,b)),(v,(o,[ (v,plan) ]))]))]
    raise AssertionError('missing witness')

def follow(tree,xy):
    path=[]
    while tree:
        action,tree=next(policy for mask,policy in tree if mask>>xy & 1)
        path.append(action)
    return tuple(path)

def route_to_seam(after,moves):
    path=[]
    digs=0
    for piece,b,key in moves:
        delta=sum(v.bit_count() for v in b)-sum(v.bit_count() for v in after)
        assert delta%10 in (3,4)
        path.append((piece,*b))
        digs+=delta%10==3
        if digs==3:
            return tuple(path)
        after=b
    raise AssertionError('incomplete route')

def inspect(tag,u,paths):
    lv,(v,k,r,one,forget,upfront,masks)=analyze(paths,3)
    t=trie(paths)
    costs=demand(t)
    assert r==costs[union(paths.values())] and one==count(costs,2)
    tree=plans(t)
    assert len(tree)==r
    print(tag,u,'pairs',v,'paths',len(paths),'levels',k,'first messages',r,
          'one bit',one,'forget',forget)
    if tag=='fork' and u=='Z':
        assert k==[2,4,4,4] and (r,v,one)==(3,9,8)
        first={w:{p[0] for p,x in lv[0].items() if x>>w&1} for w in (16,36,53,56)}
        assert first[16]=={('Z',525,520,512,768,768)}
        assert first[36]==first[53]=={('S',519,514,512,768,768)}
        assert first[16].isdisjoint(first[56])
        assert all(sum(m>>q&1 for q in (36,53,56))<=1 for m in lv[1].values())
        for q in first:
            print(q,'first actions',sorted(first[q]))
        keep=set(maximal(paths.values()))
        assert {tuple(bits(x)) for x in keep}=={(15,16,61),(35,53),(36,63),(56,75)}
        pruned={p:m for p,m in paths.items() if m in keep}
        assert count(demand(trie(pruned)),2)==7
        for m in keep:
            keepers=[p for p,v in pruned.items() if v==m]
            if list(bits(m))!=[56,75]:
                assert len(keepers)==1
            else:
                assert len(keepers)==13
                assert sum(p[0] in first[36] for p in keepers)==8
                assert all(p[0] not in first[16] for p in keepers)
                assert all(p[1][1]==519 and (p[0][0]+p[1][0]) in ('SZ','ZS') for p in keepers)
        base=next(p for p,m in pruned.items() if list(bits(m))==[56,75] and
                  p[1]==('Z',519,514,512,768,768,256,768,512))
        rescue=next(p for p,m in paths.items() if list(bits(m))==[35] and p[:2]==base[:2])
        pruned[rescue]=paths[rescue]
        assert count(demand(trie(pruned)),2)==8
    if tag=='memory':
        assert list(lv[0])==[(('L',992),)] and k==[1,3,3,3] and r==2
        for xy in bits(union(paths.values())):
            second=memory_action(xy)
            assert lv[1][(('L',992),second)]>>xy&1
    if tag=='retain' and u=='I':
        tree=retain_plan(paths)
    if tag=='six' and u in 'ST':
        assert r==6 and k[:2]==[5,8]
        print('supports per first message',len(masks),'coverage by alphabet',
              [count(costs,i) for i in range(1,r+1)])
        assert all(union(int(masks[i],16) for i in row)!=union(paths.values())
                   for row in combinations(range(len(masks)),5))
    assert len(tree)==r
    for xy in bits(union(paths.values())):
        assert paths[follow(tree,xy)]>>xy&1
    return tree

def memory_action(xy):
    a,b=divmod(xy,10)
    if a!=4:
        return ('J',1008,16,48)
    if b>=8:
        return ('O',992,192,192)
    return ('O',992,768,768)

def desired(tag,u,xy,paths,tree):
    if tag=='memory':
        return next(p for p,x in paths.items() if p[1]==memory_action(xy) and x>>xy&1)
    if tag=='fork' and u=='Z':
        # Three first messages. Two start with the same S landing.
        group=next(g for g in ((15,16,61),(35,53),(36,63),(56,75)) if xy in g)
        return next(p for p,x in paths.items() if list(bits(x))==list(group))
    return follow(tree,xy)

def task(tag,pieces,holes,xy,u,prefix,end):
    pieces+=u
    n=len(pieces)%7
    pieces+=''.join(sorted(set('IJLOSTZ')-set(pieces[-n:]))) if n else ''
    pieces+='IJLOSTZ'
    assert all(len(set(pieces[j:j+7]))==7 for j in range(0,len(pieces),7))
    holes=holes+list(divmod(xy,10))
    while len(holes)<100:
        holes.append((holes[-1]+1)%10)
    assert all(a!=b for a,b in zip(holes,holes[1:]))
    return dict(tag=f'{tag}-{xy:02d}-{u}',pieces=pieces,garbage=''.join(map(str,holes)),keys=prefix+end)

def main(deep):
    zlist=targets()
    starts={tag:v for tag,*v in read('starts')}
    data=iter(read('found'))
    diagrams=[]
    tasks=[]
    checks=[]
    for tag,(game,k,index,w,us,h,left) in CASES.items():
        steps,pieces,holes,cards=starts[tag]
        p,saved,after,raw=zlist[tag]
        assert steps[-1][-1]==after and pieces[-6:]==w[1:] and holes[-3:]==h
        assert len(steps)==k and cards==saved+w[2:]
        paths={u:defaultdict(int) for u in us}
        keys={}
        total=0
        prefix=None
        for xy in worlds(h):
            name,label,opening,found,_,_=next(data)
            assert name==tag and int(label)==xy
            if prefix is None:
                prefix=opening
            assert prefix==opening
            expected=sorted([r,m] for r,at,rows in raw for pair,m in rows if pair==xy)
            got=[]
            for moves,ends in found:
                seq=route_to_seam(after,moves)
                got.append([[[piece,b] for piece,b,key in moves],sum(1<<us.index(u) for u,_ in ends)])
                for u,key in ends:
                    paths[u][seq]|=1<<xy
                    keys.setdefault((u,xy,seq),[m[2] for m in moves]+([key] if key else []))
            assert sorted(got)==expected,(tag,xy)
            total+=len(got)
        print(tag,'game',game,'lock',k,'z',index,'prefix ends',prefix[-1],
              'after',after,cards,'old',h,'native prefixes',total)
        for u,d in paths.items():
            if not d:
                print(tag,u,'empty')
                continue
            tree=inspect(tag,u,d)
            diagrams.append([tag,u,tree])
            seen={}
            for xy in bits(union(d.values())):
                seq=desired(tag,u,xy,d,tree)
                end=keys[u,xy,seq]
                # A common physical prefix is achievable with common button inputs.
                for i in range(1,len(seq)+1):
                    assert seen.setdefault(seq[:i],end[:i])==end[:i]
                if tag=='memory' or (tag=='fork' and u=='Z'):
                    if seq not in seen.get((),set()):
                        print(tag,u,'old',' '.join(end[:len(seq)]),'pairs',list(bits(d[seq])))
                        seen.setdefault((),set()).add(seq)
                if tag=='retain' and u=='I' and seq[1][0]=='O':
                    print('preserved alternative',xy,*end[:len(seq)])
                tasks.append(task(tag,pieces,holes,xy,u,prefix,end))
                checks.append((k,after,seq,left,cards,u))
            if tag=='fork' and u=='Z':
                good=next(p for p,m in d.items() if list(bits(m))==[56,75] and
                          p[1]==('Z',519,514,512,768,768,256,768,512))
                add=next(p for p,m in d.items() if list(bits(m))==[35] and p[:2]==good[:2])
                end=keys[u,35,add]
                assert end[:2]==keys[u,56,good][:2]
                print('dominated but useful',*end[:len(add)])
                tasks.append(task('extra',pieces,holes,35,u,prefix,end))
                checks.append((k,after,add,left,cards,u))
    assert next(data,None) is None
    save('diagrams',diagrams)
    if deep:
        save('replays',tasks)
        run('verify','replays','traces')
    locks=0
    for obj,copy,(label,trace,final),(k,after,seq,left,cards,u) in zip(
            tasks,read('replays'),read('traces'),checks,strict=True):
        assert obj==copy and obj['tag']==label and len(trace)==len(obj['keys'])
        assert trace[k-1][7]==0 and trace[k][1]==9 and trace[k][0]==100-left
        assert trace[k][2]==after+[0]*(15-len(after))
        assert trace[k][3:6]==[cards[0],cards[1],list(cards[2:]+u)]
        for j,(piece,*b) in enumerate(seq):
            assert trace[k+j][6]==piece
            assert trace[k+j+1][2]==b+[0]*(15-len(b))
        assert trace[k+len(seq)][0]==103-left and trace[k+len(seq)-1][0]==102-left
        assert final[0]==105-left and len(trace)<=k+6
        locks+=len(trace)
    print('from spawn',len(tasks),'locks',locks)

if __name__=='__main__':
    main(sys.argv[1:]==['deep'])

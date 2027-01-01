"""Share each abstract controller across all contexts of the same root type."""
import json
import lzma
import sys
from machine import load,controller
from graph import bits
from player import follow,load_book

def intern(p,exact,types,decoder,lookup,output):
    labels={}
    concrete={}
    mapping={}
    for path in sorted(p.ids,key=len,reverse=True):
        if path in p.d:
            k=t=p.d[path]
        else:
            k=tuple(sorted((a,concrete[q]) for a,q in p.nxt[path].items()))
            t=tuple(sorted({labels[q] for q in p.nxt[path].values()}))
        v=labels[path]=types.setdefault(t,len(types))
        i=concrete[path]=exact.setdefault(k,len(exact))
        assert mapping.setdefault(p.codes[3][path],v)==v
        if i==len(lookup):
            lookup.append(v)
            output.append(p.d.get(path))
            if path not in p.d:
                options={}
                for a,u in k:
                    options.setdefault(str(lookup[u]),(a,u))
                decoder[str(i)]=options
        assert lookup[i]==v
    assert len(mapping)==len(set(mapping.values()))
    return mapping,labels[()],concrete[()]

def build(table):
    exact,types={},{}
    lookup,output=[],[]
    decoder,programs,contexts={},{},{}
    book=dict(type=lookup,output=output,decoder=decoder,programs=programs,contexts=contexts)
    checked=calls=same=0
    for row,p,opt,(one,two) in load(table):
        ref='/'.join(map(str,row[:4]))
        mapping,root,concrete=intern(p,exact,types,decoder,lookup,output)
        assert ref not in contexts
        contexts[ref]=concrete
        if str(root) not in programs:
            entries=[]
            for m,mask in two[-1].items():
                # Pick the smallest memory budget separately for each optimum.
                single=m in one[-1]
                selected=one[-1][m] if single else mask
                code,steps=controller(p,4,1 if single else 2,selected)
                assert max(slot for v,slot in steps)==int(not single)
                instructions={}
                for (v,slot),(_,edges) in steps.items():
                    if edges:
                        instructions[f'{mapping[v]}:{slot}']=[(a,mapping[b],s) for a,b,s in edges]
                entries.append((m,instructions))
            programs[str(root)]=entries
        else:
            same+=1
        variants=programs[str(root)]
        assert tuple(x[0] for x in variants)==opt
        for j,(m,_) in enumerate(variants):
            assert max(int(key.split(':')[1]) for key in variants[j][1])==int(m not in one[-1])
            for xy in bits(m):
                trace,leaf=follow(book,ref,xy,j)
                path=tuple(a for a,_,_ in trace)
                assert p.d[path]==leaf and leaf>>xy&1
                calls+=len(trace)
                checked+=1
    print(table,'contexts',len(contexts),'root types',len(programs),'reuse',same)
    print('programs',sum(map(len,programs.values())),'instructions',
          sum(len(rows) for variants in programs.values()for m,rows in variants))
    print('exact states',len(lookup),'type states',len(types),'decoder pairs',sum(map(len,decoder.values())))
    print('positive tests',checked,'locks',calls)
    raw=json.dumps(book,separators=(',',':')).encode()
    dest='target/book-'+table+'.xz'
    with lzma.open(dest,'wb') as f:f.write(raw)
    assert json.loads(raw)==load_book(dest)
    print('json bytes',len(raw))

if __name__=='__main__':
    build(sys.argv[1])

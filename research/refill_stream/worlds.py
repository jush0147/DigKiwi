"""Two small promises on games sharing the first 42 locks from public opening 03."""
from pathlib import Path
import json
import lzma
import subprocess

# First letter was put in Hold by lock 42. The second letter is Current at 43.
BAGS={'six':'STZLIJO','twenty':'JSTIZLO'}
GOALS={'six':(103,2,3,1),'twenty':(127,16,16)}
WORLD={
'six':[
    ('837','I','56','24'),
    ('839','I','46','28'),
    ('873','I','23','24')],
'twenty':[
    ('890','I','583','353'), ('890','J','582','358'),
    ('891','I','753','256'), ('891','J','580','258'),
    ('892','I','581','152'), ('892','J','751','158'),
    ('893','I','625','056'), ('893','J','625','058'),
    ('895','I','028','371'), ('895','J','381','370')]
}
def cases(tag):
    return [(o,u,s)for o,u,x,y in WORLD[tag] for s in (x,y)]

def save(name,data):
    with open('target/'+name,'w') as f:
        for r in data:print(json.dumps(r,separators=(',',':')),file=f)

def read(name):
    with open('target/'+name) as f:yield from map(json.loads,f)

def invoke(exe,rows):
    payload=''.join(json.dumps(r)+'\n' for r in rows)
    result=subprocess.run(['target/release/'+exe],input=payload,capture_output=True,text=True)
    if result.returncode:raise RuntimeError(result.stderr[-600:])
    return list(map(json.loads,result.stdout.splitlines()))

def history():
    root=Path('../refill_three/evidence')
    with lzma.open(root/'alt-start.xz','rt')as f:
        _,pieces,holes,_=json.loads(next(f))
    with lzma.open(root/'alt-replays.xz','rt')as f:
        keys=json.loads(next(f))['keys']
    assert len(pieces)==49 and len(holes)==26 and holes[-4:]==[1,4,8,6]
    return pieces[:42],holes[:23],keys[:42]

def replay_task(tag,i,moves):
    pieces,holes,keys=history()
    o,u,s=cases(tag)[i]
    pieces+=BAGS[tag]+u+''.join(sorted(set('IJLOSTZ')-{u}))+'IJLOSTZ'
    holes+=list(map(int,o+s))
    while len(holes)<100:holes.append((holes[-1]+1)%10)
    assert all(len(set(pieces[j:j+7]))==7 for j in range(0,len(pieces),7))
    assert all(a!=b for a,b in zip(holes,holes[1:]))
    return dict(tag=f'{tag}-{i}',pieces=pieces,garbage=''.join(map(str,holes)),keys=keys+moves)

def native(tag):
    bag=BAGS[tag]
    # Key is ordinary board, visible rows, top hole, piece, require dig.
    db={}
    def fill(request):
        missing=sorted(set(request)-set(db))
        if not missing:return
        for row,pairs in zip(missing,invoke('refill-stream',missing),strict=True):
            db[row]=[(tuple(v),buttons) for v,buttons in pairs]
    fill([((103,),3,8,p,False)for p in bag[:2]])
    roots=[(p,bag[1-i],b,('H' if i==0 else '')+buttons)
           for i,p in enumerate(bag[:2]) for b,buttons in db[(103,),3,8,p,False]]
    save(tag+'-roots',roots)
    worlds=cases(tag)
    layer=[(i,j,held,b,[]) for i in range(len(worlds)) for j,(_,held,b,_)in enumerate(roots)]
    for t in range(len(worlds[0][2])+3):
        tasks=[]
        for i,j,held,b,path in layer:
            o,u,s=worlds[i]
            cur=(bag[2:]+u)[t]
            for p in sorted({cur,held}):
                tasks.append((i,j,cur if p==held else held,path,(b,9-t,int((o+s)[t]),p,True),p!=cur))
        fill(q for *_,q,_ in tasks)
        layer=[(i,j,h,v,path+[[q[3],v,('H' if swap else '')+key]])
               for i,j,h,path,q,swap in tasks for v,key in db[q]]
    save(tag+'-moves',([q,db[q]] for q in sorted(db)))
    save(tag+'-paths',([i,j,path]for i,j,h,b,path in layer))
    print(tag,len(roots),'native closures',len(db),'winning paths',len(layer),flush=True)

if __name__=='__main__':
    for tag in BAGS:native(tag)

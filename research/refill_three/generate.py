"""Rebuild the reachable opening and enumerate each of the 81 new hole pairs."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
sys.path[:0]=['../hole_queries','../sixth_preview','../one_pause']
from native import run, save, read, worlds
from examples import opening

SOURCE=[3,645,77,[103],"JTSLZIO",[4,8,6],"IJLOSTZ"]
INDEX=39

ALT=[3,2382,77,[103],"LSITOJZ",[4,8,6],"IJLOSTZ"]

def generate(second=False, rival=False):
    source,index,tag=(ALT,23,'alt-') if second else (SOURCE,INDEX,'')
    if rival:index,tag=48,'rival-'
    def path(name):return tag+name
    save(path('request'),[source])
    run('sixth-preview',path('request'),path('compact'))
    _,_,us,roots,cost=next(read(path('compact')))
    p,saved,after,_=roots[index]
    a,i,left,b,w,h,u=source
    steps,pieces,holes,cap=opening(a,43,False)
    assert cap==b and pieces[-7:]=='OTJSZIL' and steps[-1][3]
    assert len(holes)==103-left and holes[-3:]==h
    assert us==u and not cost['upper'] and (p,saved,after)==(('L','S',[999,512] if rival else [103,7,4]) if second else ('J','T',[103,7,1]))
    pieces=pieces[:-7]+w
    steps.append([3,h[0],p,p!=w[1],b,False,after])
    cards=saved+w[2:]
    save(path('start'),[[steps,pieces,holes,cards]])
    rows=[[str(xy),steps,cards,us,h+list(divmod(xy,10)),left] for xy in worlds(h)]
    def check(i):
        file=tag+f'part{i}'
        save(file,rows[27*i:27*i+27])
        run('witness',file,file+'.out')
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(check,range(3)))
    save(path('native'),(r for i in range(3) for r in read(tag+f'part{i}.out')))
if __name__=='__main__':
    generate(sys.argv[1:] in (['alt'],['rival']),sys.argv[1:]==['rival'])

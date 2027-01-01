"""One question per lock with a fixed program, and a separate physical decoder."""
import argparse
import json
import lzma
from pathlib import Path


def load_book(src):
    with lzma.open(src,'rt') as f:
        return json.load(f)


def decision(program, state, slot, xy):
    options=program[f'{state}:{slot}']
    # First mask is the sole question. One choice needs no access to xy.
    side=int(len(options)==2 and not ((options[0][0]>>xy)&1))
    _,dest,slot=options[side]
    return dest,slot


def follow(book,ref,xy,which=0):
    # which is fixed before looking at xy. No membership pretest.
    start=book['contexts'][ref]
    state=book['type'][start]
    abstract=state
    mask,program=book['programs'][str(state)][which]
    slot=0
    node=start
    path=[]
    while book['output'][node] is None:
        dest,slot=decision(program,abstract,slot,xy)
        action,node=book['decoder'][str(node)][str(dest)]
        abstract=dest
        assert book['type'][node]==abstract
        path.append((tuple(action),dest,slot))
    return path,book['output'][node]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('table',choices=['routes','cases'])
    p.add_argument('ref',help='file/lock-or-order/z/U, e.g. 3/535/15/L')
    p.add_argument('xy',type=int,help='fourth and fifth column, zero-based, e.g. 02')
    p.add_argument('--which',type=int,default=0)
    a=p.parse_args()
    book=load_book(Path(__file__).resolve().parent/'evidence'/('book-'+a.table+'.xz'))
    if a.ref not in book['contexts'] or not 0<=a.xy<=99:
        p.error('need a live context and 0 <= xy <= 99')
    try:
        trace,out=follow(book,a.ref,a.xy,a.which)
    except IndexError:
        p.error('invalid program index')
    for j,(act,v,s) in enumerate(trace,1):
        print(j,act[0],list(act[1:]),'type',v,'slot',s)
    print('continuation exists' if out>>a.xy&1 else 'outside this plan')

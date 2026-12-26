"""Grounded upper bounds, with six remaining geometric paths exported for Stacker."""
import sys
import json
from functools import cache
sys.path.insert(0, '../double_return')
from ceiling import choose, move, pieces

holes = (2,4,7,1,5,7,1)
board = (1019,1001,768,512)

def check(start, goal, word, holes=holes, board=board, hold="I"):
    print(start, 'target', goal, 'word', word)
    states = {(board, hold, 0)}
    for i, symbol in enumerate(word):
        nxt = set()
        for cap, held, d in states:
            for cur in pieces if symbol == '*' else symbol:
                for p, h in choose(cur, held):
                    for dig in (True,False):
                        if not i and dig != (start == 'D'):
                            continue
                        if not dig and i-d == 2:
                            continue
                        for child in move(cap, holes[d], p, dig):
                            assert d+dig < goal, (start,i,cap,p,child)
                            nxt.add((child,h,d+dig))
        if i+1==len(word):
            if start=='D':
                assert all(d==goal-1 and b[0]&2 for b,h,d in states)
                print("all blocked above column 1:",len(states))
            else:
                assert all(d==5 and h=='O' and b[0]&192 for b,h,d in states)
                print("all Hold O and blocked in {6,7}:",len(states))
        states = nxt
        print(i+1, symbol, len(states), sorted(set(d for _,_,d in states)),flush=True)
    assert not states

four = (4,3,9,8,6,1)


@cache
def save(b,hold,d,n):
    if d==5:
        return [()]
    word='TZLJISO'
    out=[]
    for p,h in choose(word[d+n],hold):
        for dig in (False,True):
            if (dig and d+n==0) or (not dig and n==2):
                continue
            for z in move(b,four[d],p,dig):
                for tail in save(z,h,d+dig,n+(not dig)):
                    out.append(((b,p,z,four[d],dig),)+tail)
    return out


if __name__=='__main__':
    check('P', 6, 'JLSITOOS')
    check('D', 7, 'JLSITO***')
    check('D', 6, 'TZLJIS**', four, (999,997), 'O')
    paths = sorted(save((999,997),'O',0,0))
    print('P target 5 word TZLJISO',len(paths),'grounded paths')
    assert len(paths)==6
    with open('target/six','w') as f:
        for path in paths:
            print(json.dumps(path,separators=(',',':')),file=f)

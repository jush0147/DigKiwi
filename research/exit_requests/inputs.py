"""Only public observations. No future pieces or holes from these games."""
import json,sys
sys.path.insert(0,'../multi_return')
from history import games

def case(label,o):
    g=o['garbage_rows']
    h=''.join(str((1023^q).bit_length()-1) for q in o['rows'][:g][::-1])
    assert all(a!=b for a,b in zip(h,h[1:]))
    assert all(v==1023^(1<<int(c)) for v,c in zip(o['rows'][:g][::-1],h,strict=True))
    b=o['rows'][g:]
    while b and not b[-1]:b.pop()
    t=o['locked']
    tape=o['current']+''.join(o['next'])
    used=tape[-(t%7):] if t%7 else ''
    bag=''.join(p for p in 'IJLOSTZ' if p not in used)
    assert len(used)+len(bag)==7 and len(tape)==6
    return [label,h,b,o['hold']+tape,bag,o['remaining']]

def inputs():
    for name,i,game in games():
        for t,r in enumerate(game):
            o=r['observation']
            if o['hold'] and 3<=o['garbage_rows']<=5 and o['remaining']>=18:
                a=case([name,i,t],o)
                if len(a[2])<=6:yield a
    yield case(['Astra1',11,97],json.load(open('case11.json'))['raw'])

if __name__=='__main__':
    with open('target/extra','w') as out:
        for i,a in enumerate(inputs()):
            print(json.dumps(a,separators=(',',':')))
            tag,h,b,t,c,left=a
            if len(h)<=4 and len(b)<=2 and t.count('I')<=2 and len(set(t[:3]))<=2:
                print(json.dumps([i,h,b,t,c,left]),file=out)

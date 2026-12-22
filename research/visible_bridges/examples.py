"""Check classifications for 10 excluded columns and ordered source triples.
Emit two reachable constructions as complete replay requests."""
from itertools import product
from collections import Counter
import json,lzma
from pathlib import Path
from construct import digs
P='IJLOSTZ'
def hit(a,b,c,h):
    pair=''.join(sorted(a+b))
    if pair in ['II','IJ','IL','IT','JL']:return True
    if pair in ['IO','IS','IZ'] and c=='I':return True
    if pair=='IS' and h=='1' and c in 'JLTZ':return True
    if pair=='IZ' and h=='8' and c in 'JLST':return True
    if pair=='JZ' and h=='9' and c=='L':return True
    if pair=='LS' and h=='0' and c=='J':return True
    return False
def prefixes():
    with lzma.open('../bag_certificates/trial.xz') as f:
        games=0
        for line in f:
            r=json.loads(line)
            if 'status' in r:games+=1
            elif games==16 and r['observation']['locked']<9:
                key={'Right':'r','Left':'l','Rot180':'2','CW':'>','CCW':'<','SD':'v','HD':'!','Hold':'H'}
                yield ''.join(key[k] for k in r['decision']['inputs'])
def main():
    alphabet='0123456789'
    table={(p,h):path for p,h,path in map(str.split,open('target/pair.txt'))}
    direct={(a+b,str(x)+str(y)) for a,x,cs,_ in digs((0,0,0)) for b,y,_,_ in digs(cs) if x!=y}
    assert direct<=table.keys()
    out=Counter()
    with open('target/class.csv','w') as f:
        print('held,current,next,excluded,native,straight,missing',file=f)
        for a,b,c in product(P,repeat=3):
            pairs=[a+b,a+c,b+a,b+c]
            for h in alphabet:
                test=[x+y for x in alphabet for y in alphabet if x!=h and x!=y]
                miss=[xy for xy in test if not any((p,xy) in table for p in pairs)]
                straight=sum(any((p,xy) in direct for p in pairs) for xy in test)
                assert hit(a,b,c,h)==(not miss)
                out['all']+=1
                out['K']+=int(not miss)
                out['D']+=int(straight==81)
                print(a,b,c,h,81-len(miss),straight,' '.join(miss),sep=',',file=f)
    print(len(table),len(direct),dict(out))
    print('JL edges unavailable by straight descent for either order')
    print([(h,table['JL',h] if ('JL',h) in table else table['LJ',h]) for h in sorted({h for p,h in table})
          if ('JL',h) not in direct and ('LJ',h) not in direct])
    with open('target/starts.jsonl','w') as f:
        def save(n,pieces,holes,script):
            print(json.dumps(dict(n=n,pieces=pieces,holes=holes,path=script)),file=f)
        # A. The final I is in Hold. The top hole is excluded.
        p='OILSZTJLSTIJOZ'
        script='H<rrr!2l!<lll!>rrrr!<rr!>rrrr!Hll!Hlll<!H>!Hrr<!'
        for x in alphabet:
            if x=='6':continue
            key=next(m for a,i,b,m in digs((64,0,0)) if a=='I' and str(i)==x)
            save(1,p,'721868156'+x,script+'H'+key)
        # B. Fixed first 15 locks, ending with Hold T and Current I.
        p='LOSTJZIIJLOSTZLJIOSTZ'
        script=''.join(prefixes())+'ll!>llll!H<r!>rrrr!<lll!2rrr!'
        for x,y in product(alphabet,repeat=2):
            if x=='8' or x==y:continue
            for order,first,second in [('IT','','H'),('TI','H','H')]:
                if (order,x+y) in direct:
                    for a,i,b,m in digs((0,0,0)):
                        if a==order[0] and str(i)==x:
                            tail=next((k for q,j,_,k in digs(b) if q==order[1] and str(j)==y),None)
                            if tail:break
                    save(2,p,'9784215818'+x+y,script+first+m+second+tail)
                    break
            else:raise AssertionError()
if __name__=='__main__':main()

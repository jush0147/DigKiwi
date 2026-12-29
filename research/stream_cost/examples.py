"""Verify the post hoc period by hand-specified residuals, then compare exact DPs."""
from oracle import forms,odd,slots,brute,pieces
from tapes import read
from pathlib import Path
import json,sys,subprocess

def sign(a):
    return (a&341).bit_count()-(a&682).bit_count()
def compare(w,q):
    answer=[]
    for mode in range(2):
        a=list(map(int,subprocess.check_output([sys.argv[1],str(mode)],input=f'{w} {q}\n',text=True).split()))
        if len(w)<10:assert a==brute(w,q,mode)
        answer.append(a)
    return dict(area=answer[0],both=answer[1])

w='026848262408'
q='OITSZLJOSIZJLT'
assert set(w)<=set('02468') and all(x!=y for x,y in zip(w,w[1:]+w[:1]))
assert all(set(q[k:k+7])==set(pieces)for k in (0,7))
floor={p:min(sum(map(sign,f)) for h in range(0,10,2)for f in forms[p,h])for p in pieces if p!='O'}
assert floor==dict(I=3,T=-1,S=-1,Z=-1,J=1,L=1)
price={p:7-k for p,k in floor.items()}|{'O':0}
assert sum(price.values())==40
for row in range(1024):
    assert abs(sign(row))<=odd(row)
    for x in range(10):
        assert abs(odd(row)-odd(row^(1<<x)))<=1
a=(0,0,0)
spent=0
steps=[]
for p,h,f in zip(q.replace('O',''),map(int,w),[
    (1,1,1),(14,0,0),(96,32,0),(768,512,0),(16,24,0),(256,768,0),
    (6,2,0),(64,64,64),(12,8,0),(16,48,0),(7,0,0),(896,0,0)
],strict=True):
    assert f in forms[p,h] and all(not(i&j)for i,j in zip(a,f))
    a=tuple(i|j for i,j in zip(a,f))
    delete=len(steps)+1 in (5,8,10,12)
    cost=10-a[0].bit_count() if delete else 0
    spent+=cost
    steps.append(dict(piece=p,hole=h,residual=f,occupied=a,delete=delete,cost=cost,spent=spent))
    if delete:a=a[1:]+(0,)
assert spent==4 and not any(a)
v=compare((w*9)[:100],q*15)
for d in range(1,101):
    assert 7*d<=15+sum(price[p]for p in (q*15)[:v['both'][d-1]+1])
    if d%12==0:assert v['area'][d-1]==14*(d//12)-1
assert v['area'][-1]==116 and v['both'][-1]==124
small=compare('060','JOLIST')
assert small==dict(area=[1,2,4],both=[1,2,5])
data=Path(__file__).resolve().parent.parent/'neon_baseline/results/15818451016100473251.jsonl.gz'
h,p,t=read(data)
flux=compare(h,p)
assert all(i<=j<=k for i,j,k in zip(flux['area'],flux['both'],t))
print(json.dumps(dict(period=w,source=q,steps=steps,imbalance=floor,price=price,
                      repeated=v,tiny=small,flux=dict(flux,actual=t)),indent=1))

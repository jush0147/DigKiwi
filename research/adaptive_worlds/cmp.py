import sys,io,contextlib
sys.argv=['x','one']; src=open('replay.py').read().split("rules={")[0]
exec(src)
import gzip
tr={}
for l in open('trace.txt'):
    if l.startswith('T,'): _,s,k,rem,n,a,b=l.strip().split(','); tr[int(k)]=(int(n),a==b)
heads=[l.split(',')[1] for l in gzip.open('one/880003.gz','rt')]
bad=0
for k,(s,X,B,_,_) in zip(heads,rows):
    if X is None: continue
    a,n=adaptive(X,B,2,96,10); f=fixed(X,B,48)[0]; e=tr[int(k)]
    ok=e==(n,a==f); bad+=not ok; print(k,n,a==f,e,'' if ok else 'DIFF')
print('bad',bad)

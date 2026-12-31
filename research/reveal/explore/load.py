import gzip,json,numpy as np
pc=lambda x: bin(x).count('1')
def exam212():
    X='even/research/even/exam/'; E={}
    for l in gzip.open(X+'prices.csv.gz','rt'):
        h,*r=l.strip().split('|')[0].split(';'); s,t=h.split(',')[:2]; E[s,int(t)]=[np.array(x.split(',')[1:],float)/1000 for x in r]
    for l in gzip.open(X+'boards.tsv.gz','rt'):
        s,t,v,o=l.rstrip('\n').split('\t'); k=(s,int(t)); yield k,json.loads(o),[tuple(float(y) if i==3 else int(y) for i,y in enumerate(x.split(','))) for x in v.split(';')],E[k]
def lucky():
    P='lucky/'; C={}
    for l in open(P+'prices.tsv'):
        v=l.rstrip('\n').split('\t'); C[v[0],int(v[1])]=[np.array([float(y) for y in x.split(';')[4].split(',')])/1000 for x in v[4:]] if len(v)>5 else []
    for l in open(P+'picks-all.tsv'):
        s,t,v,o=l.rstrip('\n').split('\t')[:4]; k=(s,int(t)); yield k,json.loads(o),[tuple(float(y) if i==3 else int(y) for i,y in enumerate(x.split(','))) for x in v.split(';')],C[k]
def kinds(o,v):
    g=o['garbage_rows']; n0=sum(pc(r) for r in o['rows'][g:]); return ['dig' if x[2] else 'put' if pc(x[0])==n0+4 else 'clear' for x in v]

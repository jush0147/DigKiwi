import csv,numpy as np
S='d/112/research/legal_limit/small/'
for g in('iIVO','IVTO','VOJL'):
    L=[l.strip() for l in open(S+f'c-{g}.txt')]; e=[float(x) for x in L[2].split('[')[1].split(']')[0].split(',')]
    C={}
    for l in L[3:]:
        r=l.split(',')
        if float(r[3])==0: continue
        xs=[100]+e; ys=[float(r[5])]+[float(x) for x in r[10:]]
        o=np.argsort(xs); u={x:np.interp(x,np.array(xs)[o],np.array(ys)[o]) for x in(95,96,97)}
        C[r[0],int(r[1])]=(float(r[8]),u)
    W={}
    for l in open(S+f'w-{g}.txt'):
        r=l.strip().split(',')
        if len(r)==7:
            try: W[r[0],int(r[1])]=float(r[4])-100
            except ValueError: pass
    print(g,'min',sorted((round(v[0],2),k) for k,v in C.items())[:4])
    print('  near u .43-.53 total bias',sorted((v[0],k,round(v[1][96],3)) for k,v in C.items() if .43<v[1][96]<.53))
    print('  net cap',[(k,'u96 %.3f'%C[k][1][96],'cap %.2f nocap %.2f net %.2f'%(C[k][0],W[k],C[k][0]-W[k])) for k in W if k in C])

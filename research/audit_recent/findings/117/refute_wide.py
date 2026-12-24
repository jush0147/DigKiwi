import subprocess as sp, gzip, csv, io, numpy as np, itertools
g=lambda x:list(csv.DictReader(io.StringIO(gzip.decompress(sp.run(['git','-C','/home/user/digkiwi','show',x],capture_output=True,check=True).stdout).decode())))
for lab,x in (('5000 seeds, 4 families','36c561fc:research/paired_eval/results/games_20000.csv.gz'),('5000 seeds, wide family','origin/research/convert-v2-paired-eval-5000:research/convert_paired_eval/results/games_15000.csv.gz')):
    R=g(x); D={}; H={}
    if '4 fam' in lab: print(list(R[0]))
    for q in R:
        if q['status']=='finish': D.setdefault(q['strategy'],{})[q['seed']]=float(q['pieces']); H.setdefault(q['strategy'],{})[q['seed']]=(q.get('paths_hash'),0)
    s=sorted(set.intersection(*[set(v) for v in D.values()])); X={k:np.array([v[i] for i in s]) for k,v in D.items()}; pass
    print(lab,len(s),{k:(round(v.mean(),2),round(v.std(ddof=1),2)) for k,v in X.items()})
    for a,b in itertools.combinations(X,2):
        p,q=X[a],X[b]; r=np.corrcoef(p,q)[0,1]; e=1.96/len(s)**.5
        u,v=p<=np.percentile(p,5),q<=np.percentile(q,5)
        print('  %s x %s r %.3f [%.3f, %.3f] identical games %d | both best 5%%: %d vs chance %.1f'%(a,b,r,np.tanh(np.arctanh(r)-e),np.tanh(np.arctanh(r)+e),sum(H[a][i][0]==H[b][i][0] and H[a][i][0] is not None for i in s),(u&v).sum(),u.sum()*v.sum()/len(s)))

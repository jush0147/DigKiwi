import csv,glob,re,numpy as np
R='WORK/audit/113/batch/research/batch/results'
out={}
for n in sorted({re.sub(r'-\d+$','',p.split('/')[-2]) for p in glob.glob(R+'/dev-*/games.csv')}):
    v=np.array([[float(x) for x in r] for f in glob.glob(f'{R}/{n}-*/games.csv') if re.fullmatch(re.escape(n)+r'-\d+',f.split('/')[-2]) for r in csv.reader(open(f))])
    if v.shape[1]!=16: continue
    v=v[np.argsort(v[:,0])]; out.setdefault((len(v),v[0,0],v[-1,0]),[]).append(v[:,5::2])
for k,q in out.items():
    m=np.mean(q,0); print(k,len(q),'arms: mean',m.mean(0).round(3),'t',(m.mean(0)/(m.std(0,ddof=1)/len(m)**.5)).round(1))

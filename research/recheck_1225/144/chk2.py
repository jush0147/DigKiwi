import io,contextlib,itertools
with contextlib.redirect_stdout(io.StringIO()): exec(open('../../../out144/chk.py').read())
def xm(A,B): return np.mean(A*B)
combs=[c for c in itertools.combinations(range(0,60,10),3) if 0 in c]
def V(js,k): return st(np.array([sum(R[kk][j] for j in js) for kk in pk]),30)[1][:,k]
for k in(0,1):
  pr=np.mean([V(c,k)*V([j for j in range(0,60,10) if j not in c],k) for c in combs],0)
  p0=(v1[ii,k]*v2[ii,k]); 
  allp=v1[:,k]*v2[:,k]
  print('10/20'[k*3:][:2],'V2 E[dv^2]',end=' ');ci('',lambda i:np.sqrt(max(pr[i].mean(),0)));
  # W16 second half only, blocks 4-7 split, no selection bias
  A=st(np.array([B[q][4]+B[q][5] for q in pk]),128)[1][:,k];C=st(np.array([B[q][6]+B[q][7] for q in pk]),128)[1][:,k]
  ci('W16 rms dv on 64 (2nd half split)',lambda i:np.sqrt(max((A*C)[i].mean(),0)))
  ci('ratio of rms',lambda i:np.sqrt(max(pr[i].mean(),0)/(A*C)[i].mean()))
  print('mean outcome variance V2',z[3][:,k].mean(),'W16 same boards',st(H2,256)[3][ii,k].mean())
k=1;M=s*z[0][:,1];D=s*z[1][:,1];G=w1*M+w2*D;h=oth*G*g
print('switch log per game',h.mean(),'se',h.std(ddof=1)/8,'z',h.mean()/(h.std(ddof=1)/8))
L=[np.exp(np.delete(h,j).mean()) for j in range(64)];print('LOO',min(L),max(L))
print('favourite-only policy vs all wider vs all other: wider-other G',G.mean(),'fav-other', (np.where(oth,-G,G)).mean())
print('threshold |v1| of top 64',np.sort(-abs(v1[:,1]))[63], 'share of positions', 64/tried)
print('screens',np.mean([abs(float(S[q].split(',')[3])) for q in pk]))

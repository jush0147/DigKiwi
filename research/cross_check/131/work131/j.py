import csv,statistics as s,os
W=os.path.dirname(os.path.abspath(__file__));G={}
for r,p,h,n in csv.reader(open(W+'/o_joker.csv')): G.setdefault(r,{})[p]=int(n)
L=lambda f:{l.replace('-',',').split(',')[0]:int(l.split(',')[-1]) for l in open(W+'/'+f)}
re=L('600-0.csv');an=L('600-3.csv');lo=L('loose.csv');K=list(lo);print(list(G))
print('real same data?',sum(G['real'][k]!=re[k] for k in K))
def m(d): x=s.mean(d);h=1.96*s.stdev(d)/200**.5;return round(x,2),round(x-h,2),round(x+h,2)
for r in G:
  if r.startswith('JOKER') and len(G[r])==200: print(r,m([re[k]-G[r][k] for k in K]))
J=[r for r in G if r.startswith('JOKER')];b=min(J,key=lambda r:s.mean(G[r].values()));print(b)
print('type first share',s.mean(re[k]-G[b][k] for k in K)/s.mean(re[k]-lo[k] for k in K),'movement after type',m([G[b][k]-an[k] for k in K]),'joker-loose',m([G[b][k]-lo[k] for k in K]))

import sys,json
E='/home/user/digkiwi-even/research/even'; sys.argv=[E+'/lucky_exam.py','../lucky/prices.tsv','../lucky/luck-picks.tsv']
src=open(E+'/lucky_exam.py').read().replace('os.path.dirname(os.path.abspath(__file__))','E'); exec(src)
json.dump({n:{f'{k[0]}|{k[1]}':[float(G[n,h][k]) for h in (1.35,0.)] for k in G[n,1.35]} for n in info},open('luck.json','w'))

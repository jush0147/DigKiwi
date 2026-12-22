"""First call after a true return, separately from the growth of information."""
import lzma,json,csv
def main():
    games={};seq={}
    with lzma.open('obs.xz','rt') as f:
        for l in f:
            x=json.loads(l)
            if 'status' in x:
                games[x['seed']]=seq;seq={}
            else:
                o=x['observation']
                seq[o['locked']]=(o['garbage_rows'],o['remaining'])
    def true_return(r):
        seq=games[r['seed']]
        i=int(r['lock'])
        return i>0 and seq[i][0]==9 and seq[i-1][0]<9 and seq[i][1]==seq[i-1][1]
    a=list(csv.DictReader(open('events.csv')))
    print('all',len(games),sum(map(len,games.values())),sum(true_return(dict(seed=s,lock=i)) for s,g in games.items() for i in g))
    for t in ['159','161','0']:
        for m in ['Stock','Aligned','Joint']:
            v=[r for r in a if r['mode']==m and r['target']==t]
            if not v:continue
            g=[r for r in v if true_return(r)]
            print(t,m,'rows',len(v),'true',len(g),'games',len({r['seed'] for r in g}),'with hit',sum(int(r['checked'])>0 for r in g),
                  'all hits',sum(int(r['checked']) for r in g),'different',sum(int(r['different']) for r in g),
                  'nodes',sum(int(r['nodes']) for r in g))
    for m in ['Stock','Aligned','Joint']:
        g=[r for r in a if r['mode']==m]
        print(m,{k:sum(int(r[k]) for r in g) for k in ('checked','cold_nodes','cross','other','refill','different','hyp_to_known')})
if __name__=='__main__':main()

def paired():
    prod={(r['seed'],r['target']):int(r['prod_lock']) for r in csv.DictReader(open('../inc_fast_srs/blind_128.csv'))}
    data=list(csv.DictReader(open('events.csv')))
    true=set();prior=None;turns=[]
    with lzma.open('obs.xz','rt') as f:
        for line in f:
            x=json.loads(line)
            if 'status' in x:
                true.update((x['seed'],str(i)) for i in turns)
                prior=None;turns=[]
            else:
                o=x['observation']
                if prior and prior['garbage_rows']<9 and o['garbage_rows']==9 and prior['remaining']==o['remaining']:turns.append(o['locked'])
                prior=o
    for t in ('159','161'):
        aa,bb=[{(r['seed'],r['lock']):r for r in data if r['mode']==m and r['target']==t and int(r['lock'])<prod[r['seed'],t]} for m in ('Stock','Aligned')]
        for name,keys in [('all',aa.keys()&bb.keys()),('return',aa.keys()&bb.keys()&true)]:
            print('paired',t,name,len(keys),'games',len({k[0] for k in keys}))
            for r in (aa,bb):
                print(sum(int(r[k]['checked'])>0 for k in keys),'hits calls, counts',
                      {f:sum(int(r[k][f]) for k in keys) for f in ['nodes','expand','checked','different','hyp_to_known']})
if __name__=='__main__':paired()

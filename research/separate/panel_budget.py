"""Without using the JS solver, test a necessary condition on the same queries."""
import csv,sys
from budget import here,gzip,json,check,counts,pack,sub
def load(i):
    for line in gzip.open(here.parent/'return_path/blind'/f'{i:02}.jsonl.gz'):
        o=json.loads(line).get('observation')
        if o:yield dict(o,cur=o['current'],g=o['garbage_rows'],q=o['next'])
def run(folder):
    prev=None
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['game','turn','mode','pairs','inventory','rows','nonnegative','packed'])
    for row in csv.DictReader(open(folder+'/panel.csv')):
        i,t=int(row['game']),int(row['t'])
        if i!=prev:
            game=list(load(i))
            prev=i
        # Check that the unaltered historical continuation always packs.
        a,end=game[t+2],game[t+6]
        M=counts(a['rows'][a['g']:])
        N=counts(end['rows'][end['g']:])
        D=a['remaining']-end['remaining']
        holes=counts([1023^m for m in a['rows'][a['g']-D:a['g']]])
        diff=sum(M)+16-D-sum(N)
        assert diff%10==0 and diff>=0
        v=tuple(x+diff//10+h for x,h in zip(sub(N,M),holes,strict=True))
        free=[a['hold'],a['cur'],*a['q'][:3]]
        free.remove(end['hold'])
        assert pack(''.join(sorted(free)),v)
        _,_,_,n,_=check(t,row['mode'],6,game)
        assert int(row['hit'])<=int(row['loose'])<=n[-1]
        writer.writerow([i,t,row['mode'],*n])
        pack.cache_clear()
if __name__=='__main__':run(sys.argv[1])

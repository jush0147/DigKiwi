"""Report what crossed selection adds over one specified, fixed arm."""
from measure import *

def selection(src,dst):
    arms=json.loads((HERE/'design/plans.json').read_bytes())
    output={}
    data={name:np.zeros((len(arms),3,3)) for name in ARMS}
    for r in csv.DictReader((src/'worlds.csv').open()):
        data[r['arm']][int(r['case']),int(r['p']),int(r['h'])]=int(r['d24'])
    for x,y in [('shape','press'),('access','press'),('free','access')]:
        subset=[i for i,v in enumerate(arms) if v['arm'][ARMS.index(x)]!=v['arm'][ARMS.index(y)]]
        rows={n:data[n][subset] for n in (x,y)}
        info=pairing(rows,x,y)
        stats=output[x+'_or_'+y]={}
        for z in ['same','pieces','holes','neither','train2x2','grid_abs','three_abs']:
            diff=info['gain_'+z]-info['gain_fixed']
            stats[z]=estimate([arms[i]['i'] for i in subset],diff)
    (dst/'selection.json').write_text(json.dumps(output,indent=2)+'\n')
    for k,v in output.items():
        print(k)
        for tag in ['same','neither','train2x2','grid_abs']:
            r=v[tag];print(tag,*(round(n,3) for n in [r['mean'],*r['ci']]))
if __name__=='__main__':selection(*map(Path,sys.argv[1:]))

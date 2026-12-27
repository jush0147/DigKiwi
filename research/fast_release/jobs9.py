"""Build public queries. The solver has no access to tapes or realized suffixes."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
E=HERE.parent/'entry_debt'
sys.path.insert(0,str(E))
from release import R,packet,tape,rules,encode,PREV

def inputs(s,ev):
    items={}
    for i,v in enumerate(R.read(ev/'events.gz')):
        if not v:continue
        row=tape(s,i)[v['t']]
        o=row['observation']
        if o['garbage_rows']>=6:
            items[i]=packet(o,v['due'],row['decision'])
    return items

if __name__=='__main__':
    for j,s in enumerate([PREV/'blind',E/'blind']):
        items=inputs(s,s)
        dest=Path(sys.argv[1])
        (dest/f'old{j}').write_text(encode([*rules(),*items.values()]))
        (dest/f'idx{j}').write_text(' '.join(map(str,items)))
        if j==1:(dest/'hard').write_text(encode([*rules(),items[14]]))

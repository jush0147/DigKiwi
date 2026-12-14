"""Post-hoc within-run timing on the exact same eight public traces."""
from offline import *


def measure():
    rows=[]
    for i in range(1,9):
        pair=json.load(gzip.open(D/f'pair{i}.json.gz'))
        cut=pair['cut']
        result=json.loads(subprocess.check_output([BIN,str(cut['seed']),'shadow'],cwd=ROOT))
        assert result['log']==pair['source']['log']
        assert result['checks'][:len(cut['checks'])]==cut['checks']
        assert result['why']=='source' and result['tail_ns']>0
        rows.append({k:result[k] for k in ['seed','cpu_ns','wall','check_ns','tail_ns']})
    total={k:sum(v[k] for v in rows) for k in rows[0] if k!='seed'}
    print(total)
    return dict(rows=rows,total=total)


if __name__=='__main__':
    assert __debug__
    target=D/'shadow.json'
    assert not target.exists()
    target.write_text(json.dumps(measure(),indent=2)+'\n')

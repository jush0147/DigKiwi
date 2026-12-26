"""Extract positions after the same first three moves as #172."""
from pathlib import Path
import sys,json,csv,gzip,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
BASE=ROOT/'option_value'
sys.path.insert(1,str(ROOT/'stop_search'))
from inputs import rules,encode
from data import unseen,PIECES

def games():
    for i in range(64):
        event=json.loads(gzip.decompress((BASE/f'results/{i:02}.json.gz').read_bytes()))
        if event['t'] is None:continue
        after=json.loads(gzip.decompress((BASE/f'diagnostic/{i:02}.json.gz').read_bytes()))
        for (ix,pair),(n,forced) in zip(event['worlds'][1:],after,strict=True):
            assert ix==n
            ab=''.join(pair[0]['trace'][2][0]['next'][3:])
            k=event['menu']['match'][ab]
            if forced[k] is None:continue
            game=pair[k]
            root=game['trace'][0][0]
            o=game['trace'][3][0]
            assert game['trace'][:3]==forced[k]['trace'][:3]
            assert o==forced[k]['trace'][3][0]
            yield (i,ix),root,o,game,forced[k]

def packet(o,dug):
    # This is the only decision input. The last letter follows by exclusion.
    g=o['garbage_rows']
    assert o['hold'] and 1<=dug<=3 and g+dug>=8 and o['remaining']>=16-dug
    m=unseen(o)
    assert m.bit_count()==1
    src=o['hold']+o['current']+''.join(o['next'])+PIECES[m.bit_length()-1]
    assert set(src[1:])==set(PIECES)
    holes=''.join(str((1023^r).bit_length()-1) for r in o['rows'][:g][::-1])
    assert all(r.bit_count()==9 for r in o['rows'][:g])
    assert all(a!=b for a,b in zip(holes,holes[1:]))
    return (src,holes[:8-dug],dug,g,*o['rows'][g:],*[0]*g)

def cases():
    out={}
    for k,root,o,game,forced in games():
        out[k]=packet(o,root['remaining']-o['remaining'])
    assert len(out)==333
    return out

if __name__=='__main__':print(encode([*rules(),*cases().values()]),end='')

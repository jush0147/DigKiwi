"""Apply the landing comparison to historical spawns, not just dense random stacks."""
import argparse
import gzip
import json
from pathlib import Path
from subprocess import check_output
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent


def run(binary,out):
    results={}
    with ZipFile(HERE.parent/'reach/results/games.zip') as z:
        for arm in ['pivot','reach']:
            rows=[]
            skipped=0
            for i in range(144):
                lines=gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines()
                for t in range(1,161):
                    o=json.loads(lines[t])['observation']
                    g=o['garbage_rows']
                    if not 3<=g<=9 or any(o['rows'][g+6:]) or not o['hold']:
                        skipped+=1
                        continue
                    hole=o['rows'][g-1]^1023
                    assert hole.bit_count()==1
                    cap=sum(v<<(10*j) for j,v in enumerate(o['rows'][g:g+6]))
                    for p in dict.fromkeys((o['current'],o['hold'])):
                        rows.append((cap,hole.bit_length()-1,'IOTSZJL'.index(p)))
            data=''.join(json.dumps(v)+'\n' for v in rows)
            r=json.loads(check_output([binary,'input'],text=True,input=data))
            assert len(rows)==r['pairs']
            results[arm]=dict(r,skipped=skipped,states=144*160-skipped)
    out.write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('binary',type=Path)
    p.add_argument('out',type=Path)
    run(**vars(p.parse_args()))

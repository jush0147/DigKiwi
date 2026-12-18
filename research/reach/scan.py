"""How frequently does the first layer disagree with independent movement BFS?"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import json
from pathlib import Path
from zipfile import ZipFile

from access import check
from probe import calls


def compare(item):
    o,actual=item
    can=int(bool(check(o)))
    assert actual<=can
    return can


def run(folder,binary):
    result={}
    mismatches=[]
    with ZipFile(folder/'games.zip') as z, ProcessPoolExecutor(4) as pool:
        for arm in ['pivot','reach']:
            totals=Counter()
            tasks=[]
            for i in range(144):
                moves=list(map(json.loads,gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines()))
                for j in range(1,161):
                    o=moves[j]['observation']
                    actual=o['remaining']-moves[j+1]['observation']['remaining']
                    tasks.append((i,j,o,actual))
                if len(tasks)<4000 and i<143:
                    continue
                x=calls(binary,[o for _,_,o,_ in tasks])
                info=[]
                for (k,j,o,a),u in zip(tasks,x,strict=True):
                    if u is None:
                        totals['unsupported']+=1
                    else:
                        info.append((k,j,o,a,u[52]))
                truth=pool.map(compare,[(o,a) for _,_,o,a,_ in info],chunksize=50)
                for (k,j,o,a,fast),can in zip(info,truth,strict=True):
                    totals[f'beam{fast}_legal{can}']+=1
                    if fast!=can:
                        mismatches.append([arm,k,j,fast,can,a])
                tasks=[]
            assert sum(totals.values())==144*160
            result[arm]=totals
            print(arm,totals,flush=True)
    with (folder/'scan.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['arm','i','t','beam','legal','dug'])
        w.writerows(mismatches)
    (folder/'scan.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    run(**vars(p.parse_args()))

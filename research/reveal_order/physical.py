"""Run paired geometric and movement checks, retain all constructive witnesses."""
import json,subprocess,tempfile,gzip,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from sample import load,forms,encode,packet,panel,HERE

def run(binary,folder):
    obs=panel()
    upper=load(folder,'outer')
    cases=sorted(upper,key=lambda k:-len(upper[k]))
    def part(ids):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            cfg=list(forms())
            sub={}
            for k in ids:
                sub['%d,%d'%k]=obs[k]
                cfg.append((*k,*packet(obs[k]),len(upper[k])))
                cfg.extend((*p,m) for p,m in upper[k].items())
            (target/'input').write_text(encode(cfg))
            (target/'obs.json').write_text(json.dumps(sub))
            return subprocess.check_output(['node',HERE/'gates.mjs',binary,target/'input',target/'obs.json'])
    with ThreadPoolExecutor(4) as pool:rows=b''.join(pool.map(part,[cases[i::4] for i in range(4)]))
    assert rows.count(b'= ')==sum(map(len,upper.values()))
    (folder/'physical.gz').write_bytes(gzip.compress(rows,mtime=0))
    print('witnesses',rows.count(b'! '),'prefixes',rows.count(b'= '))
if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]))

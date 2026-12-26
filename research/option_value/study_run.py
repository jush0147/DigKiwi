"""Generate the full host tape and the two paired alternatives. No strategy sees a seed."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256,shake_256
import secrets,struct,time
from panel import HERE,ROOT,Path,json,gzip,sys,subprocess,tables,eligible
from menu import select
import register

N=64

def hashes(build):
    return {n:sha256((build/n).read_bytes()).hexdigest() for n in ['option-host','digkiwi-play','table']}

def validate(seeds,rev):
    assert len(seeds)==len(set(seeds))==N
    register.previous.N=N
    register.previous.validate(seeds)
    for path in ['branching/results','stop_search/blind','stop_search/last']:
        assert set(seeds).isdisjoint(json.loads((ROOT/path/'draw.json').read_bytes())['seeds'])
    r=subprocess.run(['git','grep','-F','-l','-I','-f','-',rev,'--','research'],
                     input='\n'.join(seeds)+'\n',text=True,capture_output=True)
    assert r.returncode==1 and not r.stderr,r.stdout

def conditions(key,i):
    raw=shake_256(b'option-a1/'+bytes.fromhex(key)+struct.pack('<I',i)).digest(16*1024)
    return list(struct.iter_unpack('<QQ',raw))

def dump(path,b):
    tmp=path.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(b,compresslevel=6,mtime=0))
    tmp.replace(path)

def generate(build,folder,i,seed):
    raw=folder/f'{i:02}.jsonl.gz'
    if raw.exists():
        blob=gzip.decompress(raw.read_bytes())
    else:
        blob=subprocess.check_output([build/'digkiwi-play','--strategy','wide','--seed',seed,
                                     '--limit','240','--trace'])
        dump(raw,blob)
    end=register.previous.check(blob,seed,'wide')
    return [json.loads(x) for x in blob.splitlines()[:-1]],end

def plan(build,rows):
    tape=[r['observation'] for r in rows]
    obs={o['locked']:o for o in tape if eligible(o)}
    material=dict(zip(obs,tables(obs,build/'table'),strict=True))
    t,m=select(tape,material)
    result=dict(t=t,menu=m,eligible=list(obs))
    if t is not None:
        o=obs[t]
        plans=json.loads(subprocess.check_output(['node',HERE/'keys.mjs'],
                  input=json.dumps(dict(o=o,m=m)),text=True))
        result.update(plans=plans)
    return result

def run(build,folder,i,seed,key):
    rows,end=generate(build,folder,i,seed)
    dst=folder/f'{i:02}.json.gz'
    if not dst.exists():
        event=plan(build,rows)
        t=event['t']
        print(i,end['status'],end['pieces'],'trigger',t,flush=True)
        if t is not None:
            job=dict(seed=seed,prefix=[r['decision']['inputs'] for r in rows[:t]],
                     o=rows[t]['observation'],plans=event['plans'],draws=conditions(key,i))
            event['worlds']=json.loads(subprocess.check_output([build/'option-host'],
                    input=json.dumps(job)+'\n',text=True))
        dump(dst,json.dumps(event,separators=(',',':')).encode())
    print(i,'done',flush=True)

def main(mode,build,folder):
    path=folder/'draw.json'
    if mode=='pilot':
        old=json.loads((ROOT/'reserve/results/draw.json').read_bytes())
        folder.mkdir()
        run(build,folder,0,old['seeds'][0],'39'*32)
        return
    if mode=='draw':
        assert folder.resolve()==HERE/'results' and not path.exists()
        assert not subprocess.check_output(['git','status','--porcelain'])
        manifest=dict(freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                      utc=datetime.now(timezone.utc).isoformat(),binaries=hashes(build),
                      seeds=[str(secrets.randbits(64)) for _ in range(N)],key=secrets.token_hex(32))
        folder.mkdir()
        with path.open('x') as f:f.write(json.dumps(manifest,indent=2)+'\n')
        validate(manifest['seeds'],manifest['freeze'])
        print('Registration complete. No known overlap.')
        return
    assert mode in ('play','repeat')
    data=json.loads(path.read_bytes())
    if mode=='play':
        assert folder.resolve()==HERE/'results'
        assert hashes(build)==data['binaries']
        assert subprocess.check_output(['git','show','HEAD:research/option_value/results/draw.json'])==path.read_bytes()
        assert not subprocess.check_output(['git','diff','--name-only',data['freeze'],'--','.',
                                         ':!research/option_value/results'])
        validate(data['seeds'],data['freeze'])
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda pair:run(build,folder,*pair,data['key']),enumerate(data['seeds'])))

if __name__=='__main__':main(sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]))

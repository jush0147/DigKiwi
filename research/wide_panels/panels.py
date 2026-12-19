"""Recreate historical seed panels, preserving their original order. No new draws."""
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DEPLOY = 'ff9b9571b5ac2acb627f7abac55d46a08b6bf3bc'
BASE = '0bc5b2fda9371099ad3e431cfa0635020c4b6575'
SOURCES = {
    'A': ('cc6652dbc51ea374374bb30bbc9d1627b48ea4e4', '323112b4',
          'be7ba2d5e764e61565506a9229c1fefbcf3a685e38735409b9c381bd354983d5'),
    'B': ('3b3728b2e70747ff916326f555af7c5292bc4308','81bf012396b059ce292179c334d13632c4eff054',
          'a5c1da507e4b73e8fa220764a5a73cd614b33a19eace84e7de6d91f4b80357cb'),
}
N, SIZE = 1 << 25, 1 << 19
SHARDS = N // SIZE


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_bytes(data if isinstance(data, bytes) else (json.dumps(data,sort_keys=True,indent=2)+'\n').encode())
    tmp.replace(path)


def block(key, panel, i):
    if panel == 'A':
        tag, size = f'flux-v1/{i//4}/{i%4}/', 8192
    else:
        assert panel == 'B'
        tag, size = f'neon-sprint-v1/{i}/', 131072
    return hashlib.shake_256(tag.encode()+bytes.fromhex(key)).digest(8*size)


def shard(meta, panel, i):
    assert 0 <= i < SHARDS
    per = SIZE // (8192 if panel == 'A' else 131072)
    buf = b''.join(block(meta['draw']['key'],panel,k) for k in range(i*per,(i+1)*per))
    assert sha(buf) == meta['shards'][i]
    return buf


def source_files(root):
    a = Path('research/flux/evidence/study.zip')
    b = root/'historyB.zip'
    if not b.exists():
        save(b,subprocess.check_output(['git','show',SOURCES['B'][1]+':research/extreme/results/study.zip']))
    return a,b


def rebuild(root):
    import numpy as np
    both = np.empty(2*N, dtype='<u8')
    report = {}
    for j,(panel,path) in enumerate(zip('AB',source_files(root))):
        frozen,source,digest = SOURCES[panel]
        assert sha(path.read_bytes()) == digest
        z = ZipFile(path)
        draw = json.loads(z.read('draw.json'))
        assert draw['commit']==frozen
        original, cases = [], []
        words = both[j*N:(j+1)*N]
        length = 8192 if panel=='A' else 131072
        for b in range(1024 if panel=='A' else 256):
            record = json.loads(z.read(f'{b:04}.json'))
            assert record['batch']==b
            chunks = record['panels'] if panel=='A' else [record]
            assert len(chunks)==(4 if panel=='A' else 1)
            for info in chunks:
                k=len(original)
                raw=block(draw['key'],panel,k)
                assert sha(raw)==info['sha256']
                original.append(info['sha256'])
                words[k*length:(k+1)*length] = np.frombuffer(raw,dtype='<u8')
            if panel=='A':
                late=[s for info in chunks for s,g,d in info['late'] if g==13]
                assert late==[int(g['seed']) for g in record['games']]
            else:
                v=gzip.decompress(z.read(f'{b:04}.bin.gz'))
                assert sha(v)==record['stages_sha256'] and len(v)==length
                assert [g['index'] for g in record['games']]==np.flatnonzero(np.frombuffer(v,'u1')==13).tolist()
            for g in record['games']:
                if panel=='A':
                    idx=b*32768+np.flatnonzero(words[b*32768:(b+1)*32768]==int(g['seed'])).item()
                else:
                    idx=b*length+g['index']
                cases.append((idx,g,'saved'))
        if panel=='B':
            for g in json.loads(z.read('audit.json'))['games']:
                cases.append((g['batch']*length+g['index'],g,'saved_audit'))
        assert len(cases)==len(set(i for i,_,_ in cases))==(245 if panel=='A' else 386)
        ledger=[]
        for i,g,reason in sorted(cases):
            assert int(g['seed'])==int(words[i])
            assert sha(z.read(g['seed']+'.jsonl.gz'))==g['sha256']
            ledger.append(dict(panel=panel,index=i,seed=g['seed'],reason=reason,
                               previous_pieces=g['pieces'],previous_status=g['status']))
        assert len(original)*length==N
        report[panel]=dict(draw=draw,source=source,archive_sha256=digest,n=N,original=original,
                           sha256=sha(words),shards=[sha(words[i:i+SIZE]) for i in range(0,N,SIZE)],
                           saved=ledger)
        print(panel,report[panel]['sha256'],len(original),len(ledger),flush=True)
        z.close()
    both.sort()
    assert not np.any(both[1:]==both[:-1])
    report['check']=dict(unique_A=N,unique_B=N,union=len(both),intersection=0,sorted_sha256=sha(both))
    print(report['check'])
    save(root/'panels.json',report)


if __name__=='__main__':
    assert __debug__
    rebuild(Path(sys.argv[1]))

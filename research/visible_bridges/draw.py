"""Run ONCE on a clean frozen commit. No game evaluation in this script."""
import gzip, io, lzma, re, secrets, subprocess, zipfile
from pathlib import Path
N=128

assert __debug__
assert not Path('seeds.txt').exists()
def git(*args):
    return subprocess.check_output(['git',*args]).decode().strip()

def unpack(x):
    if x.startswith(b'PK\x03\x04'):
        with zipfile.ZipFile(io.BytesIO(x)) as z:
            for n in z.infolist():
                yield from unpack(z.read(n))
    elif x.startswith(b'\x1f\x8b'):
        yield from unpack(gzip.decompress(x))
    elif x.startswith(b'\xfd7zXZ\x00'):
        yield from unpack(lzma.decompress(x))
    else:
        yield x

assert git('status','--porcelain')==''
sha=git('rev-parse','HEAD')
used=set(range(97)) | set(range(100001,100033)) | {15818451016100473251}
dec=re.compile(rb'(?<![0-9])[0-9]{16,20}(?![0-9])')
hexa=re.compile(rb'0[xX]([0-9a-fA-F]{13,16})(?![0-9a-fA-F])')
total=0
for f in git('ls-files','-z','../../').strip('\0').split('\0'):
    for b in unpack(Path(f).read_bytes()):
        total+=len(b)
        used.update(int(m[0]) for m in dec.finditer(b))
        used.update(int(m[1],16) for m in hexa.finditer(b))
reject=0
seeds=[]
while len(seeds)<N:
    x=secrets.randbits(64)
    if x<10**15 or x in used:
        reject+=1
        continue
    seeds.append(x)
    used.add(x)
with open('seeds.txt','x') as f:
    for x in seeds: print(x,file=f)
with open('freeze.txt','x') as f:
    print(sha,file=f)
    print(f'{total} decoded bytes, {len(used)-N} excluded numbers, {reject} rejected draws, {N} retained.',file=f)

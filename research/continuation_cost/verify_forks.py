from rank import R,Path,sys,subprocess,json
from shifted import audit

def verify(src,d):
    out=json.loads(subprocess.check_output(['node',R.HERE/'replay.mjs',src,d]))
    second=audit(src,d)
    assert out['locks']==second['second_locks'] and out['shifts']==second['shifts']
    out.update(second)
    return out

def save(src,d,folders,out):
    info={name:verify(src,d/name) for name in folders}
    out.write_text(json.dumps(info,indent=1)+'\n')
    print(info)
if __name__=='__main__':
    d=Path(sys.argv[1])
    save(R.BASE/'blind',d,['stored','ranked','other'],d/'replay.json')

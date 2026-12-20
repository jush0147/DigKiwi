"""Use existing motion and independent 100L verifiers on both arms."""
import sys,runpy
from pathlib import Path
from draw import HERE,jobs,name,validate,N,ARMS,SIZES
sys.path.insert(0,str(HERE.parent/'tail_value'))
import pack

if __name__=='__main__':
    assert __debug__
    mode=sys.argv.pop(1)
    if mode=='extended':
        runpy.run_path(str(HERE.parent/'tail_value/extended.py'),run_name='__main__')
    elif mode=='archive':
        folder=Path(sys.argv[1])
        raw=Path(sys.argv[2]) if len(sys.argv)>2 else None
        pack.audit(folder,raw=raw,follow=bool(raw))
    else:
        raise ValueError(mode)

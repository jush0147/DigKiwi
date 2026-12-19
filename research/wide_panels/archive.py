"""Save locally completed shards or finished Runner records for transport."""
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile,ZipInfo,ZIP_STORED,ZIP_DEFLATED

import games
import panels


def pack(root,out,area):
    directory=root/area
    out.mkdir(parents=True,exist_ok=True)
    if area=='shards':
        target=out/area
        target.mkdir(exist_ok=True)
        for marker in sorted(directory.glob('*.json')):
            for suffix in ['.bin.gz','.json']:
                src=marker.with_suffix(suffix)
                dest=target/src.name
                if dest.exists():
                    assert src.read_bytes()==dest.read_bytes()
                else:
                    panels.save(dest,src.read_bytes())
        return
    assert area in ('saved','complete','confirm')
    dest=out/(area+'.zip')
    with ZipFile(dest.with_suffix('.tmp'),'w') as z:
        for marker in sorted(directory.glob('*.json')):
            meta=games.load(marker)
            path=marker.with_suffix('.jsonl.gz')
            assert panels.sha(path.read_bytes())==meta['sha256']
            for file,how in [(marker,ZIP_DEFLATED),(path,ZIP_STORED)]:
                z.writestr(ZipInfo(file.name),file.read_bytes(),compress_type=how)
    dest.with_suffix('.tmp').replace(dest)


def unpack(archive,root):
    for area in ('saved','complete','confirm'):
        if (archive/(area+'.zip')).exists():
            with ZipFile(archive/(area+'.zip')) as z:
                for name in z.namelist():
                    assert name==Path(name).name and name.endswith(('.json','.jsonl.gz'))
                    path=root/area/name
                    data=z.read(name)
                    if path.exists():
                        assert path.read_bytes()==data
                    else:
                        panels.save(path,data)
    for area in ('shards','control'):
        for file in (archive/area).glob('*'):
            target=root/area/file.name
            if target.exists():
                assert file.read_bytes()==target.read_bytes()
            else:
                panels.save(target,file.read_bytes())
    if (archive/'selection.json').exists():
        panels.save(root/'selection.json',(archive/'selection.json').read_bytes())
    if not (root/'check').exists():
        shutil.copytree(panels.HERE/'check',root/'check')


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1])
    out=panels.HERE/'results'
    for area in sys.argv[2:]:
        if area=='unpack':
            unpack(out,root)
        else:
            pack(root,out,area)

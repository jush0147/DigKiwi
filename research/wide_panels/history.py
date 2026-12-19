"""Compare actual revealed streams in previous and current traces, after play."""
from collections import Counter
import csv
from itertools import islice
from pathlib import Path
import sys
from zipfile import ZipFile

import games
import panels
import replay


def revealed(records,p):
    queue,holes=[],[]
    for entry in records[1:-1] if p=='A' else records[:-1]:
        if p=='A':
            o=entry.get('stop',entry)
            offset=o['draws']-6
            visible=[o['cur']]+o['q']
            spawned=o['spawned']
        else:
            o=entry['observation']
            offset=o['locked']+int(o['hold'] is not None)
            visible=[o['current']]+o['next']
            spawned=entry['spawned']
        assert len(visible)==6 and len(queue)>=offset
        assert queue[offset:]==visible[:len(queue)-offset]
        queue[offset:]=visible
        diff=spawned-len(holes)
        assert 0<=diff<=9
        holes.extend(reversed(o['rows'][:diff]))
    return queue,holes


def common(a,b):
    return next((j for j,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))


def compare(root,out):
    records=[]
    for p,path in zip('AB',panels.source_files(root/'data')):
        z=ZipFile(path)
        assert panels.sha(path.read_bytes())==panels.SOURCES[p][2]
        for spec in games.load(panels.HERE/'panels.json')[p]['saved']:
            seed=spec['seed']
            past=replay.decode(z.read(seed+'.jsonl.gz'))
            prev_q,prev_h=revealed(past,p)
            q=list(islice(replay.pieces(int(seed)),len(prev_q)))
            h=list(islice(replay.holes(int(seed)),len(prev_h)))
            assert h==prev_h and (p=='A' or q==prev_q)
            record=games.load(root/'saved'/(p+str(spec['index'])+'.json'))
            assert record['spec']==spec
            records.append(dict(**spec,current_pieces=record['game']['pieces'],seen_pieces=len(q),
                                seen_holes=len(h),matching_pieces=common(prev_q,q),matching_holes=common(prev_h,h)))
        z.close()
        group=[r for r in records if r['panel']==p]
        print(p,len(group),'same start',sum(r['matching_pieces']>=6 for r in group),
              'all seen',sum(r['matching_pieces']==r['seen_pieces'] for r in group),
              'all garbage',sum(r['matching_holes']==r['seen_holes'] for r in group))
        print('record',min((r for r in group if r['previous_status']=='finish'),key=lambda r:r['previous_pieces']))
    with (out/'history.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=records[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


if __name__=='__main__':
    compare(Path(sys.argv[1]),Path(sys.argv[2]))

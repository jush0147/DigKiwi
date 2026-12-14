import gzip,sys
from check import *

DATA = Path(__file__).resolve().parent/'data'
R = ROOT/'research'
TWO = R/'finite9_two/data'
STACK = R/'finite9_stack_test/data/stack.jsonl.gz'
SEEDS = (13718432007,13462831001,13462831112)


def records(file):
    with gzip.open(file) as f:
        yield from map(json.loads,f)


def games(group):
    return (r for r in records(STACK if group=='development' else TWO/'base.jsonl.gz')
            if r.get('arm','base')=='base')


def load(group):
    return zip(games(group),records(TWO/(group+'.jsonl.gz')),
               records(TWO/('retry_'+group+'.jsonl.gz')),strict=True)


def one(seed):
    group='validation' if seed==SEEDS[0] else 'development'
    game,row,retry=next(x for x in load(group) if x[0]['seed']==seed)
    i=row['prefix']
    o=game['turns'][i]['before']
    domain(o)
    worlds=support(o)
    a=game['turns'][i]['inputs']
    case=dict(source=seed,group=group,entry=o,prior=game['roll_in']+game['turns'][:i],
              support=worlds,weight=[1,len(worlds)],original=a,task='finite6',budget=8)
    case['prior']=[{k:t[k] for k in ['before','after_empty_hold','inputs','dug','added']} for t in case['prior']]
    for side,paths,first in [('free',retry['tree'],None),('forced',
                             {s:[a]+v for s,v in row['forced']['routes'].items()},a)]:
        if first:
            groups=defaultdict(lambda:defaultdict(list))
            for s,v in paths.items():
                groups[s[0]][tuple(v[1])].append(s)
            paths={s:paths[s] for m in groups.values() for s in max(m.values(),key=len)}
        nodes=compile_tree(worlds,paths)
        play={s:replay(o,nodes,s) for s in worlds}
        good=[s for s,v in play.items() if v['success']]
        assert all(play[s]['commands']==p and s in good for s,p in paths.items())
        allowed,count=upper(o,first)
        assert set(good)<=set(allowed)
        assert set(allowed)=={s for s,n in row[side]['lower'].items() if n<=8-bool(first)}
        case[side]=dict(nodes=nodes,fallback='HD each remaining lock until clear or deadline',
                        replay=play,states=count,L=len(good),U=len(allowed),
                        status={s:'FOUND' if s in good else 'UNKNOWN' if s in allowed else 'UNSAT'
                                for s in worlds})
        print(seed,side,len(good),len(allowed),count,flush=True)
    (DATA/f'{seed}.json').write_text(json.dumps(case,indent=2)+'\n')


if __name__=='__main__':
    one(int(sys.argv[1]))

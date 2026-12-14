"""Recheck exported policies without the witness proposer or its binary."""
import hashlib
import unittest
from certificates import *
from archive import projection


def read(name):
    return json.loads((DATA/f'{name}.json').read_text())


def bounds(o,worlds,policy):
    nodes=policy['nodes']
    assert set(nodes) <= {s[:i] for s in worlds for i in range(3)}
    actual={s:replay(o,nodes,s) for s in worlds}
    assert policy['replay']==actual
    assert sum(v['success'] for v in actual.values())==policy['L']
    # Conditional quality of this policy, not an optimistic bound on replacements.
    return {prefix:[sum(v['success'] for s,v in actual.items() if s.startswith(prefix)),
                    sum(s.startswith(prefix) for s in worlds)]
            for prefix in sorted({s[:i] for s in worlds for i in range(3)})}


def verify(seed):
    c=read(seed)
    o=c['entry']
    domain(o)
    worlds=support(o)
    assert worlds==c['support'] and c['weight']==[1,len(worlds)]
    assert c['forced']['nodes']['']==c['original']
    out={}
    for k,a in [('free',None),('forced',c['original'])]:
        policy=c.get(k,c)
        out[k]=bounds(o,worlds,policy)
        allowed,_=upper(o,a)
        assert all(s in allowed or not v['success'] for s,v in policy['replay'].items())
        if k=='free' and 'root_bounds' in c:
            bound,_,roots=upper(o,compatible=True)
            assert c['root_bounds']==roots and c['offline_allowed']==allowed
            assert bound==policy['U']
        else:
            assert len(allowed)==policy['U']
        assert policy['L']<=policy['U']
    if seed==13762741001:
        r=read('recovered')
        out['new']=bounds(o,worlds,r)
        assert r['source']==seed and r['original']==c['original']
        assert r['L']>c['forced']['U'] and r['U']==c['U']
        assert set(c['offline_allowed'])-{s for s,v in r['replay'].items() if v['success']}=={'SL'}
    return out


class Tests(unittest.TestCase):
    def test_hidden_change(self):
        # Exhaust every possible second reveal, keeping the same policy memory.
        for seed in (*SEEDS,13762741001,13718432008):
            c=read(seed)
            for policy in [c.get('free',c),c['forced']]+([read('recovered')] if seed==13762741001 else []):
                seen={}
                for env_id,s in enumerate(reversed(c['support'])):
                    for i,action in enumerate(replay(c['entry'],policy['nodes'],s)['commands']):
                        key=(i,s[:i])
                        self.assertEqual(seen.setdefault(key,action),action)
                        self.assertEqual(action,choose(policy['nodes'],s[:i],i))
                self.assertEqual(env_id+1,len(c['support']))

    def test_reject_early_choice(self):
        c=read(13718432007)
        paths={s:v['commands'] for s,v in c['free']['replay'].items()}
        for i in (0,1):
            bad=dict(paths,OI=paths['OI'][:i]+[['HD']]+paths['OI'][i+1:])
            with self.assertRaises(AssertionError):
                compile_tree(c['support'],bad)

    def test_invalid_scope(self):
        o=read(13718432007)['entry']
        for key,value in [('hold',None),('deadline','X'),('bag_mask',127),
                          ('board_bottom_up',o['board_bottom_up']+['I.........']*2)]:
            with self.assertRaises(AssertionError):
                domain(dict(o,**{key:value}))
        with self.assertRaises(AssertionError):
            upper(o,budget=9)

    def test_mass(self):
        c=read(13718432007)
        v=bounds(c['entry'],c['support'],c['free'])
        self.assertEqual([v[k] for k in ('','O','OI','OO')],[[4,7],[4,7],[1,1],[0,1]])
        self.assertEqual(choose(c['free']['nodes'],'OO',2),['HD'])

    def test_live(self):
        actual=json.loads(json.dumps(projection()))
        self.assertEqual(read('projection'),actual)


if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1].isdigit():
        s=int(sys.argv[1])
        (DATA/f'conditional_{s}.json').write_text(json.dumps(verify(s),indent=2)+'\n')
    else:
        unittest.main()

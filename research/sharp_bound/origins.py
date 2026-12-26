"""Build a legally reachable test state from #93 dev 43 and #100 trial 57."""
import json
import lzma

P = 'IJLOSTZ'
KEYS = dict(Hold='H', Left='l', Right='r', CW='>', CCW='<', Rot180='2', SD='v', HD='!')


def make(g):
    source,game,end,bag,oldholes,newholes,oldword,newword,remaining,pile = {
        4: ('visible_bridges',43,55,56,'4374','439861','OZJTIS','OTZLJIS',71,[903,901]),
        5: ('prep_timing',57,62,63,'24713','2471571','ZSLIJT','ZJLSITO',67,[1019,745])
    }[g]
    number = 0
    holes = {}
    word = ''
    actions = []
    with lzma.open(f'../{source}/fresh.xz') as data:
        for line in data:
            a = json.loads(line)
            if 'status' in a:
                number += 1
                continue
            if number != game:
                continue
            o = a['observation']
            k = o['locked']
            assert k == len(actions)
            if not k:
                word = o['current'] + ''.join(o['next'])
                assert not o['hold']
            else:
                assert o['hold']
                assert len(word) == (6 if k==1 else k+6)
                word += ''.join(o['next'])[-(k+7-len(word)):]
            assert word[-6:] == o['current'] + ''.join(o['next'])
            count = o['garbage_rows']
            for j, row in enumerate(o['rows'][:count][::-1], start=100-o['remaining']):
                hole = (1023 ^ row).bit_length()-1
                assert row == 1023 ^ (1 << hole)
                assert holes.setdefault(j, str(hole)) == str(hole)
            if k == end:
                assert o['hold'] == {5:'I',4:'O'}[g] and o['remaining'] == remaining and g==count
                assert o['rows'][g:g+5] == pile+[0,0,0]
                break
            actions.append(''.join(KEYS[c] for c in a['decision']['inputs']))
    old = ''.join(holes[i] for i in range(len(holes)))
    assert len(old)==100-remaining+g and old[100-remaining:]==oldholes
    assert len(word)==bag+6 and word[bag:]==oldword
    # Keep all consumed pieces and the current. No earlier lock digs a modified row.
    word = word[:bag]+newword
    garbage = old[:100-remaining]+newholes
    assert all(h != k for h,k in zip(garbage,garbage[1:]))
    assert all(''.join(sorted(word[i:i+7])) == P for i in range(0,len(word),7))
    assert word[:2] not in ('SZ', 'ZS')
    return dict(actions=actions, pieces=word, holes=garbage)


if __name__ == '__main__':
    print(json.dumps([make(4),make(5)], indent=2))

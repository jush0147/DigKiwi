"""All openings lacking a solution in six locks, from #46."""
import lzma
import sys
sys.path.insert(0, '../three_digs')
from lookup import BAGS, WORDS, KINDS


def hard():
    with lzma.open('../three_digs/data/witnesses.xz') as f:
        for j in WORDS:
            for b in BAGS:
                if next(f).split()[3]==b'7':
                    yield j,b
        assert not f.read(1)


if __name__=='__main__':
    inputs = list(hard())
    assert len(inputs)==13908
    for j,b in inputs:
        print(f'{j:03}', b)

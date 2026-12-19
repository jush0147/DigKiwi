"""Post-hoc replay only. Rebuild the two Neon RNG streams independently of Rust.

Use the audited shape data through the original Python key interpreter.
Never import this module from the screening or playing code.
"""
import gzip
import importlib.util
import json
from pathlib import Path
import sys

FLUX = Path(__file__).resolve().parents[1] / 'flux'
sys.path.insert(0, str(FLUX))
spec = importlib.util.spec_from_file_location('flux_verify', FLUX / 'verify.py')
physics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(physics)
sys.path.pop(0)


def rotate(word, amount, bits):
    mask = (1 << bits) - 1
    word &= mask
    return ((word >> amount) | (word << (bits - amount))) & mask


def pcg(seed):
    # rand_core 0.5.1 SeedableRng::seed_from_u64, then rand_pcg 0.2.1 Pcg64Mcg.
    state = 1
    for j in range(4):
        seed = (seed * 6364136223846793005 + 11634580027462260723) % (1 << 64)
        state |= rotate((seed ^ (seed >> 18)) >> 27, seed >> 59, 32) << (32*j)
    while True:
        state = (state * 0x2360ED051FC65DA44385DF649FCCF645) % (1 << 128)
        yield rotate((state >> 64) ^ state, state >> 122, 64)


def sample(stream, n, bits):
    # rand 0.7.3 gen_range::<usize> on x86-64 or gen_range::<u16>.
    span = 1 << bits
    limit = span - span % n if bits == 32 else n << (64 - n.bit_length())
    while True:
        result, low = divmod((next(stream) % span) * n, span)
        if low < limit:
            return result


def pieces(seed):
    stream = pcg(seed)
    for _ in range(1000):
        bag = sorted('IOTSZJL')
        for i in range(7):
            j = i + sample(stream, 7-i, 64)
            bag[i], bag[j] = bag[j], bag[i]
        if set(bag[:2]) != {'S', 'Z'}:
            break
    yield from bag
    bag = sorted('IOTSZJL')
    while True:
        for i in range(7):
            j = i + sample(stream, 7-i, 64)
            bag[i], bag[j] = bag[j], bag[i]
            yield bag[i]


def holes(seed):
    stream = pcg(seed ^ 0x9E3779B97F4A7C15)
    last = None
    while True:
        x = (sample(stream, 18, 32) + 1) // 2
        if x != last:
            yield 1023 ^ (1 << x)
            last = x


def decode(blob):
    return list(map(json.loads, gzip.decompress(blob).splitlines()))


def check(records):
    *moves, end = records
    assert end['status'] == 'finish' and end['source'] == 'reject'
    assert end['strategy'] == 'wide_v2' and end['bound'] is end['limit'] is None
    seed = int(end['seed'])
    source, garbage = pieces(seed), holes(seed)
    board, remaining, g, refill = [0]*20, 100, 0, 9
    bag, queue, held = 127, [], None
    for t, rec in enumerate(moves):
        for _ in range(refill):
            assert board.pop() == 0
            board.insert(0, next(garbage))
            g += 1
        while len(queue) < 6:
            piece = next(source)
            bit = 1 << physics.COLORS.index(piece)
            assert bag & bit
            bag = (bag ^ bit) or 127
            queue.append(piece)
        assert rec['observation'] == dict(current=queue[0], next=queue[1:], hold=held,
                                          garbage_rows=g, locked=t, remaining=remaining,
                                          rows=board), (seed, t)
        assert rec['mask'] == bag and rec['spawned'] == 100 - remaining + g
        assert 1 <= g <= min(9, remaining) and not any(board[19:])
        assert rec['deadline'] == [' ']*10
        assert rec['upper_161'] == physics.upper(max(0, 161-t), held, queue, bag)
        d = rec['decision']
        keys = d['inputs']
        assert d['action'] == 'play' and keys[-1] == 'HD' and keys.count('HD') == 1
        swap = keys[0] == 'Hold'
        assert keys.count('Hold') == int(swap)
        piece = queue.pop(0)
        if swap:
            held, piece = piece, held or queue.pop(0)
        # This interpreter verifies each translation, ordered kick, sonic
        # drop and the four final cells against the declared placement.
        physics.lock(board, piece, keys[int(swap):-1],
                     [d['piece'], d['row'], d['column'], d['rotation'], swap, 0])
        digs, lines = board[:g].count(1023), board.count(1023)
        assert digs <= 1
        board = [r for r in board if r != 1023] + [0]*lines
        remaining -= digs
        g -= digs
        refill = min(remaining - g, 9-g if not lines else int(digs and g < 3))
        assert remaining > 0 or t == len(moves) - 1
    assert len(moves) == end['pieces'] and 100 - remaining == end['cleared'] == 100
    return len(moves)

"""Draw fresh seeds after the freeze. Refuses to replace an existing draw."""
import pathlib, random
f = pathlib.Path(__file__).with_name('seeds.txt')
assert not f.exists()
r = random.SystemRandom()
f.write_text(''.join(f'{r.getrandbits(64)}\n' for _ in range(1000)))

"""Post hoc search for a strict value of the first reveal at the second lock."""
import json
import random
import sys

sys.path.insert(0, '../exit_choice')
from source import words, P, prefix, inputs, dump

def mutations():
    rng = random.Random(169)
    chosen = [3, 6, 15, 19, 20, 24, 29, 32, 35, 36, 43, 49, 51, 52,
              58, 70, 71, 72, 80, 81, 82, 85, 114, 128, 134, 138,
              144, 151, 153, 156, 161, 162, 166, 168, 175, 187, 188, 191, 195]
    roots = list(inputs())
    for j in range(64):
        for i in chosen:
            x,g = roots[i]
            name,k,t = x['id']
            # Keep consumed tape + current. Replace only the five previews
            # and two bottom holes. Recheck each affected 7-bag.
            tape = prefix(name,k,g,t,'start')['pieces'][:t+2]
            while len(tape)<t+7:
                used = len(tape)%7
                pool = [p for p in P if not used or p not in tape[-used:]]
                tape += rng.choice(pool)
            holes = x['holes'][:4]
            for _ in range(2):
                holes += rng.choice([h for h in '0123456789' if h!=holes[-1]])
            seen = tape[-(t%7):] if t%7 else ''
            yield dict(x,root=i,tape=tape[-6:],seen=seen,holes=holes,words=list(words(seen,2)))

if __name__ == '__main__':
    for z in mutations(): dump(sys.stdout,z)

"""Compare an optional run with the 3-line floor disabled against the released rows."""
import json
import sys

def compare(old, new):
    first = second = 0
    diff = []
    for i, (a, b) in enumerate(zip(map(json.loads, old), map(json.loads, new), strict=True)):
        assert a[0] == b[0] and a[2:] == b[2:]
        first += a[1]
        second += b[1]
        if a[1] != b[1]:
            diff.append((i, a[1], b[1]))
    print('identical history and word masks', i+1)
    print('queries without / with minimum refill', first, second)
    print('different counts', len(diff))
    for item in diff:
        print(*item)

if __name__ == '__main__':
    with open(sys.argv[1]) as old, open('target/rows') as new:
        compare(old, new)

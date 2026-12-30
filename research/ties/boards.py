"""boards.py OUT N LESSONS..   N boards spread over the lesson files of #376: rows from the bottom (a/b/c), then the nine hole columns from the top."""
import sys, gzip, struct
out, n, fs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]; B = []
for f in fs:
    d = gzip.open(f).read(); i = 0; one = []
    while i < len(d):
        c, two = struct.unpack_from('<QQ', d, i); k = c >> 60; i += 16; w = struct.unpack_from('<Q', d, i)[0]; one.append((c & (1 << 60) - 1, two >> 28)); i += LOCK * k if (LOCK := 8 + 2 + 2 * 4) else 0
    B += one[::max(1, len(one) * len(fs) // n)]
with open(out, 'w') as o:
    for c, h in B:
        r = [c >> 10 * j & 1023 for j in range(6)]
        while r and not r[-1]: r.pop()
        o.write('/'.join(map(str, r or [0])) + ' ' + ''.join(str(x) for x in (h >> 4 * j & 15 for j in range(9)) if x < 10) + '\n')
print(len(B))

"""grain.py BOARDS JUDGES < rows     Error of each judge's price of a reveal, against the mean of the last two judges (many futures, drawn apart). Only differences between boards of the same moment count: what they share cannot be exploited. rows^2."""
import sys
B, J = int(sys.argv[1]), sys.argv[2:]; X = [list(map(float, l.split(','))) for l in sys.stdin]; n = len(J)
def cov(f, g):
    s = 0
    for r in X:
        a, b = f(r), g(r); ma, mb = sum(a) / B, sum(b) / B; s += sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (B - 1)
    return s / len(X)
col = lambda j: lambda r: r[j * B:j * B + B]; diff = lambda i, j: lambda r: [x - y for x, y in zip(col(i)(r), col(j)(r))]
own = cov(diff(n - 1, n - 2), diff(n - 1, n - 2)) / 2; print(f'{len(X)} moments; luck itself {cov(col(n - 1), col(n - 2)):.4f}; noise of one of the last two {own:.4f}')
for j in range(n): print(f'{J[j]:46} error {cov(diff(j, n - 1), diff(j, n - 2)) if j < n - 2 else own:.4f}')

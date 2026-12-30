"""Small sufficient tables. Rebuild the atom index independently from #337."""

from pathlib import Path
import json
import numpy as np
import sys

N = 312936


def verify(j, i, d):
    old = []
    with open("target/warm") as f:
        for r, (_, e, s, masks) in enumerate(map(json.loads, f)):
            for w, (a, b, c) in enumerate(masks):
                m = int(a, 16) | int(b, 16) | int(c, 16)
                for k in range(100):
                    if (m >> k) & 1:
                        old.append((r, w * 1000 + 100 * (s.bit_length() - 1) + k))
    assert np.array_equal(np.array(old), np.column_stack((j, i)))
    assert len(j) == N and (d < 1024).all()
    assert not ((d >> (i % 10)) & 1).any()
    assert np.bitwise_count(d).sum() == 557528


def main():
    save = "save" in sys.argv
    target = Path("target")
    with open(target / "compact", "wb" if save else "rb") as f:
        if save:
            j, i, d = [np.load(target / (s + ".npy")) for s in ("j", "i", "d")]
            np.column_stack((j, i, d)).astype("<u2").tofile(f)
        else:
            j, i, d = np.fromfile(f, "<u2", count=N * 3).reshape(N, 3).T.copy()
            j, i = j.astype(np.int64), i.astype(np.int64)
            for n, v in zip(("j", "i", "d"), (j, i, d), strict=True):
                np.save(target / (n + ".npy"), v)
        verify(j, i, d)
        with open(target / "profiles") as profiles:
            for line in profiles:
                buf = target / (line.split()[0] + ".bits")
                if save:
                    f.write(buf.read_bytes())
                else:
                    buf.write_bytes(f.read((N + 7) // 8))
        if save:
            f.write((target / "premium").read_bytes())
        else:
            (target / "premium").write_bytes(f.read())


if __name__ == "__main__":
    main()

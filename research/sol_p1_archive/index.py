"""Index pinned Git objects and compare archived tables. No games or solver calls."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
SOL = '3059c804181bd369c5e15da132fa946112adf61f'
NEON = '17ffdd6c13d6ca008307329ca08742cf2642267b'
ASTRA = '80f483d2516023b05961a4fa34be71465d04ec0a'
PANEL = '082eacb777798609345c65c225ea1030fdbd1e2e'
N = 'research/p1_shared/'
A = 'research/nine/p1/cross/validation/'
S = 'research/sol_natural/'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=HERE.parents[1])


def archive():
    files = {}
    for ref, paths in [
        (SOL, ['research/sol_p1', 'research/sol_exchange', S, 'support/guideline.json']),
        (PANEL, [N + f for f in ['PANEL_SPEC_V1.md', 'SHA256SUMS.txt',
                                 'panel_v1_dev24.jsonl', 'panel_v1_val24.jsonl']]),
        (NEON, [N + f for f in ['NEON_P1_FINAL_VAL_REPORT.md', 'VAL_PROTOCOL_FROZEN.md',
                                 'val_protocol_out', 'dev_protocol_out/refill_check.jsonl']]),
        (ASTRA, [A]),
    ]:
        names = git('ls-tree', '-r', '--name-only', ref, '--', *paths).decode().splitlines()
        for path in names:
            files[ref + ':' + path] = git('show', ref + ':' + path)
    return files


def tables(files):
    def rows(ref, path):
        return list(csv.DictReader(io.StringIO(files[ref + ':' + path].decode())))

    sol = rows(SOL, S + 'val.csv')
    nine = rows(ASTRA, A + 'summary.csv')
    bc = rows(NEON, N + 'val_protocol_out/summary.csv')
    assert len(sol) == len(nine) == len(bc) == 24
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow('case_id group n r w g D Sol_F Sol_FU Nine_A Nine_AU Nine_B Nine_BU '
                    'BC4_L1_raw BC4_U1 BC4_L2 BC4_U2'.split())
    for i, (s, a, b) in enumerate(zip(sol, nine, bc, strict=True), 1):
        name = f'p1_val_{i:02}_{2026121000+i}'
        assert name == a['case_id'] == b['case_id'] and s['id'] == f'val{i:02}'
        assert s['group'] == ('dead' if i % 2 else 'mid')
        assert a['mode'] == ('dead_tail' if i % 2 else 'finite_projection')
        assert b['regime'] == ('true_endgame_finite' if i % 2 else 'midgame_continuous_refill')
        assert s['n'] == a['n'] and s['r'] == a['r'] == b['r_true']
        assert s['w'] == a['w'] == b['w_true'] and s['g'] == a['g'] == b['g']
        assert s['D'] == a['N'] == b['denom']
        assert [s[k] for k in ('A','AU','B','BU')] == [a[k] for k in ('LA','UA','LB','UB')]
        writer.writerow([name] + [s[k] for k in 'group n r w g D F FU A AU B BU'.split()]
                        + [b[k] for k in 'l1_compat u1 l2_compat u2'.split()])
    return out.getvalue()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    files = archive()
    hashes = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                     for name, data in sorted(files.items()))
    for path, content in [('validation.csv', tables(files)), ('objects.sha256', hashes)]:
        if args.write:
            (HERE / path).write_bytes(content.encode())
        else:
            assert (HERE / path).read_bytes() == content.encode(), path
    print(len(files), 'pinned objects, 24 aligned sources, identical Nine bounds')

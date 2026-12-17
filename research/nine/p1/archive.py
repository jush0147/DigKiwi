"""Join the published P1 summaries by source. No search, simulation or training."""
import csv, io, subprocess
from pathlib import Path

pins = {
    'astra': ('80f483d2516023b05961a4fa34be71465d04ec0a', 'research/nine/p1/cross/validation/summary.csv'),
    'neon': ('17ffdd6c13d6ca008307329ca08742cf2642267b', 'research/p1_shared/val_protocol_out/summary.csv'),
    'sol': ('3059c804181bd369c5e15da132fa946112adf61f', 'research/sol_natural/val.csv'),
}

def table(name, key):
    rev, path = pins[name]
    data = subprocess.check_output(['git', 'show', rev + ':' + path], text=True)
    rows = list(csv.DictReader(io.StringIO(data)))
    indexed = {r[key]: r for r in rows}
    assert len(indexed) == len(rows) == 24
    return indexed

def main():
    astra = table('astra', 'id')
    neon = table('neon', 'case_id')
    sol = table('sol', 'id')
    rows = []
    for i in range(1, 25):
        a = astra[str(i)]
        b = neon[a['case_id']]
        s = sol[f'val{i:02}']
        assert (a['mode'], s['group'], b['regime']) == (
            ('dead_tail', 'dead', 'true_endgame_finite') if i % 2 else
            ('finite_projection', 'mid', 'midgame_continuous_refill'))
        for x, y in zip('n r w g N LA UA LB UB gap'.split(), 'n r w g D A AU B BU loss2'.split()):
            assert a[x] == s[y], (i, x, y)
        for x, y in zip('r w g N'.split(), 'r_true w_true g denom'.split()):
            assert a[x] == b[y], (i, x, y)
        rows.append(dict(case_id=a['case_id'], mode=a['mode'], n=a['n'], r=a['r'], w=a['w'],
                         g=a['g'], N=a['N'], sol_free_L=s['F'], sol_free_U=s['FU'],
                         nine_A_L=a['LA'], nine_A_U=a['UA'], nine_B_L=a['LB'], nine_B_U=a['UB'],
                         bc4_A_L=b['l1_compat'], bc4_A_U=b['u1'], bc4_B_L=b['l2_compat'], bc4_B_U=b['u2']))
    with Path(__file__).with_name('archive.csv').open('w') as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

if __name__ == '__main__':
    main()

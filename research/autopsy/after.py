"""Analyses chosen after seeing the results. Usage: python3 after.py DIR"""
import contextlib, io, sys
__file__ = __file__.replace('after.py', 'evaluate.py')
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(__file__).read())
I = {k: i for i, k in enumerate(names)}
def show(name, v, unit='+.4f'):
    a, lo, hi = ci(v)
    print(f'  {name:44s} {a:{unit}} [{lo:{unit}}, {hi:{unit}}]')
g = lambda k: (lambda p, x: x[p[I[k]], 1])
print('gain beyond other dice, rows per board')
for k in names[4:]:
    show(k, gain[k] - gain['dice'])
show('x64 - x16', gain['x64'] - gain['x16'])
show('x16 beams margin - x16 beams', gain['x16 beams margin'] - gain['x16 beams'])
show('x16 narrow leaf - x16 residual leaf', gain['x16 narrow leaf'] - gain['x16 residual leaf'])
print('what the rollouts still add, rows per board')
for k in ['x16', 'x64', 'x16 beams', 'x16 deeper', 'x16 narrow leaf']:
    show('rollouts - ' + k, gain['rollouts'] - gain[k])
print('boards by whether 768 worlds leave the lock of V2 Wide')
for name, on in [('left', lambda p: p[I['x64']] != 0), ('kept', lambda p: p[I['x64']] == 0)]:
    part = mean(lambda p, x: on(p))
    show(f'{name}: share of boards', part, '.3f')
    show(f'{name}: share of the gain of rollouts', mean(lambda p, x: on(p) * x[p[1], 1]) / gain['rollouts'], '.3f')
    for k in ['rollouts', 'dice', 'x64', 'x16 beams', 'x16 deeper', 'x16 narrow leaf', 'x16 residual leaf']:
        show(f'{name}: {k}', mean(lambda p, x: on(p) * x[p[I[k]], 1]) / part)
print('pieces per 100 rows if every such board were repaired (mistakes per board / rows per lock, 185 pieces)')
rate = draws.shape[1] * 270
for k in ['rollouts', 'dice', 'x16', 'x64', 'x16 beams', 'x16 deeper', 'x16 narrow leaf']:
    total = mean(g(k)) * size[draws].sum(1) / rate
    show(k, total / (t[2] / t[1]) * 185, '.2f')

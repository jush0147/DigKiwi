"""hours.py     Records an hour at 156, model only: patient_rule.py's model with the free lucky choice (no extra time) and with step ten's trials."""
import sys, os, math; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); sys.argv = ['', '156', '.4']
import contextlib, io, numpy as np
with contextlib.redirect_stdout(io.StringIO()): import patient_rule as m
piece = math.log(1.84) / .57
for name, times, secs in (('free choice', (1.20, 1.54, 1.97), (.25,)), ('trials', (1.32, 1.84, 2.43), (.6, .9))):
    for sec in secs:
        out = []
        for q in times:
            m.G = math.log(q) / piece; r = m.play(m.lo, lambda i: m.x <= m.T + 20 - m.MEAN, sec); out.append(r[0] / m.b[0])
        print(f'{name}, {sec} s a lock after the line at 176 expected pieces: x{out[1]:.2f} [{out[0]:.2f}, {out[2]:.2f}] an hour')

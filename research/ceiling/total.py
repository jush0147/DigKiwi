"""total.py     The table of hours: hits a start of V2 Wide 48 Luck (#330, #285), at most 360 starts an hour, and the room in the next lock from cap.txt less what fit-*.txt says it reads too high."""
from math import exp
for name, P, luck, T, n, room in (('165', 1.42e-4, 1.38, 1.2, 137, (1.36, 1.64, 1.92)), ('160', 1.72e-6, 1.58, 1.67, 132, (1.53, 1.9, 2.24)), ('156', 1.81e-8, 1.84, 1.67, 128, (1.53, 1.9, 2.24))):
    h = 1 / (360 * P); f = [exp(T * .535 * s / 100 * n) / luck for s in room]; print(f'{name}: perfect leaving {h:,.0f} h; left for the player x' + ' x'.join(f'{x:.1f}' for x in f) + '; all of it, last rows x1.125 too: ' + ', '.join(f'{h / x / 1.125:,.0f} h' for x in f))

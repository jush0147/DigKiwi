"""How much more would shorter games give? The frozen method of rule.py and evaluate.py with other least times per entry. Added after the study.
Usage: python3 floor.py NAME LOCKS_PER_SECOND LEAST_SECONDS SECONDS_TO_START"""
import sys, json, glob, io, contextlib, os
sys.path.insert(0, '.'); sys.dont_write_bytecode = True
import rule
case = sys.argv[1]; pace, least, setup = map(float, sys.argv[2:5])
rule.SETUP = setup; rule.CASES.clear(); rule.CASES[case] = (pace, least); rule.TARGETS = (159, 161)
games = rule.load('fit'); m = rule.model(games, 1); m0 = rule.model(games, 0)
R = {f'{n}/{t}/{case}': rule.solve(q, t, case)[1] for n, q in (('score', m), ('rows', m0)) for t in (159, 161)}
R = json.loads(json.dumps(R))
src = open('evaluate.py').read().replace("json.load(open('results/rules.json'))", 'R').replace('from rule import CASES, STEP, TARGETS, load, seconds', 'from rule import CASES, STEP, TARGETS, load, seconds')
b = io.StringIO()
with contextlib.redirect_stdout(b): exec(src)
print(f'### {case}: {pace:g} locks/s, at least {least:g} s per entry, {setup:g} s to start'); print('\n'.join(l for l in b.getvalue().splitlines() if l.strip()))

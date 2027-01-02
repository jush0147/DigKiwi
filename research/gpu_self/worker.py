"""worker.py     Runs on the Colab machine. Takes the jobs in jobs.txt of the code branch one after the other (NAME, then the settings of learn.py), and pushes logs and networks to the runs
branch every few minutes, so that the experiments can be steered from GitHub. A job that is taken out of jobs.txt while it runs is stopped. Ends after IDLE minutes without work, or at a line STOP. A job left over from a worker that broke off is ended first."""
import os, subprocess as sp, sys, time, shutil
CODE, RUNS = 'research/opus/gpu-self', 'research/opus/gpu-self-runs'; URL = os.environ.get('REMOTE', 'https://github.com/jush0147/DigKiwi.git'); IDLE = float(os.environ.get('IDLE', 40)); BEAT = float(os.environ.get('BEAT', 150))
HERE = os.path.abspath(os.environ.get('ROOM', 'room')); code, runs, out = (os.path.join(HERE, x) for x in ('code', 'runs', 'out'))
def git(d, *a, ok=False):
    r = sp.run(['git', '-C', d, *a], capture_output=True, text=True)
    if r.returncode and not ok: raise RuntimeError(' '.join(a) + ': ' + r.stderr[-400:])
    return r
def jobs():
    """The newest list, or None when GitHub does not answer."""
    if git(code, 'fetch', '-q', '--depth', '1', 'origin', CODE, ok=True).returncode: return None
    git(code, 'reset', '-q', '--hard', 'FETCH_HEAD'); L = [l.split() for l in open(os.path.join(code, 'research/gpu_self/jobs.txt')) if l.strip() and l[0] != '#']; return [(l[0], l[1:]) for l in L]
def push(names, big, note):
    d = os.path.join(runs, 'research/gpu_self/runs'); os.makedirs(d, exist_ok=True)
    for n in names:
        for e in ['.log', '.txt'] + ['.npz'] * big:
            if os.path.exists(os.path.join(out, n + e)): shutil.copy(os.path.join(out, n + e), d)
    git(runs, 'add', '-A')
    if git(runs, 'diff', '--cached', '--quiet', ok=True).returncode: git(runs, 'commit', '-qm', note + ' [skip ci]')
    for _ in range(3):
        if not git(runs, 'push', '-q', 'origin', 'HEAD:' + RUNS, ok=True).returncode: return True
        git(runs, 'fetch', '-q', 'origin', RUNS, ok=True); git(runs, 'rebase', '-q', 'FETCH_HEAD', ok=True); time.sleep(5)
    print('could not push, will try again', flush=True); return False
def setup():
    os.makedirs(out, exist_ok=True)
    if not os.path.exists(code): sp.run(['git', 'clone', '-q', '--depth', '1', '--branch', CODE, URL, code], check=True)
    if not os.path.exists(runs):
        if sp.run(['git', 'clone', '-q', '--depth', '1', '--branch', RUNS, URL, runs], capture_output=True).returncode: sp.run(['git', 'clone', '-q', '--depth', '1', '--branch', CODE, URL, runs], check=True)
    for k in ('user.name', 'user.email'): git(runs, 'config', k, os.environ[k.replace('.', '_').upper()])
def main():
    sp.run(['pkill', '-f', out + '/']); time.sleep(3); setup(); d = os.path.join(runs, 'research/gpu_self/runs'); quiet = time.time()
    while True:
        L = jobs() or []
        if any(n == 'STOP' for n, _ in L): print('told to stop'); break
        L = [(n, a) for n, a in L if not os.path.exists(os.path.join(d, n + '.done'))]
        if not L:
            if time.time() - quiet > 60 * IDLE: print('nothing to do'); break
            time.sleep(min(60, BEAT)); continue
        n, a = L[0]; print(time.strftime('%H:%M:%S'), 'job', n, *a, flush=True); prog = a.pop(0) if a and a[0].endswith('.py') else 'learn.py'
        old = os.path.join(d, n + '.npz')
        if os.path.exists(old) and not os.path.exists(os.path.join(out, n + '.npz')): shutil.copy(old, out); shutil.copy(old[:-3] + 'log', out)     # go on after a lost machine
        p = sp.Popen([sys.executable, '-u', prog, os.path.join(out, n), *a], cwd=os.path.join(code, 'research/gpu_self'), stdout=open(os.path.join(out, n + '.txt'), 'a'), stderr=sp.STDOUT); beat = 0; cut = False
        while p.poll() is None:
            t = time.time()
            while p.poll() is None and time.time() - t < BEAT: time.sleep(2)
            beat += 1; now = None
            try:                                                              # nothing that goes wrong here may end the whole run
                push([n], beat % 8 == 0, 'Progress of ' + n); now = jobs(); log = os.path.join(out, n + '.log'); last = open(log).read().splitlines()[-1:] if os.path.exists(log) else []; print(*[x[:150] for x in last] or ['no line yet'], flush=True)
            except Exception as e: print('trouble, going on:', repr(e)[:300], flush=True)
            if p.poll() is None and now is not None and n not in [x for x, _ in now]: print('taken off the list:', n, flush=True); p.terminate(); p.wait(); cut = True
        os.makedirs(d, exist_ok=True); open(os.path.join(d, n + '.done'), 'w').write('stopped\n' if cut else f'{p.returncode}\n'); push([n], True, 'Result of ' + n); quiet = time.time()
if __name__ == '__main__': main()

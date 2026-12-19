"""Use the original fuzzer on the base it was written to instrument."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / 'research/reach_audit'


def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        files = ['Cargo.toml','Cargo.lock','support','blockfish-engine','blockfish-client','block-stacker','models']
        archive = subprocess.check_output(['git','archive','576db441',*files], cwd=ROOT)
        subprocess.run(['tar','-x','-C',td],input=archive,check=True)
        script = (AUDIT/'fuzz_landings.py').read_text()
        script = script.replace('REPO = Path("/home/antigravity/jush0147/DigKiwi")',f'REPO = Path({str(td)!r})')
        out=subprocess.check_output([sys.executable,'-c',script])
        assert json.loads(out)==json.loads((AUDIT/'results/fuzz_landings.json').read_text())
        print('Matched all V0/V1/V2 counts and witnesses on 350,000 board-piece pairs')


if __name__=='__main__':
    main()

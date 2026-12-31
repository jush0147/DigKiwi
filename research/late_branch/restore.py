"""Restore the three original commit objects from published trees, without moving refs."""
from pathlib import Path
import subprocess

base = '8ba0695dca2d2cd6828596282dd878c87d278619'
stages = [
    ('ed161581f2922841c273ffe0d4ecff7ac4db4800', '9db203fd4b163d436dd82a680513a573aa6ae41c',
     1798702303, 'Freeze late commitment test and one public six-lock correction before drawing seeds'),
    ('ba7c8ea27d543c0a6256e4d4e010133c64adfa9d', '3e47383857f08bf2cf136093d48bd4cbb8eb9f47',
     1798715741, 'Register 64 unconditional starts for the frozen late decision study'),
    ('c16627b51108668b6533f1be54fbb971c4756d75', '2198fd836733603b32c73fdc363f0d5a34001648',
     1798717065, 'Astra 1: test late commitments on 64 paired starts and prove a four-lock reversal')
]

def git(*args, data=None):
    return subprocess.check_output(['git', *args], input=data, cwd=Path(__file__).resolve().parent)

def restore():
    parent = base
    header = git('cat-file', 'commit', parent).split(b'\n\n')[0].splitlines()
    identities = [line.rsplit(b' ', 2)[0] for line in header if line.startswith((b'author ', b'committer '))]
    assert len(identities) == 2
    for oid, tree, stamp, subject in stages:
        assert git('cat-file', '-t', tree) == b'tree\n'
        raw = f'tree {tree}\nparent {parent}\n'.encode()
        for identity in identities:
            raw += identity + f' {stamp} +0000\n'.encode()
        raw += f'\n{subject}\n'.encode()
        args = ('hash-object', '-t', 'commit', '--stdin')
        assert git(*args, data=raw).decode().strip() == oid
        actual = git(*args, '-w', data=raw).decode().strip()
        assert actual == oid
        print(actual, tree)
        parent = oid

if __name__ == '__main__':
    restore()

"""Avoid CPython 3.12's C-recursion ceiling inside functools.cache on deep DAGs.
Only family.py's memoization wrapper changes. Use the registered entry point unchanged.
"""
from pathlib import Path
import runpy
import family

def memo(f):
    table={}
    def get(*args):
        if args not in table:table[args]=f(*args)
        return table[args]
    get.cache_clear=table.clear
    return get

if __name__=='__main__':
    family.cache=memo
    runpy.run_path(str(Path(__file__).with_name('price_demand.py')),run_name='__main__')

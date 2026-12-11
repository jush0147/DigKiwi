"""Process completed baselines without depending on process completion order."""
import time
from concurrent.futures import ThreadPoolExecutor
from batch import panel, raw
from openings import run
from solve import solve

def both(task):
    name=task[0]
    if not (raw/f"{name}.result").exists(): solve(task)
    if not (raw/f"{name}.openings").exists(): run(task)
if __name__=="__main__":
    pending={t[0]:t for t in panel()}
    with ThreadPoolExecutor(3) as pool:
        futures=[]
        while pending:
            for name in list(pending):
                if (raw/f"{name}.json").exists(): futures.append(pool.submit(both,pending.pop(name)))
            for f in futures:
                if f.done(): f.result()
            if pending: time.sleep(3)
        for f in futures:f.result()

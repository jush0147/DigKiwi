"""Single-process batch timings. Save all samples, require bit equality."""
import json
import time
import resource
import subprocess
import sys
from pathlib import Path

def run(args, source, check):
    start = time.perf_counter()
    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    with open("target/" + source,"rb") as f:
        p = subprocess.run(args, stdin=f, stdout=subprocess.PIPE, stderr=subprocess.PIPE,check=True)
    wall = time.perf_counter() - start
    cpu2 = resource.getrusage(resource.RUSAGE_CHILDREN)
    check(p.stdout)
    print(" ".join(args),source,round(wall,5),round(cpu2.ru_utime-cpu.ru_utime,5),round(cpu2.ru_stime-cpu.ru_stime,5),p.stderr.decode().strip().replace("\n"," ") or "-",flush=True)

def stored(name):
    def test(data):
        assert Path("target",name).read_bytes()==data
    return test

def compare(data):
    exact = iter(open("target/exact"))
    for (_, _, _, masks), row in zip(map(json.loads,data.splitlines()),exact,strict=True):
        for (a,b,c),v in zip(masks,row.split()[1:],strict=True):
            assert (int(a,16)|int(b,16)|int(c,16))==int(v,16)

binary="target/release/refill-gate"
if __name__=="__main__":
    print("command input wall_s user_s sys_s counters")
    if "old" in sys.argv:
        rows = [line for line in open("target/data") if len(json.loads(line)[2])==6]
        assert len(rows)==3263
        Path("target/six").write_text("".join(rows))
        run(["../incremental_refill/target/release/incremental-refill","0","cold"],"six",compare)
    modes=["","full","raw","full exact","exact","exact forward"]
    for i in range(3):
        for mode in modes[::(-1)**i]:
            run([binary]+mode.split(),"data",stored({"":"gate","full":"full"}.get(mode,"exact")))

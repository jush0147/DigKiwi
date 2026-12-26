from measure8 import *
from concurrent.futures import ThreadPoolExecutor

def verify(build,dst):
    jobs=[j for x in cases() for j in x[3]]
    def run(chunk):
        data=encode([*rules(),*chunk])
        fast=subprocess.check_output([build/'rescue'],input=data,text=True)
        slow=subprocess.check_output([build/'rescue','full'],input=data,text=True)
        assert fast==slow
        return fast
    with ThreadPoolExecutor(4) as threads:
        raw=''.join(threads.map(run,[jobs[i:i+7] for i in range(0,len(jobs),7)]))
    (build/'both').write_text(raw)
    analyse(raw,dst)
if __name__=='__main__':verify(*map(Path,sys.argv[1:]))

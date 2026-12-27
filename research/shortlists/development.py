from census import *
from proof import proof
from panel_run import analyze
def dev(b,d):
    proof(b,d)
    for src in ('option_value/results','equal_time/blind','frontier5/blind','delay/blind','deadline_cost/blind'):
        label=src.split('/')[0]
        if label=='delay':
            analyze(b,ROOT/src,d/label)
        else:
            census(b,ROOT/src,d/label,64)
if __name__=='__main__':dev(*map(Path,sys.argv[1:]))

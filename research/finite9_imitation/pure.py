"""Separate new seeds to evaluate the short-only training arm."""
from games import run,sys
from report import main

cases=[(t,s+i) for i in range(12) for t,s in (("fresh9",11713248501),("cap9",11758296401))]
arms=("base","only","uniform")
if __name__=="__main__":
    if sys.argv[1]!="audit":
        run(sys.argv[1],arms[:2],cases,"pure",arms[:2])
        run(sys.argv[1],arms[2:],cases,"pure",arms)
    main(cases,arms,"pure","pure.json")

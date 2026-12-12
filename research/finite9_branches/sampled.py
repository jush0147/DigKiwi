"""Independent full games with reserve diversity inside sampled-world search."""
from cohort import CASES,run,sys
from evaluate import save,summary

NEW=[(t,s+i) for i in range(20) for t,s in (("fresh9",12616432101),("cap9",12649153201))]


def main(scratch):
    assert not set(NEW)&set(CASES)
    groups=run(scratch,"sampled",NEW,("base","world_reserve"))
    report=summary(groups)
    for k,rows in groups.items():
        counts=[t["performance"]["searches"][0]["branches"]["world_promotions"] for g in rows for t in g["turns"]]
        assert (sum(counts)>0)==(k=="world_reserve")
        report[k].update(promoted=sum(counts),active=sum(x>0 for x in counts))
    save("sampled",report,scratch=="audit")


if __name__=="__main__":
    main(sys.argv[1])

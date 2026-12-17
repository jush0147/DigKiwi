"""Remove one loss at a time. Keep regularization and route weights unchanged."""
import hashlib
import json
import numpy as np
import reg_fit as reg

folder = reg.out/"loss"
arms = dict(joint=(1,1),imitate=(1,0),cost=(0,1))


def main():
    folder.mkdir(exist_ok=True)
    reg.prepare()
    mask = np.ones(len(reg.y),dtype=bool)
    wt = reg.weight/reg.weight.sum()
    report = dict(games=len(reg.counts),steps=len(reg.y),candidates=len(reg.base))
    def metrics(d):
        return {name:float(wt@v) for name,v in reg.evaluate(d)[0].items()}
    report["base"] = metrics(np.zeros(122))
    rng = np.random.default_rng(1903)
    point = rng.normal(size=122)*.002
    direction = rng.normal(size=122)
    direction /= np.linalg.norm(direction)
    for name,(ce,val) in arms.items():
        def objective(d):
            return reg.evaluate(d,wt,1.,ce,val)
        eps = 1e-6
        numeric = (objective(point+eps*direction)[0]-objective(point-eps*direction)[0])/(2*eps)
        np.testing.assert_allclose(numeric,objective(point)[1]@direction,atol=1e-6,rtol=0)
        d,n = reg.fit(mask,1.,ce,val)
        lines = reg.lines.copy()
        for j,a in [(5,reg.dense+d[:90]),(-1,reg.w3+d[90:])]:
            lines[j]=" ".join(f"{v:.9g}" for v in a)
        model = ("\n".join(lines)+"\n").encode()
        if name=="joint":
            assert model==(reg.out/"multi/small.txt").read_bytes()
        else:
            (folder/(name+".txt")).write_bytes(model)
        report[name] = dict(**metrics(d),iterations=n,norm=float(np.linalg.norm(d)),
                            ce_weight=ce,value_weight=val,sha256=hashlib.sha256(model).hexdigest())
        print(name,report[name],flush=True)
    (folder/"fit.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main()

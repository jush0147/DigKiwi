"""Check archive identity and common futures independently of learned scores."""
from common import IM,ex
from routes import routes
from train import pairs


def check():
    states,paths=routes()
    saved=ex.load(IM/"data/routes.jsonl.gz")
    assert len(states)==35935
    for r,p in zip(paths,saved,strict=True):
        steps=r.pop("steps")
        assert all(r[k]==p[k] for k in r) and len(steps)==len(p["indices"])
    edges=pairs(paths)
    assert len(edges)==2976
    print(len(paths),"routes,",len(edges),"pairs,",sum(d==0 for _,_,d,_ in edges),"ties")


if __name__=="__main__":
    check()

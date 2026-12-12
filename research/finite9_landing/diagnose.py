"""Development only: compare LOO predictions on the same seven sources."""
from fit import DATA,save,sys,json,np

def errors(rows):
    costs=np.array([r["delta"] for r in rows])
    y=costs.mean(axis=1)
    pred=np.array([r["loo"] for r in rows])
    return dict(n=len(rows),nonzero=int(np.count_nonzero(y)),
                correct=int(((pred<0)==(y<0))[y!=0].sum()),mse=float(((y-pred)**2).mean()),
                zero=float((y**2).mean()))

def main(out):
    report={}
    for name,file in [("fit","weights"),("expanded_fit","expanded")]:
        rows=json.loads((DATA/(name+".json")).read_text())["events"]
        w=np.array(json.loads((DATA/(file+".json")).read_text()))
        x=np.array([r["diff"] for r in rows])
        d=np.array([r["delta"] for r in rows])
        y=d.mean(axis=1)
        pred=x@w
        actual=np.sign(d[:,0])
        repeat=np.sign(d[:,1:].sum(axis=1))
        report[name]=dict(loo=errors(rows),matched_seven=errors(rows[:7]),
            train_mse=float(((y-pred)**2).mean()),train_rank=int(np.linalg.matrix_rank(x)),
            changing_features=int(np.any(x!=0,axis=0).sum()),
            both_signs=int(((d.min(axis=1)<0)&(d.max(axis=1)>0)).sum()),
            three_strict=int(((d.min(axis=1)>0)|(d.max(axis=1)<0)).sum()),
            sign_repeat=int((actual*repeat>0).sum()),sign_reverse=int((actual*repeat<0).sum()),
            any_tie=int((actual*repeat==0).sum()))
    print(report)
    save("diagnostics",report,out)

if __name__=="__main__":
    main(sys.argv[1])

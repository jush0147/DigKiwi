"""Small nested learning curves, never used for selecting a deployed model."""
from capacity import X,Y,W,RNG,metrics,ex,DATA,np,MLPClassifier,StratifiedKFold


def curve():
    rows=[]
    for rep in range(10):
        folds=list(StratifiedKFold(7,shuffle=True,random_state=RNG+rep).split(X,Y))
        for k in (2,4,6):
            pred={a:np.zeros(len(Y)) for a in ["ridge","mlp"]}
            for i,(tr,te) in enumerate(folds):
                # Circular, nested subsets of the six other folds.
                ids=np.concatenate([folds[(i+j)%7][1] for j in range(1,k+1)])
                assert len(set(ids)&set(te))==0 and sum(Y[ids]>0)==k
                scale=np.maximum(np.sqrt(np.mean(X[ids]**2,axis=0)),0.5)
                x,y,w=X[ids]/scale,Y[ids],W[ids]
                b=np.linalg.solve((x.T*w)@x+0.22*w.sum()*np.eye(x.shape[1]),(x.T*w)@y)
                pred["ridge"][te]=X[te]/scale@b-0.35
                model=MLPClassifier(hidden_layer_sizes=(32,),activation="tanh",solver="lbfgs",
                                    random_state=RNG,alpha=1e-4,tol=1e-8,max_iter=600)
                model.fit(x,y,sample_weight=w)
                pred["mlp"][te]=model.predict_proba(X[te]/scale)[:,1]-0.5
            for name,values in pred.items():
                rows.append(dict(rep=rep,positives=k,model=name,scores=values.tolist(),**metrics(Y,values)))
    ex.save(DATA/"curve.json",rows)
    for a in pred:
        for k in (2,4,6):
            matching=[r for r in rows if r["model"]==a and r["positives"]==k]
            print(a,k,{key:round(float(np.mean([r[key] for r in matching])),3) for key in ("tp","fp","ap","auc")})


if __name__=="__main__":
    curve()

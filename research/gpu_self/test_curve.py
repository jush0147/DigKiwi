"""test_curve.py NET     curve.think: two locks with every board kept must be as good as the best of all pairs. NET: a network of curve.py."""
import os,sys; os.environ['TALL']='17'; N=sys.argv[1]; sys.argv=['x','y','tall=17','race=30','places=128','beam=128','depth=2','games=24','wide=256','mid=128']; 
import jax, jax.numpy as jnp, numpy as np, learn as M, curve, cheese as C
P=M.P; w,r=M.net(N); k=jax.random.key(2); n=24; s=C.fresh(k,n,30); bad=0; tot=0; worst=0
def after(s,i,t): a=jax.tree.map(lambda q:M.pick(q,i[:,None]),t); return jax.tree.map(lambda q:q[:,0],C.known(s,a))
@jax.jit
def pairs(s,m,b):
    def one(i):
        i=jnp.full(n,i); z=M.ahead(after(s,i,m)); m2,_=C.choices(z,128,P.rounds); v2,_,_=curve.chances(w,z,m2,b-1); v1,out,won=curve.chances(w,s,m,b); f=lambda x:M.pick(x,i[:,None])[:,0]; return jnp.where(~f(m['real']),-1e6,jnp.where(f(out),-40,jnp.where(f(won),40,v2.max(1))))
    return jax.lax.map(one,jnp.arange(128)).T
think=jax.jit(lambda s,b:curve.think(w,s,b,0))
for t in range(40):
    b=jnp.full(n,60-t); m,_=C.choices(s,128,P.rounds); Q=pairs(s,m,b); j=think(s,b); d=Q.max(1)-M.pick(Q,j[:,None])[:,0]; tot+=n; bad+=int((d>1e-3).sum()); worst=max(worst,float(d.max())); s=C.reveal(jax.random.fold_in(k,t),after(s,Q.argmax(1),m))
print('positions',tot,'another lock that is worse',bad,'worst',worst)

"""Puts leaning houses upright in the photo: roofs move over their outline, ground hidden behind the leaning walls is filled from around it."""
import pickle,os,numpy as np,shapely as sh
from shapely.affinity import translate
from scipy.spatial import cKDTree
from rasterio import features
from affine import Affine
import base
class Upright:
    def __init__(s,W):
        f=W+'/upright.pkl'
        if not os.path.exists(f):
            R=pickle.load(open(W+'/recs.pkl','rb')); q=np.load(W+'/lean.npz'); t=cKDTree(q['X']); o=[]
            for r in R:
                c0=sh.union_all([g for g,_,_ in r['parts']]).centroid; d,j=t.query((c0.x,c0.y),k=3)
                j=j[d<=max(d[0]+1,60)] if d[0]>1 else j[:1]; cam=q['cam'][np.bincount(q['pick'][j]).argmax()]
                for g,fl,h in r['parts']:
                    h-=r['ground']
                    if h<5 or d[0]>400: continue
                    k=(np.array([c0.x,c0.y])-cam)/float(q['Hf']); n=max(2,int(np.hypot(*k)*h/1.2)+1); o.append((g,k[0]*h,k[1]*h,h,sh.union_all([translate(g,k[0]*h*v,k[1]*h*v) for v in np.linspace(0,1,n)]).buffer(.35)))
            pickle.dump(sorted(o,key=lambda x:x[3]),open(f,'wb'))
        s.L=pickle.load(open(f,'rb')); s.t=sh.STRtree([x[4] for x in s.L])
    def fill(s,a,bad):
        """push-pull: average what is known at ever coarser scales, then hand it back down"""
        w=(~bad).astype('f4'); A=a.astype('f4')*w[...,None]; P=[(A,w)]
        while min(A.shape[:2])>4:
            m,n=A.shape[0]//2*2,A.shape[1]//2*2; A=A[:m,:n].reshape(m//2,2,n//2,2,-1).mean((1,3)); w=w[:m,:n].reshape(m//2,2,n//2,2).mean((1,3)); P.append((A,w))
        r=P[-1][0]/np.maximum(P[-1][1],1e-4)[...,None]
        for A,w in P[-2::-1]:
            u=r.repeat(2,0).repeat(2,1); u=np.pad(u,((0,max(0,A.shape[0]-u.shape[0])),(0,max(0,A.shape[1]-u.shape[1])),(0,0)),mode='edge')[:A.shape[0],:A.shape[1]]
            u=(u+np.roll(u,1,0)+np.roll(u,1,1)+np.roll(u,(1,1),(0,1)))/4; r=A+u*(1-w)[...,None]
        return r
    def __call__(s,T,X,Z,px,n,op):
        I=s.t.query(sh.box(X,Z,X+n*px,Z+n*px)); 
        if not len(I): return base.photo(T,X,Z,X+n*px,Z+n*px,n,n,op)
        I=sorted(I); m=int((max(abs(s.L[i][1])+abs(s.L[i][2]) for i in I)+12)/px); N=n+2*m; x0,z0=X-m*px,Z-m*px; a=base.photo(T,x0,z0,x0+N*px,z0+N*px,N,N,op); src=a.copy(); G=Affine(px,0,x0,0,px,z0)
        J=sorted(s.t.query(sh.box(x0,z0,x0+N*px,z0+N*px))); bad=features.rasterize([(s.L[i][4],1) for i in J],out_shape=(N,N),transform=G,dtype='u1')>0
        f=s.fill(src,bad|(src.max(-1)==0)); rng=np.random.default_rng(int(abs(X*7+Z))); a=np.where(bad[...,None],f+rng.normal(0,4,(N,N,1)),a)
        for i in I:
            g,dx,dz,h,_=s.L[i]; M=features.rasterize([(g,1)],out_shape=(N,N),transform=G,dtype='u1')>0; y,x=np.nonzero(M); u=np.clip(x+int(round(dx/px)),0,N-1); v=np.clip(y+int(round(dz/px)),0,N-1); c=src[v,u]; k=c.max(-1)>0; a[y[k],x[k]]=c[k]
        a=np.clip(a,0,255).astype('u1'); a[src.max(-1)==0]=0; return a[m:m+n,m:m+n]

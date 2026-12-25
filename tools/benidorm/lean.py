"""How far do tall houses lean in the photo?  Finds, per building, the shift of the roof outline (metres per metre of height) with the strongest edges, pooled over neighbours.  usage: python -I lean.py WORKDIR"""
import sys,os,pickle,numpy as np,shapely as sh
from scipy import ndimage as N
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import base
W=sys.argv[1]; R=pickle.load(open(W+'/recs.pkl','rb')); T=base.sheets(W); K=np.arange(-.26,.2601,.01); T_=np.load(W+'/mdt.npy',mmap_mode='r')
def one(i):
    r=R[i]; P=[(g,h-r['ground']) for g,f,h in r['parts'] if h-r['ground']>16 and g.area>40]
    if not P: return None
    hm=max(h for g,h in P); b=sh.union_all([g for g,_ in P]).bounds; m=.27*hm+4; x0,z0,x1,z1=b[0]-m,b[1]-m,b[2]+m,b[3]+m; n,k=int((x1-x0)*4),int((z1-z0)*4)
    a=base.photo(T,x0,z0,x0+n/4,z0+k/4,n,k)[...,:3].astype('f4').mean(-1); 
    if (a==0).mean()>.2: return None
    a=np.log(a+12); gx,gz=N.gaussian_filter(a,1.3,order=(0,1)),N.gaussian_filter(a,1.3,order=(1,0)); q=np.percentile(np.hypot(gx,gz),92); s=np.maximum(1,np.hypot(gx,gz)/q); gx/=s*q; gz/=s*q; S=np.zeros((len(K),len(K))); tot=0
    for g,h in P:
        hi=[o for o,h2 in P if h2>h+2 and o.distance(g)<.5]; e=np.array(g.exterior.simplify(.3).coords)
        for p,c in zip(e,e[1:]):
            L=np.hypot(*(c-p)); 
            if L<2.5: continue
            t=(c-p)/L; nn=np.array([t[1],-t[0]]); u=np.arange(.4,L-.3,.5)[:,None]; q_=p+u*t; mid=q_.mean(0)+nn*.5
            if any(sh.contains_xy(o,*mid) or sh.contains_xy(o,*(mid-nn)) for o in hi): continue
            X=(q_[:,0]-x0)*4-.5; Z=(q_[:,1]-z0)*4-.5; dz,dx=np.meshgrid(K*h*4,K*h*4,indexing='ij'); c1=[(Z+dz[...,None]).ravel(),(X+dx[...,None]).ravel()]
            v=N.map_coordinates(gx,c1,order=1)*nn[0]+N.map_coordinates(gz,c1,order=1)*nn[1]; S+=abs(v.reshape(len(K),len(K),-1).mean(-1))*L; tot+=L
    if tot<12: return None
    S/=tot; return i,(b[0]+b[2])/2,(b[1]+b[3])/2,hm,tot,(S-S.mean())/S.std()
if __name__=='__main__':
    with ProcessPoolExecutor(10) as ex: O=[o for o in ex.map(one,range(len(R)),chunksize=16) if o]
    X=np.array([o[1:5] for o in O]); S=np.stack([o[5] for o in O]); print(len(O),'tall buildings'); out={}
    solo=[]; pooled=[]
    for n,o in enumerate(O):
        d=np.hypot(*(X[:,:2]-X[n,:2]).T); w=np.exp(-(d/170)**2)*np.minimum(X[:,2],90)**.5; w[n]*=2; M=np.tensordot(w,S,1); M=N.gaussian_filter(M,1.); j,i=np.unravel_index(M.argmax(),M.shape); pk=(K[i],K[j])
        # fine choice of this house alone, near the common value
        kk=np.hypot(K[None,:]-pk[0],K[:,None]-pk[1]); s=N.gaussian_filter(S[n],.5)-20*(kk>.045)-kk*12; j2,i2=np.unravel_index(s.argmax(),s.shape); out[O[n][0]]=(float(K[i2]),float(K[j2])); pooled.append(pk); solo.append((K[i2],K[j2]))
    # a roof moves away from the point below the camera: shift/height = (house - camera)/flying height.  Find the few camera positions that explain the whole town
    from collections import Counter
    a=np.array(solo); big=X[:,2]>25; best=None
    for Hf in range(5000,7001,100):
        n=X[big,:2]-a[big]*Hf; c=Counter(map(tuple,np.round(n/150).astype(int))); v=sum(k*k for k in c.values())
        if best is None or v>best[0]: best=(v,Hf)
    Hf=best[1]; n=X[big,:2]-a[big]*Hf; left=np.ones(len(n),bool); C=[]
    while left.sum()>5:
        d=np.hypot(*(n[:,None]-n[None]).transpose(2,0,1)); j=((d<130)&left[None]).sum(1)*left; i=j.argmax()
        if j[i]<6: break
        c=np.median(n[(d[i]<130)&left],0); w=np.hypot(*(n-c).T)<220; C.append((*c,int((w&left).sum()))); left&=~w
    print('flying height',Hf,'cameras',[(int(x),int(z),v) for x,z,v in C]); C=np.array(C)
    out={}; pick=[]; sc=np.zeros((len(O),len(C)))
    for n_ in range(len(O)):
        for ci,c in enumerate(C):
            k=(X[n_,:2]-c[:2])/Hf; u=(k-K[0])/.01; sc[n_,ci]=N.map_coordinates(N.gaussian_filter(S[n_],.7),[[u[1]],[u[0]]],order=1,mode='constant',cval=-3)[0]
    for n_ in range(len(O)):
        d=np.hypot(*(X[:,:2]-X[n_,:2]).T); w=np.exp(-(d/110)**2)*np.minimum(X[:,2],90)**.5; w[n_]*=2; ci=(w@sc/w.sum()-np.hypot(*(C[:,:2]-X[n_,:2]).T)/9000).argmax(); pick.append(ci)
    pick=np.array(pick); print('houses per camera',np.bincount(pick,minlength=len(C)),'fit',sc[np.arange(len(O)),pick].mean().round(2)); np.savez(W+'/lean.npz',X=X[:,:2],cam=C[:,:2],pick=pick,Hf=Hf)

"""Beach umbrellas read off the photo -> umbrellas.bin (x, z, colour as float32).  usage: python -I umbrellas.py WORKDIR OUT"""
import sys,os,pickle,numpy as np,shapely as sh
from scipy import ndimage as N
from shapely.geometry import Polygon
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import base
W,out=sys.argv[1:3]; T=base.sheets(W); O=pickle.load(open(W+'/osm.pkl','rb')); B=[Polygon(r[0]).buffer(1.5) for t,k,r in O if t.get('natural')=='beach' and k!='inner' and k!='node' and len(r[0])>3]; R=[]; px=.25
yy,xx=np.mgrid[-5:6,-5:6]; disk=(np.hypot(xx,yy)<=2.4)
def job(t):
    k,X,Z=t; g=B[k]; R=[]; a=base.photo(T,X-5,Z-5,X+205,Z+205,840,840)[...,:3].astype('f4'); r,gr,b=[N.gaussian_filter(a[...,c],.7) for c in range(3)]; m=(b-r>13)&(b>gr+1)&(b>62)       # the blue municipal ones
    m=N.binary_opening(N.binary_closing(m),disk); d=N.gaussian_filter(N.distance_transform_edt(m),.8); pk=(d==N.maximum_filter(d,5))&(d>2.05)
    for j,i in zip(*np.nonzero(pk)):
        x,z=X-5+(i+.5)*px,Z-5+(j+.5)*px
        if X<=x<X+200 and Z<=z<Z+200 and sh.contains_xy(g,x,z): c=a[max(j-2,0):j+3,max(i-2,0):i+3].reshape(-1,3).mean(0); R.append((x,z,int(c[0])*65536+int(c[1])*256+int(c[2]),d[j,i]))
    return R
J=[]
for k,g in enumerate(B):
    x0,z0,x1,z1=g.bounds
    if max(abs(x0),abs(z0),abs(x1),abs(z1))>5000 or g.area<1500: continue
    J+=[(k,X,Z) for X in np.arange(x0,x1,200) for Z in np.arange(z0,z1,200) if g.intersects(sh.box(X,Z,X+200,Z+200))]
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor; from scipy.spatial import cKDTree
    with ProcessPoolExecutor(6) as ex: R=np.array([r for q in ex.map(job,J) for r in q])
    R=R[np.argsort(-R[:,3])]; t=cKDTree(R[:,:2]); keep=np.ones(len(R),bool)
    for i in range(len(R)):
        if keep[i]: n=np.array(t.query_ball_point(R[i,:2],1.5)); keep[n[n>i]]=False
    R=R[keep]; R[:,:3].astype('<f4').tofile(out+'/umbrellas.bin'); print(len(R),'umbrellas')

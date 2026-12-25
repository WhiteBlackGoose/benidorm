"""Heights on one grid, cadastre buildings and pools as local polygons.  usage: python -I prep.py WORKDIR"""
import sys,glob,re,pickle,numpy as np,rasterio
from rasterio.windows import from_bounds
from lxml import etree
from shapely.geometry import Polygon
from concurrent.futures import ProcessPoolExecutor
W=sys.argv[1]; OX,OY,H=750000,4269000,5120
def grid(k):
    b=(OX-H-1,OY-H-1,OX+H+1,OY+H+1); a=np.full((2*H+2,2*H+2),-9999,'f4')
    for h in('0848','0872'):
        f=f'{W}/raw/{k}_2016PALI0100_25830_01_Hoja_CV50_{h}.tif'
        with rasterio.open(f) as s: x=s.read(1,window=from_bounds(*b,s.transform),boundless=True,fill_value=-9999)
        a=np.where(a>-900,a,x)
    np.save(f'{W}/{k[-3:].lower()}.npy',a); return k,a.shape,float((a<-900).mean())
def cad(f):
    kind=f.rsplit('.',2)[1]; o=[]; tag={'building':'Building','buildingpart':'BuildingPart','otherconstruction':'OtherConstruction'}[kind]
    for _,e in etree.iterparse(f,tag='{*}'+tag,huge_tree=True):
        t=lambda n:e.findtext('.//{*}'+n); i=e.get('{http://www.opengis.net/gml/3.2}id').split('.')[-1] if kind!='otherconstruction' else ''
        for p in list(e.iter('{*}PolygonPatch'))+list(e.iter('{*}Polygon')):
            R=[np.array(q.text.split(),float).reshape(-1,2)-(OX,OY) for q in p.iter('{*}posList')]; R=[r*(1,-1) for r in R if len(r)>3]
            if not R: continue
            g=Polygon(R[0],R[1:]); x,z=g.centroid.coords[0] if g.area else (1e9,0)
            if abs(x)>5080 or abs(z)>5080: continue
            if not g.is_valid: g=g.buffer(0)
            if kind=='otherconstruction': o.append((t('constructionNature'),g))
            elif kind=='buildingpart': o.append((i,g,int(t('numberOfFloorsAboveGround') or 0),int(t('numberOfFloorsBelowGround') or 0)))
            else: y=t('beginning') or ''; o.append((i,g,t('currentUse') or '',int(y[:4]) if y[:4].isdigit() else 0,int(t('numberOfDwellings') or 0),t('conditionOfConstruction') or ''))
        e.clear()
        while e.getprevious() is not None: del e.getparent()[0]
    return kind,o
if __name__=='__main__':
    with ProcessPoolExecutor(10) as ex:
        a=[ex.submit(grid,k) for k in('030201_MDT','030401_MDS')]; r=list(ex.map(cad,sorted(glob.glob(W+'/cat/x/*.gml'),key=lambda f:-len(f)))); [print(q.result(),flush=True) for q in a]
    D={k:[x for q,o in r if q==k for x in o] for k in('building','buildingpart','otherconstruction')}; pickle.dump(D,open(W+'/cad.pkl','wb'))
    from collections import Counter
    print({k:len(v) for k,v in D.items()}); print(Counter(x[2] for x in D['building'])); print(Counter(x[0] for x in D['otherconstruction']))
    f=np.array([x[2] for x in D['buildingpart']]); print('floors',np.bincount(f)); print(sorted(((x[2],x[0],[int(v) for v in x[1].centroid.coords[0]],int(x[1].area)) for x in D['buildingpart']),reverse=True)[:25])
    sys.path.insert(0,__file__.rsplit('/',1)[0]); import base,threading
    T=base.sheets(W); A=np.zeros((10242,10242,4),'u1')
    def cell(q): j,i=q; A[j:j+1024,i:i+1024]=base.photo(T,i-5121,j-5121,i-5121+min(1024,10242-i),j-5121+min(1024,10242-j),min(1024,10242-i),min(1024,10242-j))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(12) as ex: list(ex.map(cell,[(j,i) for j in range(0,10242,1024) for i in range(0,10242,1024)]))
    np.save(W+'/rgb1.npy',A); print('photo 1 m',(A.max(-1)==0).mean()); pickle.dump(base.osm(W),open(W+'/osm.pkl','wb'))

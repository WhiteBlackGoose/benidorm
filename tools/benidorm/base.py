"""Shared grid for the Benidorm tools: local world x = E-750000, z = 4269000-N, y = height."""
from scipy import ndimage
import json,os,numpy as np,rasterio,glob
from rasterio.enums import Resampling as RS
from rasterio.windows import from_bounds
from rasterio.warp import transform
from affine import Affine
OX,OY,H=750000,4269000,5120
G1=Affine(1,0,-H-1,0,1,-H-1)                     # 1 m grid, 10242 x 10242
def sheets(W):
    o=[]
    for f in sorted(glob.glob(W+'/raw/0202*.tif')):
        with rasterio.open(f) as r: b=r.bounds; o.append((f,b.left-OX,OY-b.top,b.right-OX,OY-b.bottom))
    return o
def photo(T,x0,z0,x1,z1,n,m,op=rasterio.open):   # n x m pixels, 4 bands (red, green, blue, near infrared)
    a=np.zeros((m,n,4),'u1'); px=(x1-x0)/n; best=sorted(T,key=lambda t:-min(x0-t[1],t[3]-x1,z0-t[2],t[4]-z1))
    for t in best:
        q0,q1=max(0,int(np.ceil((t[1]-x0)/px))),min(n,int((t[3]-x0)/px)); r0,r1=max(0,int(np.ceil((t[2]-z0)/px))),min(m,int((t[4]-z0)/px))
        if q1<=q0 or r1<=r0: continue
        s=np.s_[r0:r1,q0:q1]; need=a[s].max(-1)==0
        if not need.any(): continue
        r=op(t[0]); X,Z=x0+q0*px,z0+r0*px
        b=r.read([1,2,3,4],window=from_bounds(X+OX,OY-Z-(r1-r0)*px,X+OX+(q1-q0)*px,OY-Z,r.transform),out_shape=(4,r1-r0,q1-q0),resampling=RS.average if px>.3 else RS.cubic if px<.24 else RS.bilinear).transpose(1,2,0).copy()
        e=(b[...,:3].min(-1)>=254)|(b[...,:3].max(-1)<=1)
        if e.any(): b[...,:3]=np.maximum(b[...,:3],1); b[ndimage.binary_opening(e,iterations=6)|(e&(b[...,3]>=254)&(ndimage.uniform_filter(e.astype('f4'),41)>.3))]=0
        need&=b.max(-1)>0; c=a[s]; c[need]=b[need]; a[s]=c
    return a
def osm(W):
    E=json.load(open(W+'/osm.json'))['elements']; lon=[];lat=[];O=[]
    def ring(g): a=len(lon); g=[p for p in g if p]; lon.extend(p['lon'] for p in g); lat.extend(p['lat'] for p in g); return a,len(lon)
    for e in E:
        t=e.get('tags',{})
        if e['type']=='node': O.append((t,'node',[ring([e])]))
        elif e['type']=='way' and e.get('geometry'): O.append((t,'way',[ring(e['geometry'])]))
        elif e['type']=='relation':
            for role in('outer','inner'):
                seg=[[(p['lon'],p['lat']) for p in m['geometry'] if p] for m in e.get('members',[]) if (m.get('role') or 'outer')==role and m.get('geometry')]; rr=[]
                while seg:
                    c=seg.pop(0); go=True
                    while go and c[0]!=c[-1]:
                        go=False
                        for q in range(len(seg)):
                            if seg[q][0]==c[-1]: c=c+seg.pop(q)[1:]; go=True;break
                            if seg[q][-1]==c[-1]: c=c+seg.pop(q)[::-1][1:]; go=True;break
                    if c[0]==c[-1] and len(c)>3: rr.append(ring([{'lon':a,'lat':b} for a,b in c]))
                if rr: O.append((t,role,rr))
    x,y=transform('EPSG:4326','EPSG:25830',lon,lat); xy=np.column_stack([np.array(x)-OX,OY-np.array(y)]); return [(t,k,[xy[a:b] for a,b in r]) for t,k,r in O]

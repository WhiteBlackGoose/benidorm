"""Survey data -> streamed tiles.  usage: python -I terrain.py WORKDIR OUTDIR [fields|ortho|index|all]      (after prep.py and buildings.py WORKDIR)
Local world: x=E-750000, z=4269000-N, y=height a.s.l.
h/{l}/{ix}_{iz}.bin : 256x256 nodes, spacing 0.5*2^l m, gzip, 8 byte planes: height lo, hi (u16*40), normal x, normal z (i8), object height (code below), class, shadow top above ground (same code), sky view
height code: 0..160 = quarter metres, above that 40 m + 1.6 m steps (up to 192 m).  On water the object byte is the distance to the shore in metres.
o/{l}/{ix}_{iz}.jpg : 512 px, 0.2*2^l m;  t/{i}_{j}.bin : trees per 500 m chunk
classes: 0 grass 1 asphalt 2 field 3 woodland floor 4 water 5 building 6 gravel 7 paving 8 ballast 9 bridge 10 sand 11 dry scrub"""
import mmap,sys,os,json,glob,gzip,time,pickle,numpy as np,rasterio
from numba import njit,prange
from scipy import ndimage as N
from PIL import Image
from shapely.geometry import Polygon,LineString,Point; from shapely import make_valid
from rasterio import features
from affine import Affine
from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
from functools import lru_cache
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import base
wd,out=sys.argv[1:3]; what=sys.argv[3] if len(sys.argv)>3 else 'all'
OX,OY,H=base.OX,base.OY,base.H; C=.5; M=int(2*H/C)+1; SUN=(252.,50.); t0=time.time()
def log(*a): print(f'{time.time()-t0:6.0f}s',*a,flush=True)
lin=lambda a:(a.astype('f4')/255)**2.2; srgb=lambda a:(np.clip(a,0,1)**(1/2.2)*255+.5).astype('u1')
enc=lambda h:np.where(h<=40,h*4,160+(h-40)/1.6).clip(0,255)
G05=Affine(C,0,-H-C/2,0,C,-H-C/2)
SH={}
def mm(name,dt=None,ch=()):
    if dt is not None: SH[name]=np.frombuffer(mmap.mmap(-1,int(np.prod((M,M)+ch))*np.dtype(dt).itemsize),dt).reshape((M,M)+ch)
    return SH[name]
cm=lambda a:(np.clip(a,0,655)*100+.5).astype('u2'); me=lambda a:a.astype('f4')*.01
BL=[(j,i) for j in range(0,M,2048) for i in range(0,M,2048)]; MG=64
def cut(j,i): a,b=max(j-MG,0),max(i-MG,0); return np.s_[a:min(j+2048+MG,M),b:min(i+2048+MG,M)],np.s_[j-a:j-a+min(2048,M-j),i-b:i-b+min(2048,M-i)],np.s_[j:min(j+2048,M),i:min(i+2048,M)]
R1={}
def up(a,o,order=1):                                  # 1 m rasters onto a block of 0.5 m nodes
    j,i=np.arange(o[0].start,o[0].stop),np.arange(o[1].start,o[1].stop); kj,ki=j*C+.5,i*C+.5; a0,b0=int(kj[0])-1,int(ki[0])-1; a0,b0=max(a0,0),max(b0,0); s=np.asarray(a[a0:int(kj[-1])+3,b0:int(ki[-1])+3],'f4'); return N.map_coordinates(s,np.meshgrid(kj-a0,ki-b0,indexing='ij'),order=order,mode='nearest',output='f4')
def load(t):
    j,i=t; o=np.s_[j:min(j+2048,M),i:min(i+2048,M)]; mm('dtm')[o]=cm(up(R1['t'],o)); mm('dsm')[o]=cm(up(R1['s'],o)); sd=up(R1['sea'],o); mm('water')[o]=np.where(sd>0,2,0); mm('sd')[o]=np.clip(sd,0,255)
    T=base.sheets(wd); n,m=o[1].stop-i,o[0].stop-j; mm('rgb')[o]=base.photo(T,i*C-H-C/2,j*C-H-C/2,i*C-H-C/2+n*C,j*C-H-C/2+m*C,n,m)
def lum_of(q): c=mm('rgb')[q].astype('f4'); return c,(c[...,3]-c[...,0])/(c[...,3]+c[...,0]+1),c[...,:3].sum(-1)/765
def base_block(t):
    q,k,o=cut(*t); _,v,lum=lum_of(q); c=mm('cls')[o]; g=N.uniform_filter(v,5)[k]; c[(c==1)&(g>.16)]=0      # town ground: green or paved
def block(t):
    q,k,o=cut(*t); rgb,v,lum=lum_of(q); dtm=me(mm('dtm')[q]); nd=np.clip(me(mm('dsm')[q])-dtm,-3,200); cls=mm('cls')[q].copy(); wood=mm('wood')[q]; top=mm('top')[q]; bld=top>0; water=mm('water')[q]>0
    br=(mm('br')[q]>0)&(N.maximum_filter(nd,5)>1.6); pool=(mm('water')[q]==1)&~bld; water=water&~br&~bld
    vs=N.uniform_filter(v,7); tall=nd>1.9
    veg=tall&~N.binary_dilation(bld,iterations=1)&~br&((vs>.115)|((lum<.17)&(vs>.03)))&~water; veg=N.binary_opening(N.binary_closing(veg,iterations=1),iterations=1)&~bld&~br
    low=np.where(veg|bld|br|water|np.isin(cls,(1,6,7,8,10)),0,np.clip(nd-.25,0,1.2))*(vs>.1); G=dtm+N.gaussian_filter(low,.7).astype('f4')*.5
    V=cars(rgb,lum,cls,bld|veg|water|br,G,q,k)
    bh=np.where(bld,np.maximum(top-dtm,0),0); obj=np.where(bld,bh,np.where(br|veg,np.clip(nd,0,63),0)).astype('f4')
    wa=mm('wall')[q]; w=(wa>0)&~bld&~water; obj=np.where(w,wa*.1,obj)
    cls=np.where(bld|w,5,np.where(water,4,np.where(br,9,np.where(((wood>0)|(N.uniform_filter(veg.astype('f4'),21)>.6))&~np.isin(cls,(1,6,7,10)),3,cls)))).astype('u1')
    sea=mm('water')[q]==2; pl=pool&~sea
    if pl.any(): G=np.where(pl,N.minimum_filter(dtm,3),G)
    G=np.where(water&sea,0,G).astype('f4'); dist=np.minimum(N.distance_transform_edt(water)*C,30); dist=np.where(sea,np.maximum(mm('sd')[q],np.minimum(dist,2)),dist)
    surf=np.where(water,G,G+obj).astype('f4')
    for n_,a in(('G',G),('obj',np.where(water,dist,enc(obj)).astype('u1')),('cls2',cls),('surf',cm(surf))): mm(n_)[o]=a[k]
    tp=N.gaussian_filter(np.where(veg,nd,0),1.0).astype('f4'); T=crowns(tp,nd.astype('f4')); st=(veg.mean(),bld.mean(),water.mean())
    if len(T)==0: return np.zeros((0,9)),st,V
    j,i=T[:,0].astype(int),T[:,1].astype(int); a,b=k; m=(j>=a.start)&(j<a.stop)&(i>=b.start)&(i<b.stop); T,j,i=T[m],j[m],i[m]; h,rr=T[:,2],T[:,3]
    l=((lum>.17)&(v>.08)).astype('f4'); cn=N.uniform_filter(l,7)[j,i]; col=np.stack([N.uniform_filter(rgb[...,c]*l,7)[j,i] for c in range(3)],-1)/np.maximum(cn,.06)[:,None]; col=np.where(cn[:,None]>.08,col,(78,88,56)).clip(0,255)
    db=N.distance_transform_edt(~bld)*C; ok=~((db[j,i]<np.maximum(2.2,rr*.9))&(h>7))&~((db[j,i]<9)&(rr<.2*h)&(h>9))&~((h>17)&(N.uniform_filter(bld.astype('f4'),63)[j,i]>.06)); T,j,i,h,rr,cn,col=T[ok],j[ok],i[ok],h[ok],rr[ok],cn[ok],col[ok]      # strips of facade that the laser saw beside a tower are no trees
    town=np.isin(cls[j,i],(0,1,7,10,5)); u=np.random.default_rng(t[0]*7+t[1]).random(len(T)); slim=rr<.30*h
    kind=np.where(h<3.4,2,np.where(~town,1,np.where(slim&(h>5)&(u<.75),4,np.where((h>9)&(rr<.16*h)&(h<15),3,np.where(u<.35,1,0)))))     # hills: Aleppo pine; town: mixed, slender ones are palms
    return np.column_stack([(i+q[1].start)*C-H,(j+q[0].start)*C-H,dtm[j,i],h,rr,col,kind]),st,V
def cars(rgb,lum,cls,no,dtm,q,k):             # car-sized bright or coloured spots on streets and car parks in the photo: x,z,y,heading,length,width,height,colour
    pk=(mm('park')[q]>0)&~N.binary_dilation(no,iterations=2); med=N.median_filter(lum[::2,::2],19).repeat(2,0).repeat(2,1)[:lum.shape[0],:lum.shape[1]]; sat=(rgb[...,:3].max(-1)-rgb[...,:3].min(-1))/255; ms=N.uniform_filter(sat,31)
    m=pk&((lum>med+.075)|((sat>ms+.13)&(lum>.10))|((lum<med-.16)&(med>.42))); m=N.binary_opening(N.binary_closing(m,iterations=1),np.ones((2,3)))|N.binary_opening(N.binary_closing(m,iterations=1),np.ones((3,2)))
    lb,n=N.label(m); o=[]
    for i,s in enumerate(N.find_objects(lb),1):
        if s[0].stop-s[0].start>90 or s[1].stop-s[1].start>90: continue
        b=lb[s]==i; a=b.sum()*C*C
        if a<4.2 or a>150: continue
        j,i_=np.nonzero(b); j=j+s[0].start; i_=i_+s[1].start
        P=np.column_stack([i_,j])*C; best=None
        for t in np.radians(np.arange(0,90,5)):                # smallest rectangle around the blob
            R_=np.array([[np.cos(t),-np.sin(t)],[np.sin(t),np.cos(t)]]); Q=P@R_; lo,hi=np.percentile(Q,2,0)-C/2,np.percentile(Q,98,0)+C/2; e=hi-lo
            if best is None or e.prod()<best[0]: best=(e.prod(),t,lo,hi)
        ar,t,lo,hi=best
        if a/ar<.66: continue
        e=hi-lo; L=int(e[1]>e[0]); l,w=e[L],e[1-L]; ax=t+(np.pi/2 if L else 0)
        if 3.3<=l<=6.6 and 1.3<=w<=2.9: nn,along,cl,cw=1,1,l,w
        elif 6.6<l<24 and 1.4<=w<=2.8: nn,along,cl,cw=max(1,round(l/5.4)),1,4.4,w       # one behind the other
        elif 4.4<=l<40 and 3.7<=w<=6.2: nn,along,cl,cw=max(1,round(l/2.55)),0,min(w,4.9),1.85 # side by side
        else: continue
        for u in range(nn):
            c=np.zeros(2); c[L]=lo[L]+(u+.5)*l/nn; c[1-L]=(lo[1-L]+hi[1-L])/2; R_=np.array([[np.cos(t),-np.sin(t)],[np.sin(t),np.cos(t)]]); x,z=(R_@c)/C; jj,ii=int(z+.5),int(x+.5)
            if not(k[0].start<=jj<k[0].stop and k[1].start<=ii<k[1].stop) or not m[jj,ii]: continue
            f=np.s_[max(jj-2,0):jj+3,max(ii-2,0):ii+3]; h=1.35+.3*((jj*7+ii*13)%10)/10*((jj+ii)%3>0)+.35*((jj*3+ii*5)%11==0); pc=rgb[f][...,:3].reshape(-1,3); pc=pc[np.argsort(pc.sum(1))[len(pc)//3:]].mean(0)
            o.append((x*C+q[1].start*C-H,z*C+q[0].start*C-H,dtm[jj,ii],ax if along else ax+np.pi/2,min(cl,6.2),np.clip(cw,1.7,2.1),np.clip(h,1.35,2.9),int(pc[0])*65536+int(pc[1])*256+int(pc[2])))
    return np.array(o).reshape(-1,8)


def fields():
    t,s=np.load(wd+'/mdt.npy'),np.load(wd+'/mds.npy'); O=pickle.load(open(wd+'/osm.pkl','rb')); low=(t<.12); low=N.binary_opening(low,iterations=2); lb,n=N.label(low); sz=np.bincount(lb.ravel()); sz[0]=0; sea=lb==sz.argmax(); sea=~N.binary_opening(~sea,iterations=1)
    lb,n=N.label(~sea); sz=np.bincount(lb.ravel()); keep=(sz>2000); keep[0]=False; sea=~keep[lb]; log('sea share',sea.mean(),'islands',int(keep.sum()))
    d=np.where(sea,N.distance_transform_edt(sea)-.5,-(N.distance_transform_edt(~sea)-.5)).astype('f4'); R1.update(t=np.where(t<-900,0,t),s=np.where(s<-900,0,s),sea=N.gaussian_filter(np.clip(d,-300,300),1.)); np.save(wd+'/sea.npy',R1['sea'])
    for n_,dt,c in(('dtm','u2',()),('dsm','u2',()),('wood','u1',()),('water','u1',()),('sd','u1',()),('br','u1',()),('top','f4',()),('wall','u1',()),('park','u1',()),('rgb','u1',(4,)),('cls','u1',()),('G','f4',()),('obj','u1',()),('cls2','u1',()),('surf','u2',())): mm(n_,dt,c)
    vectors(O); log('vectors')
    with ProcessPoolExecutor(8) as ex: list(ex.map(load,BL)); log('rasters')
    with ProcessPoolExecutor(8) as ex: list(ex.map(base_block,BL)); r=list(ex.map(block,BL))
    V=np.concatenate([x[2] for x in r]).astype('<f4'); V.tofile(out+'/cars.bin'); log('cars',len(V)); log('veg, buildings, water share',np.mean([x[1] for x in r],0)); T=np.concatenate([x[0] for x in r]); T=planted(O,T); trees(T)
    G=mm('G'); surf=mm('surf'); sh=sweep(np.ascontiguousarray(me(surf)[:,::-1]),360-SUN[0],SUN[1],C)[:,::-1]; st=np.empty((M,M),'u1')    # afternoon sun: mirrored
    for j in range(0,M,1024): st[j:j+1024]=np.ceil(enc(np.clip(sh[j:j+1024]-G[j:j+1024],0,190)))
    del sh; log('shadows'); sv=skyview(me(surf[::4,::4]),2.); ao=np.empty((M,M),'u1'); f=np.arange(M)/4; fi=np.minimum(f.astype(int),sv.shape[0]-2); fr=(f-fi).astype('f4')
    for j in range(M): r_=sv[fi[j]]*(1-fr[j])+sv[fi[j]+1]*fr[j]; ao[j]=(r_[fi]*(1-fr)+r_[fi+1]*fr)*255
    log('sky view'); np.save(wd+'/cls1.npy',np.asarray(mm('cls2'))[1::2,1::2]); pyramid([np.asarray(G),np.asarray(mm('obj')),np.asarray(mm('cls2')),st,ao])
def trees(T):
    x,z,y,h,rr=T[:,:5].T; col=T[:,5:8]; kind=T[:,8].astype(int); log('trees',len(T),np.bincount(kind)); os.makedirs(out+'/t',exist_ok=True); ci=((x+5000)//500).astype(int); cj=((z+5000)//500).astype(int)
    dt=np.dtype([('x','<u2'),('z','<u2'),('y','<u2'),('h','u1'),('r','u1'),('c','u1',3),('k','u1')]); od=np.lexsort((-h,ci*100+cj)); key=(ci*100+cj)[od]
    for a in range(20):
        for b_ in range(20):
            q=od[np.searchsorted(key,a*100+b_):np.searchsorted(key,a*100+b_+1)]; v=np.zeros(len(q),dt); v['x']=(x[q]+5000-a*500)*100; v['z']=(z[q]+5000-b_*500)*100; v['y']=np.maximum(y[q],0)*50; v['h']=np.clip(h[q]*4,0,255); v['r']=np.clip(rr[q]*10,8,255); v['c']=col[q]; v['k']=kind[q]; v.tofile(f'{out}/t/{a}_{b_}.bin')
def planted(O,T):
    """single trees, rows and hedges drawn in the map, where the laser survey found none; palms by species or along the beaches"""
    from scipy.spatial import cKDTree
    nd=lambda p,a:a[np.clip(((p[:,1]+H)/C+.5).astype(int),0,M-1),np.clip(((p[:,0]+H)/C+.5).astype(int),0,M-1)]; rg=np.random.default_rng(5); P=[]; beach=[LineString(r[0]) for t,k,r in O if t.get('natural')=='beach' and k!='inner']
    import shapely as sh; near=sh.union_all([b.buffer(38) for b in beach]); sh.prepare(near); K=cKDTree(T[:,:2]) if len(T) else None
    for t,k,r in O:
        if t.get('natural')=='tree' and k=='node':
            x,z=r[0][0]; sp=(t.get('species') or t.get('genus') or '')+(t.get('leaf_type') or ''); palm=sp.startswith(('Wash','Phoen')) or (not sp and sh.contains_xy(near,x,z)); h=base_num(t.get('height'),0) or (rg.uniform(7,12) if palm else rg.uniform(4.5,8)); P.append((x,z,h,rg.uniform(1.7,2.3) if palm else h*.36,4 if palm else 0,1))
        elif t.get('natural')=='tree_row' or t.get('barrier')=='hedge':
            hd=t.get('barrier')=='hedge'
            for q in r:
                l=LineString(q); n=int(l.length/(.9 if hd else 6))+1
                for s in np.linspace(0,l.length,n): c=l.interpolate(s); P.append((c.x,c.y,base_num(t.get('height'),1.5)*rg.uniform(.9,1.15) if hd else 7,.75 if hd else 2.4,2 if hd else 0,0 if hd else 1))
    P=np.array(P); P=P[(abs(P[:,0])<4995)&(abs(P[:,1])<4995)]; c=nd(P,np.asarray(mm('cls2'))); P=P[~np.isin(c,(4,5,9))]; d,i=K.query(P[:,:2]); f=(P[:,5]>0)&(d<2.6); T[i[f&(P[:,4]==4)],8]=4; P=P[~f]   # already there: keep the measured one, but know a palm
    y=nd(P,np.asarray(mm('G'))); log('added from the map',len(P),np.bincount(P[:,4].astype(int))); col=np.where((P[:,4]==2)[:,None],(70,92,48),(86,98,58)); return np.concatenate([T,np.column_stack([P[:,0],P[:,1],y,P[:,2],P[:,3],col,P[:,4]])])
def base_num(s,d):
    import re; m=re.match(r'[0-9.]+',s or ''); return float(m[0]) if m else d
def vectors(O):
    cls=mm('cls'); cls[:]=11
    def paint(S,arr,val=1):
        S=[s for s in S if not s.is_empty]
        if S: features.rasterize([(s,val) for s in S],out=arr,transform=G05)
    def polys(f,role=None): return [make_valid(Polygon(a)) for t,k,r in O if k!='node' and f(t) and (k!='inner' if role is None else k==role) for a in r if len(a)>3 and tuple(a[0])==tuple(a[-1])]
    def lines(f): return [(t,LineString(a)) for t,k,r in O if k=='way' and f(t) for a in r if len(a)>1]
    L=lambda *v:(lambda t:t.get('landuse') in v)
    paint(polys(L('farmland','vineyard','orchard','allotments','plant_nursery')),cls,2)
    paint(polys(L('residential','retail','commercial','industrial','farmyard','education','religious','construction','depot','railway')),cls,1); paint(polys(lambda t:t.get('leisure') in('garden','resort','water_park','sports_centre','marina') or t.get('amenity')=='parking' or t.get('tourism') in('hotel','apartment','theme_park','camp_site')),cls,1)
    paint(polys(lambda t:t.get('landuse') in('grass','meadow','cemetery','recreation_ground','village_green','flowerbed') or t.get('leisure') in('park','golf_course')),cls,0); paint(polys(lambda t:t.get('leisure') in('pitch','playground') and t.get('surface') not in('grass','artificial_turf')),cls,1)
    paint(polys(lambda t:t.get('natural') in('beach','sand')),cls,10)
    wood=mm('wood'); paint(polys(lambda t:t.get('natural')=='wood' or t.get('landuse')=='forest'),wood)
    W={'motorway':11,'trunk':9,'primary':8.5,'secondary':7.5,'tertiary':7,'residential':6.4,'unclassified':5.5,'living_street':5.5,'service':4,'pedestrian':5,'motorway_link':6,'trunk_link':6,'primary_link':6,'secondary_link':6,'cycleway':2.5}
    road=lines(lambda t:'highway' in t and t.get('tunnel')!='yes' and t['highway'] not in('construction','proposed')); cob=('sett','cobblestone','paving_stones','unhewn_cobblestone')
    paint([l.buffer(1. if t['highway'] in('path','footway') else 1.5) for t,l in road if t['highway'] in('path','track','footway','steps','bridleway') and t.get('surface') not in('asphalt','concrete','paving_stones','sett')],cls,6)
    paint([l.buffer(1.3) for t,l in road if t['highway']=='footway' and (t.get('footway') in('sidewalk','crossing') or t.get('surface') in('asphalt','concrete','paving_stones','sett'))],cls,7)
    paint([l.buffer(W[t['highway']]/2) for t,l in road if t['highway'] in W and t.get('surface') not in cob],cls,1); paint([l.buffer(W.get(t['highway'],2.4)/2) for t,l in road if t.get('surface') in cob and t['highway']!='footway'],cls,7); paint(polys(lambda t:t.get('highway')=='pedestrian' or t.get('place')=='square'),cls,7)
    paint([l.buffer(1.7) for t,l in lines(lambda t:t.get('railway') in('rail','tram','light_rail','narrow_gauge') and t.get('tunnel')!='yes')],cls,8)
    park=mm('park'); paint([l.buffer(W[t['highway']]/2+2.2) for t,l in road if t['highway'] in('residential','secondary','tertiary','service','living_street','unclassified') and t.get('bridge','no')=='no'],park); paint(polys(lambda t:t.get('amenity')=='parking'),park)
    water=mm('water'); isw=lambda t:t.get('natural')=='water' or t.get('leisure')=='swimming_pool'; paint(polys(isw),water,1); paint(polys(isw,'inner'),water,0); paint([g for n,g in pickle.load(open(wd+'/cad.pkl','rb'))['otherconstruction']],water,1)
    br=mm('br'); paint(polys(lambda t:t.get('man_made')=='bridge'),br); paint([l.buffer(W.get(t.get('highway'),4)/2+1.2) for t,l in lines(lambda t:t.get('bridge','no')!='no' and ('highway' in t or 'railway' in t))],br)
    top=mm('top'); R=pickle.load(open(wd+'/recs.pkl','rb')); S=sorted(((g,h) for r in R for g,f,h in r['parts']),key=lambda x:x[1]); features.rasterize(S,out=top,transform=G05)
    w=mm('wall'); S=[(l.buffer(.3,cap_style='flat'),int(np.clip(base_num(t.get('height'),1.5),.4,4)*10)) for t,l in lines(lambda t:t.get('barrier') in('wall','retaining_wall'))]; features.rasterize(S,out=w,transform=G05)
def pyramid(A):
    # ---- pyramid by decimation (levels share nodes, so meshes of different detail meet exactly)
    def tile(l,ix,iz,A,h):
        c=C*2**l; i0=int((ix*256*c+h)/c); j0=int((iz*256*c+h)/c); s=np.s_[j0:j0+256,i0:i0+256]; g=A[0]
        if j0<0 or i0<0 or j0+256>g.shape[0] or i0+256>g.shape[1]: return 0
        J0,I0=np.arange(j0,j0+256),np.arange(i0,i0+256); cl=lambda k,n:np.clip(k,0,n-1); n=g.shape[0]
        gx=(g[np.ix_(J0,cl(I0+1,n))]-g[np.ix_(J0,cl(I0-1,n))])/(2*c); gz=(g[np.ix_(cl(J0+1,n),I0)]-g[np.ix_(cl(J0-1,n),I0)])/(2*c); q=127/np.sqrt(1+gx*gx+gz*gz)
        u=np.round(g[s]*40).astype('<u2'); d=u.copy(); d[:,1:]-=u[:,:-1]
        raw=(d&255).astype('u1').tobytes()+(d>>8).astype('u1').tobytes()+(-gx*q).round().astype('i1').tobytes()+(-gz*q).round().astype('i1').tobytes()+b''.join(a[s].astype('u1').tobytes() for a in A[1:])
        open(f'{out}/h/{l}/{ix}_{iz}.bin','wb').write(gzip.compress(raw,6,mtime=0)); return 1
    for l in range(0,9):
        os.makedirs(f'{out}/h/{l}',exist_ok=True)
        if l==5:                              # from 16 m cells on, the surroundings join in
            h=40960; F=np.zeros((5121,5121),'f4'); F[:5120,:5120]=np.load(wd+'/far_dem.npy'); F[5120]=F[5119]; F[:,5120]=F[:,5119]; F_=F.copy(); f=h-H; k=f//16; n=A[0].shape[0]; e=(np.minimum.reduce(np.meshgrid(np.arange(n),np.arange(n))),); d=np.minimum(np.arange(n),np.arange(n)[::-1]); d=np.minimum(d[:,None],d[None]); w=np.clip((d*16-120)/400,0,1)
            F[k:k+n,k:k+n]=F[k:k+n,k:k+n]*(1-w)+A[0]*w; B=[F.astype('f4')]
            lb_,n_=N.label(F_<=0); z_=np.bincount(lb_.ravel()); z_[0]=0; wet=z_[lb_]>2000
            for a,v in zip(A[1:],(np.where(wet,255,0),np.where(wet,4,11),0,235)): b=np.zeros(F.shape,'u1'); b[:]=v; b[k:k+n,k:k+n]=np.where(w>.5,a,v if np.ndim(v)==0 else v[k:k+n,k:k+n]); B.append(b)
            A=B; Hh=h
        elif l<5: Hh=H
        c=C*2**l; q=int(Hh/(256*c)+.999); 
        with ThreadPoolExecutor(14) as ex: k=sum(ex.map(lambda t:tile(l,*t,A,Hh),[(i,j) for i in range(-q,q) for j in range(-q,q)]))
        log('height level',l,k); A=[a[::2,::2] for a in A]

@njit(parallel=True,cache=False)
def _rows(prev,sp,o,shift,drop):
    n=prev.size
    for j in prange(n):
        p=j+shift; k=int(p); f=p-k
        if k+1>=n: k=n-2;f=1.
        a=prev[k]*(1-f)+prev[k+1]*f; b=sp[k]*(1-f)+sp[k+1]*f; o[j]=max(a,b)-drop
def sweep(s,az,el,c):                         # height of the shadow volume above every node, marching away from the sun (sun in the east-south-east)
    ex,sz=np.sin(np.radians(az)),-np.cos(np.radians(az)); shift=sz/ex; drop=c/ex*np.tan(np.radians(el)); s=np.ascontiguousarray(s.T); o=np.full(s.shape,-1e3,'f4')
    for i in range(s.shape[0]-2,-1,-1): _rows(o[i+1],s[i+1],o[i],shift,drop)
    return o.T
@njit(parallel=True,cache=False)
def skyview(s,c):
    n,m=s.shape;o=np.zeros((n,m),np.float32);st=np.array([1,2,3,5,8,13,22,36])
    for j in prange(n):
        for i in range(m):
            t=0.
            for a in range(12):
                dx,dz=np.cos(a*np.pi/6),np.sin(a*np.pi/6);q=0.
                for k in st:
                    y,x=int(j+dz*k+.5),int(i+dx*k+.5)
                    if 0<=y<n and 0<=x<m: q=max(q,(s[y,x]-s[j,i])/(k*c))
                t+=1/(1+q*q)
            o[j,i]=t/12
    return o
@njit(cache=False)
def crowns(t,nd):
    n,m=t.shape;r=[]
    for j in range(12,n-12):
        for i in range(12,m-12):
            h=t[j,i]
            if h<1.8: continue
            w=2 if h<6 else 3 if h<12 else 4 if h<20 else 5; ok=True
            for b in range(-w,w+1):
                for a in range(-w,w+1):
                    if a*a+b*b<=w*w and (t[j+b,i+a]>h or (t[j+b,i+a]==h and (b<0 or (b==0 and a<0)))): ok=False;break
                if not ok:break
            if not ok: continue
            s=0.                              # crown radius: how far the canopy carries on before it drops or rises again
            for q in range(12):
                dx,dz=np.cos(q*np.pi/6),np.sin(q*np.pi/6);p=h;k=1
                while k<18:
                    y,x=int(j+dz*k+.5),int(i+dx*k+.5)
                    if y<0 or x<0 or y>=n or x>=m: break
                    v=t[y,x]
                    if v<h*.45 or v>p+.25: break
                    p=min(p,v);k+=1
                s+=k*.5
            mx=0.
            for b in range(-2,3):
                for a in range(-2,3): mx=max(mx,nd[j+b,i+a])
            r.append((float(j),float(i),max(h,mx),min(max(s/12+.25,.7),.42*h+.8)))
    return np.array(r) if len(r)>0 else np.zeros((0,4))

# ---------------- photo pyramid
@lru_cache(20)
def _open(f): return rasterio.open(f)
UP=None
def shot(X,Z,px,n):
    global UP
    if UP is None: from upright import Upright; UP=Upright(wd)
    return UP(base.sheets(wd),X,Z,px,n,_open)[...,:3]
def leaf(t):
    ix,iz=t; n=512; px=.2; X,Z=ix*n*px,iz*n*px; s=np.s_[max(int(Z)+5121-150,0):int(Z)+5121+253,max(int(X)+5121-150,0):int(X)+5121+253]; sea=np.load(wd+'/sea.npy',mmap_mode='r')[s]
    if sea.size==0 or sea.min()>=20: return None                     # open water needs no sharp photo
    a=shot(X,Z,px,n); v=a.max(-1)>0
    if not v.any(): return None
    p=f'{out}/o/0/{ix}_{iz}'; Image.fromarray(a).save(p+'.jpg',quality=89,subsampling=0)
    if not v.all(): Image.fromarray((v*255).astype('u1')).save(p+'.png')
    return t
def half(t):                                  # level 1 straight from the sheets
    ix,iz=t; n=512; px=.4; X,Z=ix*n*px,iz*n*px; a=shot(X,Z,px,n); v=a.max(-1)>0
    if not v.any(): return None
    p=f'{out}/o/1/{ix}_{iz}'; Image.fromarray(a).save(p+'.jpg',quality=90,subsampling=1)
    if not v.all(): Image.fromarray((v*255).astype('u1')).save(p+'.png')
    return t
def ortho():
    for l in range(10): os.makedirs(f'{out}/o/{l}',exist_ok=True)
    S=lambda l:512*.2*2**l; have={}
    with ProcessPoolExecutor(14) as ex:
        for l,fn in((0,leaf),(1,half)):
            q=int(5120/S(l))+1; have[l]=[t for t in ex.map(fn,[(i,j) for i in range(-q,q) for j in range(-q,q)],chunksize=8) if t]; log('photo level',l,len(have[l]))
    far=lin(np.load(wd+'/far_rgb.npy').transpose(1,2,0)); near=np.zeros((1600,1600,3),'f4'); nv=np.zeros((1600,1600),'f4')
    load=lambda l,i,j:(lin(np.asarray(Image.open(f'{out}/o/{l}/{i}_{j}.jpg'))),(np.asarray(Image.open(p))>0) if os.path.exists(p:=f'{out}/o/{l}/{i}_{j}.png') else np.ones((512,512),bool))
    def merge(l,i,j,cur):
        a=np.zeros((512,512,3),'f4'); v=np.zeros((512,512),'f4')
        for q in range(4):
            k=(i*2+q%2,j*2+q//2)
            if k in cur: b,w=cur[k]; w=w.astype('f4'); W=w.reshape(256,2,256,2).mean((1,3)); s=np.s_[(q//2)*256:(q//2)*256+256,(q%2)*256:(q%2)*256+256]; a[s]=(b*w[...,None]).reshape(256,2,256,2,3).mean((1,3))/np.maximum(W,1e-3)[...,None]; v[s]=W>.5
        return a,v>0
    cur={k:load(1,*k) for k in have[1]}; L={1:cur}
    for l in range(2,7): cur={(i,j):merge(l,i,j,cur) for i,j in {(a//2,b//2) for a,b in cur}}; L[l]=cur
    # match the satellite colours to the aerial photos where both exist
    A=[];B=[]
    for (i,j),(a,v) in L[6].items():
        x0=int((i*512*12.8+40960)/12.8); z0=int((j*512*12.8+40960)/12.8); f=far[z0:z0+512,x0:x0+512]; A.append(np.log(a[v]+.003)); B.append(np.log(f[v]+.003))
    if A:                                      # (nothing to match while the photos are still downloading)
        A,B=np.concatenate(A),np.concatenate(B); m=(A.mean(0),A.std(0),B.mean(0),B.std(0)); far=(np.exp((np.log(far+.003)-m[2])/m[3]*m[1]*.9+m[0])-.003).clip(0,1); log('colour match',m)
    def write(l,i,j):
        a,v=L.get(l,{}).get((i,j),(None,None)); px=.2*2**l
        if a is None or not v.all():
            k=((np.arange(512)+.5)*px+i*512*px+40960)/12.8-.5; kz=((np.arange(512)+.5)*px+j*512*px+40960)/12.8-.5; g=np.meshgrid(kz,k,indexing='ij'); f=np.stack([N.map_coordinates(far[...,c],g,order=1,mode='nearest') for c in range(3)],-1)
            if a is None: a=f
            else:
                d=N.distance_transform_edt(v)*px; w=np.clip(d/90,0,1)[...,None]; a=a*w+f*(1-w)
        Image.fromarray(srgb(a)).save(f'{out}/o/{l}/{i}_{j}.jpg',quality=91,subsampling=1)
    F=far
    for l in range(1,10):
        q=int(40960/S(l)+.999); T=list(L[l]) if l<5 else [(i,j) for i in range(-q,q) for j in range(-q,q)]
        if l==1: T=[k for k in T if not L[1][k][1].all()]
        with ThreadPoolExecutor(12) as ex: list(ex.map(lambda t:write(l,*t),T))
        log('photo level',l,len(T))
    for f in glob.glob(out+'/o/*/*.png'): os.remove(f)
    index()
def index():
    z=lambda k,l:sorted(os.path.basename(f).rsplit('.',1)[0] for f in glob.glob(f'{out}/{k}/{l}/*.*')); json.dump({'o':[z('o',l) for l in range(10)],'h':[z('h',l) for l in range(9)],'sun':SUN},open(out+'/index.json','w'),separators=(',',':'))
def lamps():
    q=[r[0][0] for t,k,r in pickle.load(open(wd+'/osm.pkl','rb')) if k=='node' and t.get('highway')=='street_lamp']; np.array(q,'<f4').tofile(out+'/lamps.bin'); log('lamps',len(q))
if what in('fields','all'): lamps(); fields()
if what in('ortho','all'): ortho()
if what=='index': index()
log('done')

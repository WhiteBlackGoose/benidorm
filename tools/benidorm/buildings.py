"""Cadastre outlines + storeys + laser heights -> 500 m chunks of houses.  usage: python -I buildings.py WORKDIR OUT   (records first: python -I buildings.py WORKDIR)
Vertex format and bridges: ../wuerzburg/buildings.py.  kinds: 0 roof 1 facade 2 cheek 4 stone 5 deck 6 underside 7 painted concrete 8 glass 9 garden wall 10 steel
classes: 0 house 1 town 2 church 3 shed 4 apartment tower or hotel 5 gold glass.  facade flags: 2 balconies, 4 glass railings, 8 street wall with shops"""
import sys,os,json,math,pickle,zlib,time,numpy as np,shapely as sh,importlib.util
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import base
from collections import defaultdict,Counter
from shapely.geometry import Polygon,LineString,Point
from rasterio import features
import multiprocessing as mp
B0=HERE+'/../wuerzburg/buildings.py'
sp=importlib.util.spec_from_file_location('wzb',B0); B=importlib.util.module_from_spec(sp); sp.loader.exec_module(B)
Mesh,pack,triangulate,rings,extrusion,polygons,QUAD,join=B.Mesh,B.pack,B.triangulate,B.rings,B.extrusion,B.polygons,B.QUAD,B.join
W=sys.argv[1]; t0=time.time()
def log(*a): print(f'{time.time()-t0:5.0f}s',*a,flush=True)
T=np.load(W+'/mdt.npy',mmap_mode='r'); D=np.load(W+'/mds.npy',mmap_mode='r'); 
def samp(A,p,lo=0.):
    p=np.asarray(p,float); k=np.clip(np.floor(p+5121).astype(int),0,10241); v=np.asarray(A[k[:,1],k[:,0]]); return np.where(v<-900,lo,v).astype(float)
B.terrain=lambda p,default:samp(T,p); B.dom_samples=lambda p:np.where((v:=samp(D,p,np.nan))>-900,v,np.nan)
num=lambda s,d=0.:B.number(s,d) if s else d

def records():
    C=pickle.load(open(W+'/cad.pkl','rb')); info={b[0]:b for b in C['building']}; P=C['buildingpart']; O=pickle.load(open(W+'/osm.pkl','rb'))
    nd=np.where((np.asarray(D)>-900)&(np.asarray(T)>-900),np.asarray(D)-np.asarray(T),0); rgb=np.load(W+'/rgb1.npy',mmap_mode='r')
    lab=np.zeros(nd.shape,'i4'); features.rasterize([(p[1].buffer(-.5) if p[1].area>40 else p[1],i+1) for i,p in enumerate(P) if not p[1].buffer(-.5 if p[1].area>40 else 0).is_empty],out=lab,transform=base.G1)
    o=np.argsort(lab.ravel(),kind='stable'); l=lab.ravel()[o]; v=nd.ravel()[o]; a=np.searchsorted(l,np.arange(1,len(P)+2)); S=[v[a[i]:a[i+1]] for i in range(len(P))]
    G=defaultdict(list)
    for i,p in enumerate(P): G[p[0].rsplit('_part',1)[0]].append(i)
    intempo=[p for t,k,r in O if t.get('building:colour')=='gold' and ('building:part' in t or 'building' in t) and k!='inner' for p in [Polygon(r[0]).buffer(0)] if len(r[0])>3]
    gold=[(Polygon(r[0]).buffer(0),num(t.get('min_height')),num(t.get('height'),0),t) for t,k,r in O if t.get('building:colour')=='gold' and k!='inner' and len(r[0])>3]
    church=sh.STRtree([Polygon(r[0]).buffer(0) for t,k,r in O if k!='node' and len(r[0])>3 and (t.get('building') in('church','chapel') or t.get('amenity')=='place_of_worship')])
    named={}
    R=[]; st=Counter()
    for key,ids in G.items():
        b=info.get(key); use,year=(b[2],b[3]) if b else ('',0); old=year<=2016
        ps=[P[i] for i in ids]; al=sh.union_all([p[1].buffer(.01) for p in ps]); c=al.centroid
        if key.startswith('8195301') : st['gold']+=1; continue
        q=np.concatenate([np.asarray(r) for g in polygons(al) for r in rings(g)]); ground=float(np.percentile(samp(T,q),25))
        rat=[(np.percentile(S[i],85)/p[2],p[1].area) for i,p in zip(ids,ps) if p[2]>=5 and len(S[i])>=20 and np.percentile(S[i],85)>2.2*p[2]]
        fmax=max(p[2] for p in ps); r=3.0
        if rat and old: x=np.array(rat); k=np.argsort(x[:,0]); w=np.cumsum(x[k,1]); r=float(np.clip(x[k[np.searchsorted(w,w[-1]*.6)],0],2.75,3.75))
        elif not old and fmax>=5: st['new']+=1; r=3.1
        L=defaultdict(list)
        for i,p in zip(ids,ps):
            f=p[2]; h=None; s=S[i]
            if f==0:
                continue
            if len(s)>=9 and old: m=float(np.percentile(s,60)); h=m if (2.2<m<f*3.7+3.6 and f<5) or (f>=5 and abs(m-f*r)<2.2 and p[1].area>60) else None
            L[f].append((p[1],h,p[1].area))
        out=[]
        for f,v in L.items():
            hs=[(h,a) for _,h,a in v if h]; h0=f*r+.5 if f>=5 else (f*3.05+.5)
            if hs:
                x=np.array(hs); k=np.argsort(x[:,0]); w=np.cumsum(x[k,1]); h0=float(x[k[np.searchsorted(w,w[-1]*.5)],0]) if f<5 or len(hs)==1 else h0
            # keep clearly different low roofs apart
            grp=defaultdict(list)
            for g,h,a in v: grp[round((h-h0)/2.5) if h and f<5 and a>60 else 0].append((g,h))
            for z,gs in grp.items():
                h=float(np.median([h for g,h in gs if h])) if z else h0
                for g in polygons(sh.union_all([g.buffer(.02,join_style='mitre') for g,_ in gs]).buffer(-.02,join_style='mitre').simplify(.04)):
                    if g.area>=(2.5 if f<5 else 1.2): out.append((g,f,max(h,2.4)))
        if not out: continue
        cls=2 if len(church.query(c,predicate='within')) else 3 if use in('3_industrial','2_agriculture') else 1 if use in('4_2_retail','4_1_office','4_3_publicServices') or fmax>=3 else 0
        ar=sum(g.area for g,_,_ in out); red=0
        if fmax<=3:
            m=[g for g,f,h in out]; pts=[(i,j) for g in m for j in np.arange(g.bounds[1]+.5,g.bounds[3],1.5) for i in np.arange(g.bounds[0]+.5,g.bounds[2],1.5) if g.contains(Point(i,j))][:200]
            if pts: k=np.array(pts); k=np.floor(k+5121).astype(int).clip(0,10241); x=np.asarray(rgb[k[:,1],k[:,0],:3],float); lit=x.mean(1)>70; red=float((x[lit,0]/(x[lit,2]+1)).mean()) if lit.sum()>3 else 0
        R.append(dict(key=key,use=use,year=year,ground=ground,cls=cls,red=red,parts=[(g,f,ground+h) for g,f,h in out],r=r)); st['b']+=1; st['tower']+=fmax>=10
    # Intempo comes from the storey outlines in OpenStreetMap
    g0=float(samp(T,[[-1996,-333]])[0]); R.append(dict(key='intempo',use='gold',year=2021,ground=g0,cls=5,red=0,r=3.6,parts=[(p,f,g0+f*188/47.) for f,p in sorted(((f,p) for f in(46,47,48) for p in polygons(sh.union_all([q[1].buffer(.02,join_style='mitre') for q in P if q[0].startswith('8195301') and q[2]==f and q[1].area>20]))),key=lambda x:-x[0])],hang=[(p,g0+m,g0+h) for p,m,h,t in gold if h and m and p.area>1]))
    print('gold parts',[(round(p.area),m,h,t.get('building:levels')) for p,m,h,t in gold][:60])
    pickle.dump(R,open(W+'/recs.pkl','wb')); log(dict(st),len(R),'records'); return R

def runs(r):
    """ring -> list of vertex index runs that turn less than 24 degrees (a facade, flat or curved)"""
    n=len(r); e=np.roll(r,-1,0)-r; l=np.hypot(*e.T); a=np.arctan2(e[:,1],e[:,0]); d=abs((a-np.roll(a,1)+np.pi)%(2*np.pi)-np.pi); brk=np.nonzero(d>.42)[0]
    if not len(brk): return [list(range(n))+[0]]
    return [[(brk[i]+k)%n for k in range((brk[(i+1)%len(brk)]-brk[i]-1)%n+2)] for i in range(len(brk))]
def quad(m,a,b,y0,y1,kind,flags=0,flip=False):     # wall piece from a to b, seen from its right-hand side when flip is False
    q=np.array([[a[0],a[1],y0],[b[0],b[1],y0],[b[0],b[1],y1],[a[0],a[1],y1]]); q=q[::-1] if flip else q; m.add(q[QUAD],kind,flags=flags)
def flat(m,pts,y,up,kind,flags=0): q=np.column_stack([pts,np.full(4,y)]); q=q if up else q[::-1]; m.add(q[QUAD],kind,flags=flags)
def box(m,c,t,a,b,y0,y1,kind,flags=0):
    n=np.array([-t[1],t[0]]); p=[c+t*(sx*a/2)+n*(sy*b/2) for sx,sy in((-1,-1),(1,-1),(1,1),(-1,1))]; g=Polygon(p); m.add(extrusion(rings(g),lambda r:np.full(len(r),y0),lambda r:np.full(len(r),y1)),kind,flags=flags); m.add(triangulate([np.column_stack([k,np.full(len(k),y1)]) for k in rings(g)]),kind,flags=flags)

def exposed(a,b,n,top,self_):
    """split edge a-b where neighbours begin or end; yields (p,q,lowest visible height or None)"""
    L=math.hypot(*(b-a)); 
    if L<.03: return
    t=(b-a)/L; cut=[0.,L]; near=TREE.query(LineString([a,b]).buffer(.3)); near=[k for k in near if k!=self_]
    for k in near:
        for r in RG[k]:
            d=r-a; u=d@t; w=abs(d@n); cut+=[float(x) for x in u[(w<.12)&(u>.08)&(u<L-.08)]]
    cut=sorted(set(round(c,2) for c in cut)); cut[-1]=L
    for u,v in zip(cut,cut[1:]):
        if v-u<.03: continue
        m=a+t*(u+v)/2+n*.14; hb=max([PT[k] for k in near if sh.contains_xy(PO[k],*m)],default=None)
        if hb is not None and hb>=top-.06: continue
        yield u,v,hb

def hip(m,g,top,slope=.36):
    """tiled roof with overhang; rings pushed inwards follow the ridge of any outline"""
    e=.35; o=g.buffer(e,join_style='mitre',mitre_limit=2.5)
    if o.geom_type!='Polygon' or len(o.interiors): return False
    rad=sh.maximum_inscribed_circle(o,tolerance=.1).length
    y0=top-e*slope; rect=o.minimum_rotated_rectangle
    if o.area>.93*rect.area:
        q=np.array(rect.exterior.coords)[:4]; l=np.hypot(*(q[1]-q[0])),np.hypot(*(q[2]-q[1])); q=q if l[0]>=l[1] else np.roll(q,-1,0); a,b=max(l),min(l); t=(q[1]-q[0])/a; s=(q[2]-q[1])/b; h=y0+b/2*slope
        A,Z=q[0]+s*b/2+t*b/2,q[1]+s*b/2-t*b/2; P=[np.r_[v,y0] for v in q]; A,Z=np.r_[A,h],np.r_[Z,h]
        F=[(P[0],P[1],Z),(P[0],Z,A),(P[2],P[3],A),(P[2],A,Z),(P[1],P[2],Z),(P[3],P[0],A)]; tri=np.array(F)
    else:
        tri=[]; lv=[0,rad*.5,rad*.93]; Q=[o]+[o.buffer(-d,join_style='mitre',mitre_limit=2.5) for d in lv[1:]]
        for i in range(2):
            for d in polygons(Q[i].difference(Q[i+1])):
                rs=rings(d); 
                def hh(r,i=i): s=sh.distance(sh.points(r),Q[i].boundary); return y0+(lv[i]+np.minimum(s,lv[i+1]-lv[i]))*slope
                tri.append(triangulate([np.column_stack([r,hh(r)]) for r in rs]))
        for p in polygons(Q[2]): tri.append(triangulate([np.column_stack([r,np.full(len(r),y0+lv[2]*slope)]) for r in rings(p)]))
        if not tri: return False
        tri=np.concatenate(tri)
    k=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2]; tri[k>0]=tri[k>0][:,::-1]       # left-handed: up is negative
    m.add(tri,0,flags=1); w=o.difference(g.buffer(-.02))
    for p in polygons(w):
        x=triangulate([np.column_stack([r,np.full(len(r),y0-.12)]) for r in rings(p)]); m.add(x[:,::-1],7)
    m.add(extrusion(rings(o),lambda r:np.full(len(r),y0-.12),lambda r:np.full(len(r),y0+.02)),7); return True

def house(R,far,near,st):
    seed=zlib.crc32(R['key'].encode())&65535; rnd=np.random.default_rng(seed); cls=R['cls']; g0=R['ground']; fmax=max(f for _,f,_ in R['parts']); hotel=R['use']=='4_2_retail'
    style=rnd.choice([0,1,2],p=[.5,.36,.14]); glass=rnd.random()<.3 or R['year']>2005; depth=rnd.uniform(1.1,1.7); inset=rnd.uniform(.15,.6)
    if R['key'].startswith('7286904YH4678N'): seed=next(k for k in range(65536) if (v:=(math.sin(k*.013*91.3458)*47453.5453)%1)>.12 and v<.14)      # Gran Hotel Bali is pale
    M,N=Mesh(R['key'],cls),Mesh(R['key'],cls); M.seed=N.seed=seed
    for pi,(g,f,top) in enumerate(R['parts']):
        c=4 if f>=5 and cls in(0,1) else cls; M.cls=N.cls=c; idx=IDX[R['key'],pi]; E=top-g0; fh=E/f; pitched=cls==0 and f<=3 and R['red']>1.32 and 25<g.area<420 and hip(M,g,top); par=1.0 if f>=3 and not pitched else .35 if not pitched and f>0 else 0
        if not pitched:
            M.add(triangulate([np.column_stack([r,np.full(len(r),top)]) for r in rings(g)]),0,flags=2 if f>=5 else 0)
        rs=rings(sh.geometry.polygon.orient(g,1)); longest=0; W_=[]
        for r in rs:
            for k in runs(r): L=np.hypot(*np.diff(r[k],axis=0).T).sum(); W_.append((r,k,L)); longest=max(longest,L)
        for r,k,L in W_:
            p=r[k]; seg=np.diff(p,axis=0); ln=np.hypot(*seg.T); ok=ln>.02
            if not ok.any(): continue
            bal=c==4 and style<2 and L>4.5 and g.area>70 and (L>.45*longest or rnd.random()<.45); fl=(2 if bal else 0)|(16 if bal and style==1 and L>=8 else 0)|(4 if glass else 0)|(8 if cls==1 or hotel else 0)
            u0=0; free=[]                                       # outward normal: in x,z with orient(+1) the outside lies to the right of the travel direction
            for i in range(len(seg)):
                if ln[i]<.02: free.append(None); continue
                t=seg[i]/ln[i]; n=np.array([t[1],-t[0]]); bot=[]
                for u,v,hb in exposed(p[i],p[i+1],n,top,idx):
                    a,b=p[i]+t*u,p[i]+t*v; s=samp(T,a+np.linspace(0,1,4)[:,None]*(b-a)+n*.3); lo=min(s.min()-.8,g0) if hb is None else hb-.02; bot.append((u,v,hb if hb is not None else s.mean()))
                    # lower-left, lower-right as seen from outside: outside sees b on the left
                    Q=np.array([[b[0],b[1],lo],[a[0],a[1],lo],[a[0],a[1],top],[b[0],b[1],top]]); U=np.array([[L-u0-v,max(0,lo-g0)],[L-u0-u,max(0,lo-g0)],[L-u0-u,E],[L-u0-v,E]])
                    M.add(Q[QUAD],1,U[QUAD],L,E,f,fl)
                    if par: q=Q.copy(); q[:2,2]=top; q[2:,2]=top+par; (M if f>=5 else N).add(q[QUAD],7); 
                free.append(max(x[2] for x in bot) if bot and sum(x[1]-x[0] for x in bot)>.9*ln[i] else None); u0+=ln[i]
            if bal and all(x is not None for x in free):
                # offset line for the balconies
                T_=[s/l for s,l in zip(seg,ln) if l>.02]; pp=[p[0]]+[p[i+1] for i in range(len(seg)) if ln[i]>.02]; nn=[np.array([t[1],-t[0]]) for t in T_]; bottom=max(x for x in free)
                vn=[nn[0]]+[(a+b)/(1+a@b) for a,b in zip(nn,nn[1:])]+[nn[-1]]; pp=np.array(pp); vn=np.array(vn); s=np.r_[0,np.cumsum(np.hypot(*np.diff(pp,axis=0).T))]; tot=s[-1]
                def cutline(a,b): z=np.unique(np.r_[a,s[(s>a+.05)&(s<b-.05)],b]); f1=lambda q:np.column_stack([np.interp(z,s,q[:,0]),np.interp(z,s,q[:,1])]); return f1(pp),f1(vn)
                if style==0 or tot<8: sp_=[(inset,tot-inset)]
                else: nb=max(1,round(tot/6.4)); w=tot/nb; sp_=[(i*w+w*.12,i*w+w*.80) for i in range(nb)]
                lines=[cutline(a,b) for a,b in sp_ if b-a>1.2]
                for fl_ in range(1,f):
                    y=g0+fl_*fh
                    if y<bottom+2.2: continue
                    for q,v in lines:
                        o=q+v*depth; oi=q+v*(depth-.09); yb,yt=y-.17,y+1.02
                        for j in range(len(q)-1):
                            flat(N,[q[j+1],q[j],o[j],o[j+1]],y+.03,True,7,2); flat(N,[q[j+1],q[j],o[j],o[j+1]],yb,False,7,2)
                            if glass: quad(N,o[j+1],o[j],yb,y+.1,7,1); quad(N,o[j+1],o[j],y+.1,yt,8); quad(N,o[j+1],o[j],y+.1,yt,8,flip=True)
                            else: quad(N,o[j+1],o[j],yb,yt,7,1); quad(N,oi[j+1],oi[j],y,yt,7,1,flip=True); flat(N,[oi[j+1],oi[j],o[j],o[j+1]],yt,True,7,1)
                        for e,fp in((0,True),(-1,False)):
                            if glass: quad(N,q[e],o[e],yb,y+.1,7,1,flip=not fp); quad(N,q[e],o[e],y+.1,yt,8); quad(N,q[e],o[e],y+.1,yt,8,flip=True)
                            else: quad(N,q[e],o[e],yb,yt,7,1,flip=not fp); quad(N,q[e],oi[e],y,yt,7,1,flip=fp)
                        st['balconies']+=1
        if par:                                                 # inside of the parapet and things on the roof
            q=g.buffer(-.24,join_style='mitre'); MM=M if f>=5 else N
            for p in polygons(g.difference(q)): MM.add(triangulate([np.column_stack([r,np.full(len(r),top+par)]) for r in rings(p)]),7)
            for p in polygons(q):
                x=extrusion(rings(p),lambda r:np.full(len(r),top-.05),lambda r:np.full(len(r),top+par)); MM.add(x[:,::-1],7)
            if f>=4 and g.area>90 and cls!=3:
                rr=np.array(g.minimum_rotated_rectangle.exterior.coords); e=np.diff(rr,axis=0); t=e[np.argmax(np.hypot(*e.T))]; t=t/np.hypot(*t); inn=g.buffer(-2.6); k0=0
                if not inn.is_empty and not any(h2>top+1.5 and g2.distance(g)<1 for g2,f2,h2 in R['parts']):
                    c0=np.array(inn.representative_point().coords[0]); box(M,c0,t,min(6,g.area**.5*.3),3.4,top,top+2.9,7,0); k0=1
                n=np.array([-t[1],t[0]]); bb=inn.bounds if not inn.is_empty else None
                for _ in range(int(min(14,g.area/45)) if bb else 0):
                    q=np.array([rnd.uniform(bb[0],bb[2]),rnd.uniform(bb[1],bb[3])])
                    if not inn.contains(Point(q)) or (k0 and np.hypot(*(q-c0))<4.6): continue
                    if rnd.random()<.25: box(N,q,t,1.6,1.6,top+.2,top+1.9,7,2)
                    else: box(N,q,t,1.0,.42,top+.15,top+.95,7,2)
    if 'hang' in R:
        M.cls=N.cls=5
        for g,lo,hi in R['hang']:
            for r in rings(sh.geometry.polygon.orient(g,1)):
                for i in range(len(r)):
                    a,b=r[i],r[(i+1)%len(r)]; L=float(np.hypot(*(b-a)))
                    if L<.02: continue
                    Q=np.array([[b[0],b[1],lo],[a[0],a[1],lo],[a[0],a[1],hi],[b[0],b[1],hi]]); U=np.array([[0,lo-g0],[L,lo-g0],[L,hi-g0],[0,hi-g0]]); M.add(Q[QUAD],1,U[QUAD],L,hi-g0,47,0)
            x=triangulate([np.column_stack([r,np.full(len(r),lo)]) for r in rings(g)]); M.add(x[:,::-1],7,flags=1); M.add(triangulate([np.column_stack([r,np.full(len(r),hi)]) for r in rings(g)]),7,flags=1)
    far.extend(M.parts); near.extend(N.parts); st['houses']+=1

def wall(item,near,st):
    kind,line,h=item; m=Mesh('w%d'%(int(abs(line.coords[0][0])*7)&65535),0); p=np.array(line.segmentize(6).coords); 
    for g in polygons(line.simplify(.03).segmentize(6).buffer(.11,cap_style='flat',join_style='mitre')):
        hi=lambda r:samp(T,r)+h; m.add(extrusion(rings(g),lambda r:samp(T,r)-.4,hi),9); m.add(triangulate([np.column_stack([r,hi(r)]) for r in rings(g)]),9)
    near.extend(m.parts); st['walls']+=1

def chunk(x,z): return math.floor((x+5000)/500),math.floor((z+5000)/500)
def render(task):
    (i,j),ids,br,wl,ex=task; st=Counter(); cx,cz=i*500-4750,j*500-4750; far,near=[],[]
    for k in ids: house(RECS[k],far,near,st)
    for b in br: far.extend(B.make_bridge(*b).parts); st['bridges']+=1
    for w in wl: wall(w,near,st)
    for p in ex: far.extend(p)
    def lift(L):                                  # heights are stored 10 m up, so foundations below sea level stay positive
        o=[]
        for p in L: p=p.copy(); p[:,:,2]+=10; ok=(abs(p[:,:,0]-cx)<650).all(1)&(abs(p[:,:,1]-cz)<650).all(1)&(p[:,:,2]>0).all(1); o.append(p[ok])
        return o
    a,b=pack(lift(far),cx,cz),pack(lift(near),cx,cz)
    if not len(a) and not len(b): return None,st
    if not len(a): a,b=b,a
    n=f'{i}_{j}'
    with open(f'{OUT}/{n}.bin','wb') as f: a.tofile(f); b.tofile(f)
    e=dict(f=n,cx=cx,cz=cz,far=len(a),near=len(b)); q=np.concatenate([a,b])
    for k,l,h,c in(('x','minx','maxx',cx),('z','minz','maxz',cz),('y','y0','y1',0)): o=c-10*(k=='y'); e[l]=o+int(q[k].min())/50; e[h]=o+int(q[k].max())/50
    return e,st

if __name__=='__main__':
    if len(sys.argv)<3: records(); sys.exit()
    OUT=sys.argv[2]; os.makedirs(OUT,exist_ok=True); RECS=pickle.load(open(W+'/recs.pkl','rb')); O=pickle.load(open(W+'/osm.pkl','rb')); PO=[];PT=[];IDX={}
    for R in RECS:
        for i,(g,f,t) in enumerate(R['parts']): IDX[R['key'],i]=len(PO); PO.append(g); PT.append(t)
    TREE=sh.STRtree(PO); RG=[rings(g) for g in PO]; sh.prepare(PO)
    ids=defaultdict(list); br=defaultdict(list); wl=defaultdict(list); ex=defaultdict(list); inb=lambda p:abs(p[0])<5000 and abs(p[1])<5000
    for k,R in enumerate(RECS):
        c=R['parts'][0][0].centroid.coords[0]
        if inb(c): ids[chunk(*c)].append(k)
    areas=[];lines=[]
    for q,(t,k,r) in enumerate(O):
        if k=='node' or len(r[0])<2: continue
        if t.get('man_made')=='bridge' and len(r[0])>3: areas+=[(g,t,q) for g in polygons(Polygon(r[0]).buffer(0))]
        elif t.get('bridge','no') not in('no','construction') and ('highway' in t or 'railway' in t): lines.append((LineString(r[0]),t,q))
        elif t.get('barrier') in('wall','retaining_wall') and k=='way':
            l=LineString(r[0]); c=l.interpolate(.5,normalized=True).coords[0]
            if l.length>1 and inb(c): wl[chunk(*c)].append((t['barrier'],l,float(np.clip(num(t.get('height'),1.5),.4,4))))
    for b in B.bridge_list(areas,lines):
        c=b[0].centroid.coords[0]
        if inb(c) and max(b[0].bounds[2]-b[0].bounds[0],b[0].bounds[3]-b[0].bounds[1])<620: br[chunk(*c)].append(b)
    if os.path.exists(W+'/extra.pkl'):
        for c,parts in pickle.load(open(W+'/extra.pkl','rb')): ex[chunk(*c)].append(parts)
    work=[(k,ids[k],br[k],wl[k],ex[k]) for k in {*ids,*br,*wl,*ex}]; work.sort(key=lambda t:-sum(sum(f for _,f,_ in RECS[i]['parts']) for i in t[1])); only=sys.argv[3:]
    if only: work=[w for w in work if '%d_%d'%w[0] in only]
    log(len(work),'chunks',len(RECS),'houses'); st=Counter(); C=[]
    with mp.get_context('fork').Pool(14) as pool:
        for e,s in pool.imap_unordered(render,work):
            st.update(s); 
            if e: C.append(e)
    C.sort(key=lambda c:(c['cx'],c['cz'])); 
    if not only: json.dump(dict(chunks=C),open(OUT+'/index.json','w'),indent=1)
    log(dict(st),len(C),'chunks',sum(c['far'] for c in C),'far',sum(c['near'] for c in C),'near',sum(os.path.getsize(f"{OUT}/{c['f']}.bin") for c in C)//10**6,'MB')

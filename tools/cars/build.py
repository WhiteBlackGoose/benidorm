"""Car models for the game: cut into parts that can come off, packed small.   usage: python -I build.py DECODED OUT    (DECODED = output of decode.mjs)
Vertex: int16 x4 (position*8000, part), int8 x4 (normal, occlusion), uint8 x4 (sqrt colour, material + 32 if textured), uint16 x2 (atlas uv)."""
import sys,json,gzip,os,numpy as np
from PIL import Image
S,O=sys.argv[1:3]; os.makedirs(O,exist_ok=True)
BODY,BF,BR,BON,BOOT,DFL,DFR,DRL,DRR,ML,MR,GF,GR,GFL,GFR,GRL,GRR,LFL,LFR,LRL,LRR,GUTS,STEER,W0=range(24)      # W0..W0+3: wheels
# cut lines in metres, nose at -z, read off the side views.  bon/boot: z0,z1,lowest y,half width   door: z0,z1,z2,sill,belt   arch: end of the front arch, start of the rear one
SPEC={
'kiebitz':dict(name='Renault Logan',mass=1.0,top=44,acc=4.6,fb=(-1.66,.62),rb=(1.70,.62),bon=(-2.03,-1.04,.70,.64),boot=(1.60,2.3,.66,.62),door=(-.90,.20,1.12,.24,.985),arch=(-.98,.95),mir=(-.80,-.50,.90,1.13,.79),eye=(-.39,1.22,.05),col=['5e97c4','b8231f','eceeee','8fbfa9']),
'falke':dict(name='BMW M3 E30',mass=1.15,top=66,acc=7.4,fb=(-1.58,.56),rb=(1.62,.56),bon=(-1.99,-.80,.72,.66),boot=(1.70,2.4,.60,.64),door=(-.82,.48,1.30,.20,.87),arch=(-.92,.94),mir=(-.62,-.34,.86,1.04,.74),eye=(-.36,1.13,.20),col=['c9481c','14161a','1c4fa0','e8e8e4']),
'reiher':dict(name='Audi A4 Avant',mass=1.4,top=58,acc=5.6,fb=(-1.67,.60),rb=(1.72,.60),bon=(-2.12,-1.02,.73,.64),boot=(1.62,2.4,.62,.64),door=(-.84,.24,1.10,.28,.965),arch=(-.92,.96),mir=(-.68,-.40,.92,1.10,.76),eye=(-.37,1.18,.16),col=['1d3556','a5abb0','24453a','5c1a24']),
'bussard':dict(name='Mercedes E 350',mass=1.7,top=66,acc=6.4,fb=(-1.86,.60),rb=(1.87,.60),bon=(-2.22,-.92,.76,.70),boot=(1.94,2.7,.66,.64),door=(-.82,.31,1.30,.27,1.0),arch=(-1.02,1.04),mir=(-.64,-.36,.96,1.14,.84),eye=(-.353,1.19,.20),col=['6d4128','17191c','eceeee','40607e']),
'kolibri':dict(name='Smart fortwo',mass=.85,top=36,acc=4.8,fb=(-1.12,.60),rb=(1.17,.60),bon=(-1.40,-.84,.62,.60),boot=(.94,1.5,.60,.60),door=(-.50,.56,.56,.30,1.02),arch=(-.58,.58),mir=(-.58,-.34,.98,1.16,.70),eye=(-.325,1.27,.30),col=['2f9c98','e0705a','eadfbf','34383d']),
'albatros':dict(name='Tesla Model 3',mass=1.75,top=64,acc=8.2,fb=(-1.83,.62),rb=(1.84,.62),bon=(-2.18,-1.16,.64,.68),boot=(1.93,2.5,.70,.64),door=(-.92,.26,1.20,.27,.97),arch=(-1.05,1.07),mir=(-.80,-.46,.92,1.10,.83),eye=(-.37,1.15,.15),col=['b9bfc4','111b33','eef0f0','7c1420']),
'suv':dict(name='Family SUV',mass=1.6,top=54,acc=5.6,fb=(-1.73,.56),rb=(1.74,.56),bon=(-2.17,-1.10,.62,.66),boot=(1.70,2.4,.62,.64),door=(-.90,.14,1.17,.24,.875),arch=(-.97,.98),mir=(-.88,-.60,.88,1.07,.80),eye=(-.373,1.171,.003),col=['8c0f16','2b3a30','d8d6cf','4b545c'])}
PU=(0,.7925,1,1)       # where the plate is on the instrument texture of vehicles.js
sm=lambda x,a,b:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def load(n):
    h=json.load(open(f'{S}/{n}.json')); raw=open(f'{S}/{n}.raw','rb').read(); G=lambda q,t,c:None if q is None else np.frombuffer(raw,t,q[1],q[0]).reshape(-1,c).copy()
    for p in h['parts']: p.update(pos=G(p['pos'],'<f4',3),nor=G(p['nor'],'<f4',3),uv=G(p['uv'],'<f4',2),col=G(p['col'],'<f4',4 if p.get('ao') else 3),cav=G(p.get('cav'),'<f4',1),idx=G(p['idx'],'<u4',3).astype(np.int64))
    return h
def material(p,low):
    """role|material of the source -> colour and one of the materials of the shader"""
    r,_,m=p['name'].partition('|'); b=np.array(p['base'][:3],float); t=p['tex']>=0; L=m.lower(); dark=np.array([.018,.018,.019])
    if r in('paint','painted'): return [1,1,1],1
    if r=='glass': return ([.012,.018,.02],2) if 'secondary' not in m else ([.01,.01,.012],4)
    if r=='lens': return [.5,.52,.54],16
    if r=='head': return (b if t else [.75,.77,.8]),17
    if r in('left','right'): return (b if t else [.8,.8,.8] if L=='innerlights' else [.62,.17,.015]),17
    if r=='tail': return (b if t else [.42,.008,.006]),6
    if r=='rev': return (b if t else [.7,.7,.7]),17
    if r in('interior','steer'): return (b if t or b.sum()<2.9 else [.05,.05,.05]),8
    if low: return [1,1,1],4
    if 'chrome' in L or L in('silver','mirror','carbrand','innerlightmetals','tire_rims') : return (b if t else [.45,.46,.48]),3
    if r=='wheel': return (dark if not t and 'rim' not in L else b),(18 if not t or 'tire' in L or 'tier' in L or 'wheel.001' in L else 19)
    return (b if t else np.minimum(b,.05)),(18 if 'rubber' in L or 'bottom' in L or 'Podveska' in m else 4)
def lin(b): return b
def atlas(h,n):
    """all colour textures of one model on one sheet; alpha 255 = paintwork (the texel is its shade), 128 = as it is"""
    use={}
    for p in h['parts']:
        if p['tex']>=0: use.setdefault((p['tex'],p['name'].startswith('painted')),0); a=p['pos'][p['idx']]; use[(p['tex'],p['name'].startswith('painted'))]+=1
    if not use: return None,{}
    ims={}
    for (t,pt) in use:
        im=Image.open(f'{S}/{n}_{t}.webp').convert('RGBA'); a=np.array(im)
        if not pt: a[...,3]=128
        else: a[...,3]=np.where(a[...,3]>190,255,128)
        lim=1024 if pt or max(im.size)>=2048 else 512; im=Image.fromarray(a); k=min(1,lim/max(im.size)); ims[(t,pt)]=im.resize((max(8,int(im.width*k)),max(8,int(im.height*k))),Image.LANCZOS)
    order=sorted(ims,key=lambda k:-ims[k].height); g=8
    for W,H in((1024,1024),(2048,1024),(2048,2048),(4096,2048)):
        x=y=rh=0; at={}; ok=True
        for k in order:
            w,q=ims[k].size
            if x+w+2*g>W: x=0; y+=rh; rh=0
            if y+q+2*g>H or w+2*g>W: ok=False; break
            at[k]=(x+g,y+g); x+=w+2*g; rh=max(rh,q+2*g)
        if ok: break
    assert ok,n; A=np.zeros((H,W,4),np.uint8); A[...,3]=128
    for k,(x,y) in at.items(): A[y-g:y+ims[k].height+g,x-g:x+ims[k].width+g]=np.pad(np.array(ims[k]),((g,g),(g,g),(0,0)),mode='edge')
    Image.fromarray(A).save(f'{O}/{n}.webp',quality=84,alpha_quality=90,method=6)
    return A,{k:(x/W,y/H,ims[k].width/W,ims[k].height/H) for k,(x,y) in at.items()}
def clip(V,planes):
    """split triangles V[n,3,c] along convex region planes (a,b,c,d: inside a x+b y+c z+d>0); returns V and the inside mask"""
    out=[]; cur=V
    for P in planes:
        s=cur[:,:,:3]@np.array(P[:3],float)+P[3]; s[np.abs(s)<2e-4]=0; up=(s>=0).all(1)&(s>0).any(1); dn=(s<=0).all(1); mix=~up&~dn; keep=[cur[up]]; out.append(cur[dn])
        if mix.any():
            T=cur[mix]; q=s[mix]; pos=q>0; one=pos.sum(1)==1; neg1=(q<0).sum(1)==1
            # rotate so the odd vertex comes first
            odd=np.where(one,np.argmax(pos,1),np.argmax(q<0,1)); R=np.arange(len(T))[:,None]; ix=(odd[:,None]+np.arange(3))%3; T=T[R,ix]; q=q[R,ix]
            t1=(q[:,0]/(q[:,0]-q[:,1]))[:,None]; t2=(q[:,0]/(q[:,0]-q[:,2]))[:,None]; a=T[:,0]+(T[:,1]-T[:,0])*t1; b=T[:,0]+(T[:,2]-T[:,0])*t2
            tip=np.stack([T[:,0],a,b],1); q1=np.stack([a,T[:,1],T[:,2]],1); q2=np.stack([a,T[:,2],b],1); keep+=[tip[one],q1[~one],q2[~one]]; out+=[tip[~one],q1[one],q2[one]]
        cur=np.concatenate(keep)
    return cur,np.concatenate(out)
def boxes(L):
    """little dark machinery behind the panels: list of (centre, size, colour, material)"""
    V=[]
    for c,d,col,k in L:
        c=np.array(c,float); d=np.array(d,float)/2
        for a in range(3):
            for s in(-1,1):
                i,j=(a+1)%3,(a+2)%3; q=np.zeros((4,3)); q[:,a]=s*d[a]; q[:,i]=np.array([-1,1,1,-1])*d[i]; q[:,j]=np.array([-1,-1,1,1])*d[j]; n=np.zeros(3); n[a]=s
                for t in((0,1,2),(0,2,3)) if s>0 else ((0,2,1),(0,3,2)): V.append([np.r_[q[x]+c,n,.62,col,k,0,0] for x in t])
    return np.array(V)
def build(n):
    C=SPEC[n]; h=load(n); A,rect=atlas(h,n); I=h['info']; parts=[]; suv=n=='suv'
    for p in h['parts']:                                   # columns: pos3 nor3 ao rgb3 k uv2
        P,N=p['pos'],p['nor']; m=len(P); X=np.zeros((m,13)); X[:,:3]=P; X[:,3:6]=N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9); idx=p['idx']
        if suv: X[:,6]=p['cav'][:,0]; X[:,7:10]=p['col'][:,:3]; X[:,10]=p['col'][:,3]; X[:,11:]=np.clip(p['uv'],0,1)
        else:
            rgb,k=material(p,False); X[:,6]=1. if p['group']!='body' else np.where(N[:,1]<-.5,.45,1.)*(.4+.6*sm(P[:,1],.12,.5)); X[:,7:10]=rgb; X[:,10]=k
        T=X[idx]
        if p['tex']>=0 and not suv:
            uv=p['uv'][idx]; uv=uv-np.floor(uv.min(1,keepdims=True)+1e-4); big=uv.max((1,2))>1.02; r=rect[(p['tex'],p['name'].startswith('painted'))]
            uv=np.where(big[:,None,None],0.,np.clip(uv,0,1)); T[:,:,11]=r[0]+uv[:,:,0]*r[2]; T[:,:,12]=r[1]+uv[:,:,1]*r[3]; T[:,:,10]+=32
            if big.any():                                  # tiled texture: its mean colour
                x,y=int(r[0]*A.shape[1]),int(r[1]*A.shape[0]); w,q=int(r[2]*A.shape[1]),int(r[3]*A.shape[0]); mc=((A[y:y+q,x:x+w,:3]/255.)**2.2).mean((0,1)); T[big,:,10]-=32; T[big,:,7:10]*=mc; print('   tiled',p['name'],big.mean().round(2))
        parts.append((p['group'],p['name'].split('|')[0],T))
    out=[]
    B=np.concatenate([t for g,r,t in parts if g=='body']); role=np.concatenate([np.full(len(t),r) for g,r,t in parts if g=='body']); K=B[:,0,10].astype(int)%32
    ce=B[:,:,:3].mean(1); nn=B[:,:,3:6].mean(1); nn/=np.maximum(np.linalg.norm(nn,axis=1,keepdims=True),1e-9); done=np.zeros(len(B),bool)
    def take(m,part):
        m=m&~done; done[m]=True; out.append((part,B[m]))
    a,b,y0,y1,x0=C['mir']
    if not suv: # the aerial of the Logan would stretch its box
        pass
    q=(ce[:,2]>a)&(ce[:,2]<b)&(ce[:,1]>y0)&(ce[:,1]<y1); take(q&(ce[:,0]<-x0),ML); take(q&(ce[:,0]>x0),MR)
    lamp=np.isin(role,['head','tail','left','right','rev','lens'])|((np.isin(K,[5,6,7]))&suv)
    for z,L,R in((-1,LFL,LFR),(1,LRL,LRR)):
        f=ce[:,2]*z>C['door'][2 if z>0 else 0]*z+.25; take(lamp&f&(ce[:,0]<0),L); take(lamp&f&(ce[:,0]>=0),R)
    gl=(K==2); side=np.abs(nn[:,0])>.62; mid=C['door'][1]; w=ce[:,2]
    take(gl&side&(ce[:,0]<0)&(w<mid),GFL); take(gl&side&(ce[:,0]>0)&(w<mid),GFR); take(gl&side&(ce[:,0]<0),GRL); take(gl&side&(ce[:,0]>0),GRR)
    take(gl&(w<.35),GF); take(gl&(w>=.35),GR)
    rest=B[~done]; rr=role[~done]; inner=(rest[:,0,10].astype(int)%32==8); keep=[]
    def cut(V,planes,part):
        i,o=clip(V,planes); out.append((part,i)); return o
    shell,cab=rest[~inner],rest[inner]
    z,y=C['fb']; shell=cut(shell,[(0,0,-1,z),(0,-1,0,y)],BF); z,y=C['rb']; shell=cut(shell,[(0,0,1,-z),(0,-1,0,y)],BR)
    z0,z1,y,x=C['bon']; shell=cut(shell,[(0,0,1,-z0),(0,0,-1,z1),(0,1,0,-y),(1,0,0,x),(-1,0,0,x)],BON)
    z0,z1,y,x=C['boot']; bt=[(0,0,1,-z0),(0,1,0,-y),(1,0,0,x),(-1,0,0,x)]+([(0,-1,0,1.16)] if n in('kiebitz','falke','bussard','albatros') else []); shell=cut(shell,bt,BOOT)
    d0,d1,d2,s,belt=C['door']; ar=C['arch'][1]
    dy,dz=.47,d2-ar; ln=(0,dy,-dz,-(dy*(s+.02)-dz*ar)) if dz>0 else None      # the rear wheel arch takes a corner of the rear door
    for V_,xx in((0,.60),(1,.66)):
        V=(shell,cab)[V_]
        for sg,F_,R_ in((-1,DFL,DRL),(1,DFR,DRR)):
            base=[(sg,0,0,-xx),(0,1,0,-s),(0,-1,0,belt)]
            V=cut(V,base+[(0,0,1,-d0),(0,0,-1,d1)]+([ln] if d1==d2 and ln else []),F_)
            if d2>d1: V=cut(V,base+[(0,0,1,-d1),(0,0,-1,d2)]+([ln] if ln else []),R_)
        if V_: cab=V
        else: shell=V
    out+= [(BODY,shell),(BODY,cab)]
    # number plates, where the sources had them taken off: centre height front, rear
    pl=dict(kiebitz=(.36,.43),falke=(.40,.672),reiher=(.37,.79),bussard=(.40,.80),kolibri=(.36,.66),albatros=(.42,.775)).get(n)
    if pl:
        Q=np.concatenate([v for p,v in out if p in(BF,BR,BOOT,BODY)]).reshape(-1,13)[:,:3]
        for s_,y in zip((-1,1),pl):
            q=Q[(np.abs(Q[:,0])<.24)&(np.abs(Q[:,1]-y)<.05)&(Q[:,2]*s_>0)]; ends=[]
            for dy in(-.055,.055):
                w=Q[(np.abs(Q[:,0])<.27)&(np.abs(Q[:,1]-y-dy)<.035)&(Q[:,2]*s_>1)]; ends.append(((w[:,2]*s_).max() if len(w) else (q[:,2]*s_).max())+.012)
            c=[]
            for u,v in((0,0),(1,0),(1,1),(0,1)): c.append(np.r_[-s_*-1*(u-.5)*.52*1.0,y+(v-.5)*.11,ends[v]*s_,0,0,s_,1,1,1,1,12,PU[0]+u*(PU[2]-PU[0]),PU[1]+v*(PU[3]-PU[1])])
            out.append(((BF if y<C['fb'][1] else BODY) if s_<0 else (BR if y<C['rb'][1] else BOOT),np.array([[c[0],c[1],c[2]],[c[0],c[2],c[3]]])))
    # what is behind the panels
    P=np.concatenate([v for p,v in out if p in(BODY,BF,BR,BON,BOOT)]).reshape(-1,13)[:,:3]; z0,z1,_,x=C['bon']; hb=min((P[(np.abs(P[:,2]-z)<.09)&(np.abs(P[:,0])<.5),1].max() for z in np.linspace(z0+.15,z1-.05,8))); lo=P[:,2].min(); hi=P[:,2].max(); hw=abs(I['hubs'][0][0])-.17; fz=I['hubs'][0][2]
    b0,b1,by,bx=C['boot']; st,bl,rd=[.12]*3,[.012]*3,[.16,.01,.01]; f=lo+.20; t=hb-.10
    L=[((0,.44,f),(1.16,.09,.06),st,4),((0,(.36+t)/2,f+.07),(.92,t-.36,.05),bl,4),((0,t-.02,f+.05),(1.2,.03,.09),[.05]*3,4),
       ((0,.42,fz+.05),(.62,.30,.52),[.07,.07,.072],4),((0,(.55+t)/2,fz+.05),(.46,max(.06,t-.55),.44),bl,4),((-.10,t-.015,fz-.02),(.09,.03,.09),rd,4),((.5,.56,fz+.42 if n!='kolibri' else fz+.2),(.24,.17,.20),[.02]*3,4),((-.5,.55,fz+.40 if n!='kolibri' else fz+.2),(.18,.18,.22),[.32,.31,.28],4),
       ((-hw+.06,.52,(f+z1)/2),(.05,.14,z1-f),[.04]*3,4),((hw-.06,.52,(f+z1)/2),(.05,.14,z1-f),[.04]*3,4),((0,.30,(f+z1)/2),(1.1,.03,z1-f),bl,4),
       ((0,.44,hi-.19),(1.16,.09,.06),st,4),((0,.33,(b0+hi-.2)/2),(1.1,.04,max(.2,hi-.25-b0)),[.03]*3,4),((-.55,.47,(b0+hi-.2)/2),(.04,.26,max(.2,hi-.3-b0)),[.03]*3,4),((.55,.47,(b0+hi-.2)/2),(.04,.26,max(.2,hi-.3-b0)),[.03]*3,4)]
    out.append((GUTS,boxes(L)))
    for g,r,t in parts:
        if g=='steer': out.append((STEER,t))
    W=np.concatenate([t for g,r,t in parts if g=='wheel'])
    if suv: pass
    else:                                                  # outside of the source wheel faces +x?
        o=np.concatenate([t for g,r,t in parts if g=='wheel' and True]); 
    for i,hub in enumerate(I['hubs']):
        w=W.copy(); s=1 if hub[0]>0 else -1
        if s<0: w[:,:,0]*=-1; w[:,:,3]*=-1; w=w[:,::-1]
        out.append((W0+i,w))
    return C,I,out,A is not None
def lowmesh(n):
    C=SPEC[n]; h=load(n+'_low'); I=h['info']; out=[]
    for p in h['parts']:
        P,N=p['pos'],p['nor']; X=np.zeros((len(P),13)); X[:,:3]=P; X[:,3:6]=N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
        if n=='suv': X[:,6]=np.maximum(.4,p['cav'][:,0]); X[:,7:10]=p['col'][:,:3]; k=p['col'][:,3]; X[:,10]=np.where(np.isin(k,[5,7]),17,np.where(np.isin(k,[12,14]),4,k))
        else:
            rgb,k=material(p,'|' not in p['name']); rgb=np.minimum(rgb,.12) if p['tex']>=0 and k in(4,18) else rgb; c=p['col'] if p['col'] is not None else np.ones((len(P),3)); X[:,6]=(.45+.55*sm(P[:,1],.12,.5)); X[:,10]=k; X[:,7:10]=np.array(rgb)*(c if p['name']=='misc' or p['name'] in('head','left','right','tail','rev') and c.min()<.98 else 1)
        out.append((BODY,X[p['idx']]))
    R=I['R']; w=[]; m=14; ang=np.arange(m+1)/m*2*np.pi
    for i,hub in enumerate(I['hubs']):
        s=1 if hub[0]>0 else -1
        def ring(x0,r0,x1,r1,nx,nr,col,k):
            for j in range(m):
                p=[np.r_[s*x+hub[0],np.cos(a)*r+hub[1],np.sin(a)*r+hub[2],s*nx,np.cos(a)*nr,np.sin(a)*nr,.6,col,k,0,0] for x,r,a in((x0,r0,ang[j]),(x1,r1,ang[j]),(x1,r1,ang[j+1]),(x0,r0,ang[j+1]))]
                w.append([p[0],p[1],p[2]]); w.append([p[0],p[2],p[3]])
        ring(-.10,R,.09,R,0,1,[.018]*3,18); ring(.09,R,.10,R*.66,1,0,[.02]*3,18); ring(.10,R*.66,.07,.03,1,0,[.30,.31,.33],3)
    out.append((W0,np.array(w))); return out
def pack(out,f):
    V=np.concatenate([v for p,v in out if len(v)]); part=np.concatenate([np.full(len(v),p) for p,v in out if len(v)]); o=np.argsort(part,kind='stable'); V=V[o]; part=part[o]
    ar=np.linalg.norm(np.cross(V[:,1,:3]-V[:,0,:3],V[:,2,:3]-V[:,0,:3]),axis=1)>1e-9; V=V[ar]; part=part[ar]
    F=V.reshape(-1,13); P=np.repeat(part,3); nrm=F[:,3:6]/np.maximum(np.linalg.norm(F[:,3:6],axis=1,keepdims=True),1e-9)
    A=np.zeros(len(F),dtype=[('p','<i2',4),('n','i1',4),('c','u1',4),('u','<u2',2)]); A['p'][:,:3]=np.clip(np.round(F[:,:3]*8000),-32767,32767); A['p'][:,3]=P; A['n'][:,:3]=np.round(nrm*127); A['n'][:,3]=np.round(np.clip(F[:,6],0,1)*127); A['c'][:,:3]=np.round(np.sqrt(np.clip(F[:,7:10],0,1))*255); A['c'][:,3]=np.round(F[:,10]); A['u']=np.round(np.clip(F[:,11:],0,1)*65535)
    u,first,inv=np.unique(A.view('V20').ravel(),return_index=True,return_inverse=True); r=np.argsort(np.argsort(first)); inv=r[inv.ravel()]; A=A[np.sort(first)]
    n=len(A); idx=inv.reshape(-1,3).astype('<u4'); cnt=np.bincount(part,minlength=27)*3
    # planes of bytes, positions and indices as differences: gzip likes that
    q=np.diff(A['p'].astype(int),axis=0,prepend=0).astype('<i2'); by=lambda a:np.frombuffer(np.ascontiguousarray(a).tobytes(),np.uint8).reshape(len(a),-1).T.tobytes()
    di=np.diff(idx.ravel().astype(np.int64),prepend=0).astype('<i4'); b=gzip.compress(by(q)+by(np.diff(A['n'].astype(int),axis=0,prepend=0).astype('i1'))+by(A['c'])+by(A['u'])+by(di.reshape(-1,1)),9,mtime=0); open(f,'wb').write(b)
    print(f'   {os.path.basename(f)} {n} vertices {len(idx)} triangles {len(b)//1024} kB'); return n,len(idx)*3,[int(x) for x in cnt],V,part
def one(n):
    print(n); C,I,out,tex=build(n); nv,ni,cnt,V,part=pack(out,f'{O}/{n}.bin'); lv,li,_,_,_=pack(lowmesh(n),f'{O}/{n}_low.bin'); box=[]
    for p in range(27):
        q=V[part==p].reshape(-1,13)[:,:3]; box.append([[round(float(x),3) for x in q.min(0)],[round(float(x),3) for x in q.max(0)]] if len(q) else None)
    B=V[np.isin(part,[0,1,2,3,4,5,6,7,8])].reshape(-1,13)[:,:3]; roof=B[B[:,1]>B[:,1].max()-.45]; top=float(np.median([m.max() for m in (B[np.abs(B[:,2]-q)<.12][:,1] for q in np.linspace(.1,.8,8)) if len(m)])); z0,z1,_,_=C['bon']; bz=C['boot'][0]; ty=lambda z:float(B[(np.abs(B[:,2]-z)<.16)&(np.abs(B[:,0])<.55)&(B[:,1]<top+.02),1].max())
    hi=B[(B[:,1]>top-.12)&(B[:,1]<top+.03)]; return (dict(id=n,name=C['name'],tex=tex,mass=C['mass'],top=C['top'],acc=C['acc'],eye=C['eye'],col=C['col'],nv=nv,ni=ni,lv=lv,li=li,parts=cnt,box=box,R=round(I['R'],4),hubs=[[round(x,4) for x in q] for q in I['hubs']],wheel=I['wheel'],
      half=round(float(np.percentile(np.abs(B[:,0]),99)),3),front=round(float(B[:,2].min()),3),rear=round(float(B[:,2].max()),3),roof=[round(top,3),round(float(hi[:,2].min()),3),round(float(hi[:,2].max()),3)],
      hinge=[[round(ty(z1),3),z1],[round(ty(bz),3),bz],[C['door'][0],C['door'][1]]]))
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(7) as p: J=p.map(one,list(SPEC))
    json.dump(J,open(O+'/cars.json','w'),separators=(',',':'))

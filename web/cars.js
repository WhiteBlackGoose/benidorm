// All cars of the city: parked ones, the one you drive, and wrecks. Rigid bodies on four sprung wheels, collisions, damage.
import {CarLook,PART,DENTS} from './carlook.js';
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),ease=(dt,k)=>1-Math.exp(-dt*k),rnd=(a,b)=>a+Math.random()*(b-a),hash=i=>{const h=Math.sin(i*12.9898)*43758.5453;return h-Math.floor(h);};
const COM=.50,OMEGA=10.7,SAG=9.81/(OMEGA*OMEGA),ROAD=new Set([1,6,7,9]),far=1e9;
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],norm=a=>{const l=Math.hypot(a[0],a[1],a[2])||1;return[a[0]/l,a[1]/l,a[2]/l];};
const quat=(yaw,pitch=0,roll=0)=>{const a=yaw/2,b=pitch/2,c=roll/2,sa=Math.sin(a),ca=Math.cos(a),sb=Math.sin(b),cb=Math.cos(b),sc=Math.sin(c),cc=Math.cos(c);return[ca*sb*cc+sa*cb*sc,sa*cb*cc-ca*sb*sc,ca*cb*sc-sa*sb*cc,ca*cb*cc+sa*sb*sc];};
const matOf=([x,y,z,w])=>[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)];   // rows
const mul=(R,v)=>[R[0]*v[0]+R[1]*v[1]+R[2]*v[2],R[3]*v[0]+R[4]*v[1]+R[5]*v[2],R[6]*v[0]+R[7]*v[1]+R[8]*v[2]],tmul=(R,v)=>[R[0]*v[0]+R[3]*v[1]+R[6]*v[2],R[1]*v[0]+R[4]*v[1]+R[7]*v[2],R[2]*v[0]+R[5]*v[1]+R[8]*v[2]];
const spin=(q,w,dt)=>{const[x,y,z,s]=q,a=w[0]*dt/2,b=w[1]*dt/2,c=w[2]*dt/2,r=[x+a*s+b*z-c*y,y+b*s+c*x-a*z,z+c*s+a*y-b*x,s-a*x-b*y-c*z],l=Math.hypot(...r);return r.map(v=>v/l);};

class Car{
  constructor(F,m,color,x,y,z,yaw){Object.assign(this,{F,m,color,p:[x,y+COM,z],v:[0,0,0],w:[0,0,0],q:quat(yaw),awake:true,still:0,steer:0,thr:0,brake:0,drop:[0,0,0,0],roll:[0,0,0,0],lost:[0,0,0,0],camber:[0,0,0,0],contacts:0,touch:0,
      engine:100,hp:{},gone:0,crack:0,open:new Float32Array(6),openT:new Float32Array(6),swing:new Float32Array(6),dents:[],soot:0,pull:0,hits:[],wet:0,drown:0,puffT:0,sparkT:0,scr:0,view:null,vis:0,flip:0});
    this.R=matOf(this.q);const l=m.len,h=m.roof[0],wd=m.half*2;this.inv=[12/(h*h+l*l),12/(l*l+wd*wd),12/(h*h+wd*wd)*.85].map(a=>a/1.0);
    const hw=m.half-.03,f=m.front,r=m.rear,[t,r0,r1]=m.roof,b=m.hinge[0],c=m.hinge[1];
    // points of the shell that can touch something: skirts, waist, bonnet and boot edges, roof
    this.pts=[[-hw*.8,.40,f+.26],[hw*.8,.40,f+.26],[-hw*.8,.40,r-.26],[hw*.8,.40,r-.26],[-hw,.26,0],[hw,.26,0],[-hw*.8,.62,f+.05],[0,.6,f],[hw*.8,.62,f+.05],[-hw*.8,.6,r-.04],[0,.55,r],[hw*.8,.6,r-.04],[-hw,.62,f*.55],[hw,.62,f*.55],[-hw,.66,0],[hw,.66,0],[-hw,.66,r*.55],[hw,.66,r*.55],[-.55,b[0]-.05,b[1]],[.55,b[0]-.05,b[1]],[-.55,c[0]-.05,r-.2],[.55,c[0]-.05,r-.2],[-.52,t-.02,r0+.1],[.52,t-.02,r0+.1],[-.52,t-.02,r1-.1],[.52,t-.02,r1-.1]].map(([x,y,z])=>[x,y-COM,z]);}
  get yaw(){const f=[-this.R[2],-this.R[8]];if(Math.hypot(...f)>.25)this.yaw_=Math.atan2(-f[0],-f[1]);return this.yaw_??0;}
  get up(){return this.R[4];}
  get speed(){return -(this.v[0]*this.R[2]+this.v[1]*this.R[5]+this.v[2]*this.R[8]);}
  get y(){return this.p[1]-COM*this.up;}
  world(l){const q=mul(this.R,[l[0],l[1]-COM,l[2]]);return[this.p[0]+q[0],this.p[1]+q[1],this.p[2]+q[2]];}
  local(P){const q=tmul(this.R,[P[0]-this.p[0],P[1]-this.p[1],P[2]-this.p[2]]);return[q[0],q[1]+COM,q[2]];}
  iw(t){const b=tmul(this.R,t);return mul(this.R,[b[0]*this.inv[0],b[1]*this.inv[1],b[2]*this.inv[2]]);}   // inverse inertia per unit mass
  velAt(r){const c=cross(this.w,r);return[this.v[0]+c[0],this.v[1]+c[1],this.v[2]+c[2]];}
  push(J,r){for(let i=0;i<3;i++)this.v[i]+=J[i];const t=this.iw(cross(r,J));for(let i=0;i<3;i++)this.w[i]+=t[i];}                          // impulse per unit mass
  // one contact with something that does not move; n points at the car
  contact(P,n,depth,e,mu,note){const r=[P[0]-this.p[0],P[1]-this.p[1],P[2]-this.p[2]],u=this.velAt(r),vn=dot(u,n);if(vn<0){const a=cross(r,n),K=1+dot(cross(this.iw(a),r),n),j=-(1+(vn<-2?e:0))*vn/K;this.push(n.map(x=>x*j),r);
      const t=[u[0]-vn*n[0],u[1]-vn*n[1],u[2]-vn*n[2]],l=Math.hypot(...t);if(l>1e-3){const d=t.map(x=>x/l),b=cross(r,d),Kt=1+dot(cross(this.iw(b),r),d),f=Math.min(mu*j,l/Kt);this.push(d.map(x=>-x*f),r);}
      this.hits.push({P,n,dv:j,slide:l,note});}
    const c=Math.min(depth,.25)*(note==='ground'?.25:.5);if(c>0)for(let i=0;i<3;i++)this.p[i]+=n[i]*c;this.touch=.2;}
  control(k){const c=this.ctl={go:k('KeyW')||k('ArrowUp'),back:k('KeyS')||k('ArrowDown'),lr:clamp((k('KeyA')||k('ArrowLeft'))-(k('KeyD')||k('ArrowRight')),-1,1),hand:k('Space')};return c;}
  // turned back onto its wheels by hand: lifted, rolled over and set down
  upright(dt){this.flip-=dt;const p=this.p,t=clamp(1-this.flip/1.4,0,1),e=t*t*(3-2*t),a=this.from??={q:this.q.slice(),y:p[1],to:quat(this.yaw)},s=dot(a.q,a.to)+a.q[3]*a.to[3]<0?-1:1,q=a.q.map((x,i)=>x*(1-e)+a.to[i]*s*e),l=Math.hypot(...q)||1;this.q=q.map(x=>x/l);const g=this.F.height(p[0],p[2],p[1]+.5);p[1]=a.y+(g+COM+.06-a.y)*e+.75*Math.sin(Math.PI*t);this.R=matOf(this.q);this.v=[0,0,0];this.w=[0,0,0];this.touch=0;if(this.flip<=0){this.from=null;this.flip=0;}}
  step(dt){if(this.flip>0)return this.upright(dt);const F=this.F,m=this.m,c=this.ctl||{go:0,back:0,lr:0,hand:1},R=this.R=matOf(this.q),up=[R[1],R[4],R[7]],p=this.p,v=this.v,w=this.w;let vf=this.speed;const sp=Math.abs(vf),cls=F.cls(p[0],p[2]),road=ROAD.has(cls),grip=road?14.5:cls===10?8:10,alive=this.engine>0&&this.drown<1;
    // full lock asks for exactly the sideways grip there is; a bent axle pulls to one side
    const lock=Math.min(.6,Math.atan(grip*2.65/Math.max(sp*sp,1)));this.steer+=(c.lr*lock+this.pull*Math.min(1,sp/8)*Math.min(lock,.12)-this.steer)*ease(dt,c.lr?7:10);
    v[1]-=9.81*dt;let n4=0;const L=m.hubs[2][2]-m.hubs[0][2],power=alive?m.acc*(.35+.65*clamp(this.engine/60,0,1)):0,top=(road?m.top:m.top*.45)*(.5+.5*clamp(this.engine/50,0,1));this.brake=0;
    let fx=0,hold=0;if(c.go&&vf>=-.4)fx=Math.max(-2.5,power*(sp<9?1.25:1)*(c.go-vf/top));else if(c.go){hold=10;this.brake=1;}else if(c.back&&vf>.4){hold=11;this.brake=1;}else if(c.back)fx=vf>-8&&alive?-3.6:0;else hold=.5+.02*sp+(road?0:1.2)+(sp<.6?6:0);
    this.thr+=((c.go&&alive?1:0)-this.thr)*ease(dt,5);
    for(let i=0;i<4;i++){if(this.lost[i]){this.drop[i]=0;continue;}const h=m.hubs[i],r0=mul(R,[h[0],h[1]-COM,h[2]]),hx=p[0]+r0[0],hy=p[1]+r0[1],hz=p[2]+r0[2];this.roll[i]+=(sp>.05?vf:0)*dt/m.R;if(R[4]<.25){this.drop[i]+=(-SAG-this.drop[i])*ease(dt,8);continue;}
      const g=F.height(hx,hz,hy-m.R*.6),x=(g+m.R-hy)/Math.max(R[4],.35);if(x<=-SAG){this.drop[i]+=(-SAG-this.drop[i])*ease(dt,12);continue;}
      if(x>.42){if(v[1]<-9)this.slam(i,-v[1]);const q=F.wall(hx,hz,hy,v);this.contact([hx,hy,hz],q.n,q.d,.1,.5,F.kind);this.drop[i]=.12;continue;}
      this.drop[i]+=(Math.min(x,.13)-this.drop[i])*ease(dt,30);const n=this.nrm?.[i]||[0,1,0],r=[r0[0]-up[0]*m.R,r0[1]-up[1]*m.R,r0[2]-up[2]*m.R],u=this.velAt(r),vn=dot(u,n);let N=.25*OMEGA*OMEGA*(x+SAG)-2.4*vn+(x>.13?230*(x-.13):0);N=clamp(N,0,40);n4++;
      if(vn<-7.5&&x>.05)this.slam(i,-vn);this.push(n.map(a=>a*N*dt),r);
      // tyre: along and across the wheel, together no more than the grip allows
      const st=h[2]<0?this.steer:0,s0=Math.sin(st),c0=Math.cos(st);let f=mul(R,[-s0,0,-c0]);const fn=dot(f,n);f=norm(f.map((a,k)=>a-fn*n[k]));const s=cross(n,f),a=dot(u,f),b=dot(u,s),rear=h[2]>0,mu=(road?1.55:cls===10?.85:1.0)*(c.hand&&rear&&sp>3?.42:1)*(this.camber[i]?.7:1);
      let q=hold||c.hand&&rear?-clamp(a*.25/dt,-1,1)*Math.min(Math.abs(a*.25/dt),((hold||0)+(c.hand&&rear?13:0))*.25):fx*.25;let t=-b*.25*Math.min(28,.45/dt);const lim=mu*N,l=Math.hypot(q,t);if(l>lim){q*=lim/l;t*=lim/l;}
      if(l>lim*1.25&&sp>6&&Math.random()<dt*14)F.look.emit(0,hx,g+.1,hz,rnd(-.6,.6),rnd(.2,.8),rnd(-.6,.6),{size:.25,grow:1.1,life:rnd(.7,1.5),color:road?[.62,.62,.64]:[.45,.36,.25],alpha:road?.35:.5,drag:1.5});
      const lift=.62*(m.R+COM-m.R),J=f.map((o,k)=>(o*q+s[k]*t)*dt);this.push(J,r.map((o,k)=>o+up[k]*lift));}
    this.contacts=n4;vf=this.speed;
    if(n4>1){const want=clamp(vf*Math.tan(this.steer)/L,-grip/Math.max(sp,1),grip/Math.max(sp,1)),have=dot(w,up),k=(want-have)*ease(dt,c.hand&&sp>3?1.5:9);for(let i=0;i<3;i++){w[i]+=up[i]*k;w[i]-=(w[i]-up[i]*dot(w,up))*ease(dt,.8);}const d=Math.exp(-dt*(.0009*sp*sp/Math.max(sp,1)));v[0]*=d;v[2]*=d;}
    else if(this.ctl){// in the air or on the roof the keys rock the car about
      const right=[R[0],R[3],R[6]],fw=[-R[2],-R[5],-R[8]],a=n4||this.touch>0&&R[4]>.4?0:R[4]<.4&&this.touch>0?7:Math.hypot(...w)<1.4?1.1:0;for(let i=0;i<3;i++)w[i]+=(right[i]*(c.back-c.go)*a*.8-fw[i]*c.lr*a)*dt;}
    // the shell against ground, houses and roofs of other cars
    if(this.touch>0)this.touch-=dt;for(const l of this.pts){const r=mul(R,l),x=p[0]+r[0],y=p[1]+r[1],z=p[2]+r[2],h=F.height(x,z,y),d=h-y;if(d<=0)continue;const kind=F.kind,q=F.wall(x,z,y,v,d);this.contact([x,y,z],q.n,q.d,kind==='ground'?.12:.18,kind==='ground'?(R[4]>.6?.16:.42):.32,kind);}
    if(R[4]>.2)for(const t of F.trunks(p[0],p[2])){const dx=t[0]-p[0],dz=t[2]-p[2];if(dx*dx+dz*dz>9||t[1]+t[3]*.7<p[1])continue;const lx=dx*R[0]+dz*R[6],lz=dx*R[2]+dz*R[8],rr=t[4],a=m.half+rr-Math.abs(lx),b0=lz-(m.front-rr),b1=m.rear+rr-lz;if(a<=0||b0<=0||b1<=0)continue;
        const b=Math.min(b0,b1);let n,P,d;if(a<b){const s=lx>0?-1:1;n=[R[0]*s,0,R[6]*s];d=a;P=[-s*m.half,.55,lz];}else{const s=b0<b1?1:-1;n=[R[2]*s,0,R[8]*s];d=b;P=[clamp(lx,-m.half,m.half),.55,b0<b1?m.front:m.rear];}this.contact(this.world(P),norm(n),d,.1,.3,'tree');if(b<a&&this.hits.length)this.hits[this.hits.length-1].narrow=true;}
    // sea and pools
    const lev=F.level;F.height(p[0],p[2],p[1]);if(F.sea){const s=clamp((F.level-(p[1]-.45))/1.1,0,1);if(s>0){if(this.wet<=0){const k=Math.hypot(...v);if(k>4)F.splash(p[0],F.level,p[2],k);if(v[1]<-9)this.hits.push({P:this.world([0,.3,m.front*.6]),n:[0,1,0],dv:-v[1]*.35,slide:0,note:'water'});}this.wet=s;if(s>.55)this.drown=Math.min(4,this.drown+dt*.35);const d=Math.exp(-dt*1.5*s);for(let i=0;i<3;i++){v[i]*=d;w[i]*=Math.exp(-dt*2*s);}v[1]+=9.81*1.35*s*Math.max(.32,1-this.drown*.45)*dt;const a=cross(up,[0,1,0]);for(let i=0;i<3;i++)w[i]+=a[i]*2.5*s*dt;}else this.wet=0;}else this.wet=0;
    const d=Math.exp(-dt*.12);for(let i=0;i<3;i++){w[i]=clamp(w[i]*d,-9,9);p[i]+=v[i]*dt;}this.q=spin(this.q,w,dt);this.R=matOf(this.q);
    if(p[0]!==p[0]||p[1]<-60){this.p=[p[0]||0,Math.max(0,F.w.groundAt(p[0]||0,p[2]||0))+1,p[2]||0];this.v=[0,0,0];this.w=[0,0,0];}
    p[0]=clamp(p[0],-F.w.limit,F.w.limit);p[2]=clamp(p[2],-F.w.limit,F.w.limit);
    const calm=Math.hypot(...v)<.12&&Math.hypot(...w)<.12&&!this.ctl;this.still=calm?this.still+dt:0;if(this.still>.8&&!F.fires(this)){this.awake=false;this.v=[0,0,0];this.w=[0,0,0];}}
  // normals of the road under the wheels, once per picture
  feel(){const F=this.F,R=this.R;this.nrm=this.m.hubs.map(h=>{const r=mul(R,[h[0],h[1]-COM,h[2]]);return F.normal(this.p[0]+r[0],this.p[2]+r[2],this.p[1]+r[1]-this.m.R*.5);});}
  // ---- damage
  slam(i,v){this.slamT??=[0,0,0,0];const n=performance.now();if(n-this.slamT[i]<250)return;this.slamT[i]=n;this.F.noise(clamp(v/22,.15,1),this);this.hurt('w'+i,(v-5)*1.6,23,()=>this.wheelOff(i),()=>{this.camber[i]=.14*(i&1?-1:1);this.pull+=(i&1?-1:1)*.35;});if(v>13)this.engine-=(v-13)*1.5;}
  hurt(key,d,max,off,half){if(d<=0)return;const a=this.hp[key]??max,b=this.hp[key]=a-d;if(b<=0&&a>0)off?.();else if(b<max*.5&&a>=max*.5)half?.();}
  has(p){return !((this.gone>>p)&1)&&this.m.parts[p]>0;}
  settle(dt){// all contacts of this picture together make the blow
    const H=this.hits;if(!H.length)return;let best=null;for(const h of H){h.sum=0;for(const o of H)if(dot(h.n,o.n)>.75)h.sum+=o.dv;if(!best||h.sum>best.sum)best=h;}const near=H.filter(h=>dot(h.n,best.n)>.75),P=[0,0,0];let W=0,slide=0;for(const h of near){W+=h.dv;slide=Math.max(slide,h.slide);for(let i=0;i<3;i++)P[i]+=h.P[i]*h.dv;}for(let i=0;i<3;i++)P[i]/=W||1;this.hits=[];const dv=best.sum;
    if(slide>4&&best.note!=='water'&&W>.02){this.sparkT-=dt;if(this.sparkT<0){this.sparkT=.03;for(let i=0;i<3;i++)this.F.look.emit(1,...P,this.v[0]*.5+rnd(-2,2),rnd(.5,3),this.v[2]*.5+rnd(-2,2),{size:rnd(.012,.03),life:rnd(.2,.6),color:[1,.55,.16].map(x=>x*3),gravity:9});}if((this.scr-=dt)<0){this.scr=.35;this.F.noise(.18,this,true);}}
    if(dv>1.4)this.blow(P,best.n,dv,best.note,best.narrow);}
  // P: where, n: direction of the push on the car, dv: change of speed in m/s
  blow(P,n,dv,note,narrow){const m=this.m,F=this.F,l=this.local(P),d=tmul(this.R,n),k=dv-1.4;F.noise(clamp(dv/14,.12,1),this);this.F.crash?.(this,dv,note);
    l[0]=clamp(l[0],-m.half,m.half);l[2]=clamp(l[2],m.front,m.rear);
    // sheet metal: a dent as deep as the blow was hard, near ones grow together
    if(dv>2&&note!=='water'){const deep=clamp((dv-1.6)*(narrow?.042:.030),.02,.52),rad=clamp((narrow?.5:.62)+dv*.035,.5,1.35);let o=this.dents.find(q=>Math.hypot(q.p[0]-l[0],q.p[1]-l[1],q.p[2]-l[2])<.45);if(!o){if(this.dents.length>=DENTS){this.dents.sort((a,b)=>Math.hypot(...b.v)-Math.hypot(...a.v));this.dents.pop();}o={p:[l[0],clamp(l[1],.3,m.roof[0]),l[2]],r:rad,v:[0,0,0]};this.dents.push(o);}
      o.r=Math.max(o.r,rad);for(let i=0;i<3;i++)o.v[i]+=d[i]*deep;const q=Math.hypot(...o.v),lim=l[1]>1.15?.30:Math.abs(d[2])>.7?.62:.34;if(q>lim)o.v=o.v.map(x=>x*lim/q);}
    // what sits near the blow takes it
    for(let p=1;p<=20;p++){if(!this.has(p)||!m.box[p])continue;const[a,b]=m.box[p],q=[0,1,2].map(i=>Math.max(a[i]-l[i],0,l[i]-b[i])),r=Math.hypot(...q),reach=.35+dv*.03;if(r>reach)continue;const f=k*(1-.6*r/reach);
      if(p>=11&&p<=16)this.hurt(p,f*1.2,p===11?11:5.5,()=>this.shatter(p),()=>{this.crack|=1<<p;});
      else if(p>=17)this.hurt(p,f*1.4,5,()=>this.shatter(p));
      else if(p===9||p===10)this.hurt(p,f*1.6,4,()=>this.off(p,n,dv));
      else{const hard=[0,8.5,8.5,15,14,11,11,11,11][p],s=p===3||p===4?(Math.abs(d[2])>.6?1:.6):1;this.hurt(p,f*s,hard,()=>this.off(p,n,dv),()=>{if(p>2)this.openT[p-3]=p<5?rnd(.25,.6):rnd(.35,.9);});}}
    for(let i=0;i<4;i++)if(!this.lost[i]){const h=m.hubs[i],r=Math.hypot(h[0]-l[0],(h[1]-l[1])*.7,h[2]-l[2]);if(r<1.0)this.hurt('w'+i,k*(1.1-r),13,()=>this.wheelOff(i,n,dv),()=>{this.camber[i]=.16*(i&1?-1:1);this.pull+=(i&1?-1:1)*.4;});}
    // the engine sits in front and does not like it
    if(note!=='water')this.engine-=k*(l[2]<m.front*.55?(Math.abs(d[2])>.6?3.3:2.2):l[1]>1.1?1.3:.8);if(this.engine<=0&&!this.dead){this.dead=true;if(this.ctl)F.w.say('The engine is dead');}
    if(dv>4)for(let i=0;i<Math.min(16,dv*1.2);i++)F.look.emit(1,...P,this.v[0]*.4+n[0]*3+rnd(-4,4),rnd(1,5),this.v[2]*.4+n[2]*3+rnd(-4,4),{size:rnd(.012,.035),life:rnd(.25,.8),color:[3,1.5,.4],gravity:9.8});
    if(dv>5)for(let i=0;i<5;i++)F.look.emit(0,...P,rnd(-1.5,1.5)+n[0],rnd(.3,1.4),rnd(-1.5,1.5)+n[2],{size:.35,grow:1.6,life:rnd(.6,1.4),color:[.42,.38,.32],alpha:.6,drag:2});}
  shatter(p){this.gone|=1<<p;const[a,b]=this.m.box[p],n=p<17?26:9,c=p<17?[.55,.65,.64]:p<19?[.8,.82,.85]:[.5,.03,.02];for(let i=0;i<n;i++){const P=this.world([rnd(a[0],b[0]),rnd(a[1],b[1]),rnd(a[2],b[2])]);this.F.look.emit(2,...P,this.v[0]*.7+rnd(-2,2),this.v[1]*.5+rnd(0,2.5),this.v[2]*.7+rnd(-2,2),{size:rnd(.012,.035),life:rnd(2,6),color:c,gravity:9.8});}this.F.noise(.4,this,false,true);}
  off(p,n=[0,1,0],dv=4){this.gone|=1<<p;this.F.shed(this,p,n,dv);if(p>=5&&p<=8&&this.has(p+8))this.shatter(p+8);if(p===4&&this.m.hinge[1][0]>1.3&&this.has(12))this.shatter(12);}
  wheelOff(i,n=[0,1,0],dv=6){if(this.lost[i])return;this.lost[i]=1;this.pull+=(i&1?-1:1)*.8;this.F.shed(this,PART.wheel+i,n,dv);if(this.ctl)this.F.w.say('Lost a wheel');}
  fume(dt){const F=this.F,e=this.engine;for(let i=0;i<6;i++)if(this.openT[i]&&this.has(3+i)){const flap=i===0?clamp(this.speed*.03,0,.9):0,t=this.openT[i]+flap+Math.sin(performance.now()*.011+i)*Math.min(.12,Math.abs(this.speed)*.006);this.swing[i]+=((t-this.open[i])*60-this.swing[i]*7)*dt;this.open[i]=clamp(this.open[i]+this.swing[i]*dt,0,1.3);if(this.awake&&Math.abs(this.speed)>(i===0?24:30)&&Math.random()<dt*.5)this.off(3+i,[0,1,0],5);}
    if(e>=70||this.wet>.5)return;this.puffT-=dt;if(this.puffT>0)return;const bad=clamp((70-e)/70,0,1);this.puffT=(F.w.LOW?.16:.06)/(0.4+bad);const m=this.m,P=this.world([rnd(-.4,.4),m.hinge[0][0]-.08,m.hubs[0][2]+rnd(-.25,.35)]),s=e>45?.75:e>20?.33:.055;
    F.look.emit(0,...P,this.v[0]*.55+rnd(-.3,.3),1.2+bad*1.4,this.v[2]*.55+rnd(-.3,.3),{size:.17+.16*bad,grow:.30+.34*bad,life:rnd(1.4,2.4)+bad*2.4,color:[s*1.06,s,s*.95],alpha:.45+.4*bad,drag:.45});
    if(e<=0){this.soot=Math.min(.8,this.soot+.012);this.burn=(this.burn??16)-this.puffT;if(this.burn>0)for(let i=0;i<2;i++){const Q=this.world([rnd(-.45,.45),m.hinge[0][0]-.12,m.hubs[0][2]+rnd(-.35,.4)]);F.look.emit(1,...Q,this.v[0]*.8+rnd(-.2,.2),rnd(1,2.2),this.v[2]*.8+rnd(-.2,.2),{size:rnd(.09,.22),grow:-.12,life:rnd(.25,.5),color:[2.1,.62,.09],alpha:.75});}}}
  // ---- picture
  show(){const u=this.view.u,m=this.view.mesh.matrix,R=this.R,o=mul(R,[0,-COM,0]);m.set(R[0],R[1],R[2],this.p[0]+o[0],R[3],R[4],R[5],this.p[1]+o[1],R[6],R[7],R[8],this.p[2]+o[2],0,0,0,1);this.view.mesh.matrixWorldNeedsUpdate=true;
    for(let i=0;i<4;i++)u.uWheel.value[i].set(i<2?this.steer:0,this.roll[i],clamp(this.drop[i]+0,-.1,.13),this.lost[i]?1:this.camber[i]);u.uTurn.value=this.steer*12;u.lamps.value=this.brake;u.uGone.value=this.gone;u.uCrack.value=this.crack;u.uSoot.value=this.soot;u.uOpen.value.set(this.open);u.roadSpeed.value=this.speed;
    u.uDents.value=this.dents.length;this.dents.forEach((d,i)=>{u.uDent.value[i].set(...d.p,d.r);u.uDentV.value[i].set(...d.v,0);});}
}

export class Cars{
  // w: {T,uniforms,kitGLSL,details,LOW,Q,groundAt,topAt,thing,tiles,trees,cam,limit,say,sound,wind}
  constructor(w){this.w=w;this.look=new CarLook(w);this.list=[];this.bits=[];this.kind='ground';this.sea=false;this.level=0;this.tr=new Map();this.around=[];}
  // the survey gives length and colour of every parked car: pick a model of about that size, in the nearest of its four paints
  async load(bytes,base,data){const M=await this.look.load(bytes,base),d=this.data=data,n=d.length/8|0;this.type=new Uint8Array(n);this.tint=new Uint8Array(n);this.cell=new Map();
    for(let i=0;i<n;i++){const o=i*8,L=d[o+4],h=hash(o),h2=hash(o+3.3);let best=0,bs=-1;M.forEach((m,k)=>{const x=m.len-L,fit=x>.45?0:Math.exp(-Math.pow((x+.15)/(m.len<3?.85:.75),2))+.05;const s=fit*(.35+hash(o*1.7+k*5.13));if(s>bs){bs=s;best=k;}});
      const m=M[best],c=[d[o+7]/65536&255,d[o+7]/256&255,d[o+7]&255].map(v=>Math.pow(v/255,2.2)),t=m.paint.map((p,k)=>{const lp=(p[0]+p[1]+p[2])/3,lc=(c[0]+c[1]+c[2])/3;return Math.abs(Math.sqrt(lp)-Math.sqrt(lc))+.5*Math.hypot(p[0]/lp-c[0]/lc,p[2]/lp-c[2]/lc)*.5+hash(o*2.3+k*7.7)*1.15;});
      this.type[i]=best;this.tint[i]=t.indexOf(Math.min(...t));d[o+3]=Math.atan2(-Math.cos(d[o+3]),-Math.sin(d[o+3]))+(h>.5?Math.PI:0);d[o+4]=m.len;d[o+5]=m.half*2;d[o+6]=m.roof[0];const k=Math.floor(d[o]/32)+','+Math.floor(d[o+1]/32);let a=this.cell.get(k);if(!a)this.cell.set(k,a=[]);a.push(i);}
    return this;}
  build(){this.look.build(this.w.LOW?90:420);}
  parked(x,z,r,f){for(let a=Math.floor((x-r)/32);a<=Math.floor((x+r)/32);a++)for(let b=Math.floor((z-r)/32);b<=Math.floor((z+r)/32);b++)for(const i of this.cell.get(a+','+b)||[]){const o=i*8,q=Math.hypot(this.data[o]-x,this.data[o+1]-z);if(this.data[o+2]>-1e3&&q<r)f(i,q);}}
  // ---- what a point of a car can hit.  sets kind, sea and level
  height(x,z,y){const w=this.w,g=w.groundAt(x,z),t=w.thing;w.tiles.thing(x,z,t);this.sea=false;this.kind='ground';let h=g;if(t.cls===4){this.sea=true;this.level=g;h=g-Math.min(t.shore*.13,7);}else if(t.cls===5){h=g+t.h;if(t.h>.5)this.kind='wall';}else if(t.cls===9&&g+t.h<=y+1.3)h=g+t.h;
    for(const c of this.tops){const dx=x-c.x,dz=z-c.z;if(dx*dx+dz*dz>9||c.y+.9>y+.35)continue;const lx=dx*c.c-dz*c.s,lz=dx*c.s+dz*c.c;if(Math.abs(lx)>c.m.half-.08||lz<c.m.front||lz>c.m.rear)continue;const r=c.m.roof,e=lz>r[1]&&lz<r[2]?r[0]:lz<0?c.m.hinge[0][0]-.08:c.m.hinge[1][0]-.05,k=c.y+Math.min(e,r[0]);if(k>h&&k<y+.35){h=k;this.kind='car';this.topOf=c;}}return h;}
  tops=[];
  cls(x,z){return this.w.tiles.thing(x,z,this.w.thing).cls;}
  normal(x,z,y){const d=.3,a=this.height(x+d,z,y)-this.height(x-d,z,y),b=this.height(x,z+d,y)-this.height(x,z-d,y);return norm([-clamp(a,-1.2,1.2)/(2*d),1,-clamp(b,-1.2,1.2)/(2*d)]);}
  // way out of the ground or a wall for a point that is d deep in it
  wall(x,z,y,v,d=1){if(d<.35){const n=this.slope(x,z,y);return{n,d:d*n[1]};}const free=(r)=>{let a=0,b=0,k=0;for(let i=0;i<12;i++){const s=i*Math.PI/6,cx=Math.cos(s),cz=Math.sin(s);if(this.height(x+cx*r,z+cz*r,y)<y+.02){a+=cx;b+=cz;k++;}}return k?[a,b,k]:null;};const keep=this.kind;for(const r of[.25,.5,1,1.8]){const f=free(r);if(!f)continue;if(f[2]===12)break;const l=Math.hypot(f[0],f[1]);this.kind=keep;if(l<.3)continue;return{n:[f[0]/l,0,f[1]/l],d:r*.6};}
    this.kind=keep;if(d<1.5)return{n:[0,1,0],d};const l=Math.hypot(v[0],v[2]);return l>.5?{n:[-v[0]/l,.2,-v[2]/l],d:.5}:{n:[0,1,0],d:.4};}
  slope(x,z,y){const e=.3,k=this.kind,a=this.height(x+e,z,y)-this.height(x-e,z,y),b=this.height(x,z+e,y)-this.height(x,z-e,y);this.kind=k;return norm([-a/(2*e),1,-b/(2*e)]);}
  trunks(x,z){const i=Math.floor(x/8),j=Math.floor(z/8),k=i+','+j;let L=this.tr.get(k);if(L)return L;L=[];const cx=i*8+4,cz=j*8+4,S=this.w.trees.slots;let ok=false;for(const[a,b]of new Set([[-9,-9],[9,-9],[-9,9],[9,9]])){const u=Math.floor((cx+a+5000)/500),v=Math.floor((cz+b+5000)/500);if(u<0||v<0||u>19||v>19)continue;const s=S[v*20+u];if(!s?.cells)continue;ok=true;
      for(const c of s.cells){const q=c.box;if(cx<q.min.x-12||cx>q.max.x+12||cz<q.min.z-12||cz>q.max.z+12)continue;const d=c.data;for(let o=c.start;o<c.end;o+=12)if(d[o+3]>4&&Math.hypot(d[o]-cx,d[o+2]-cz)<10&&!L.some(t=>t[0]===d[o]&&t[2]===d[o+2]))L.push([d[o],d[o+1],d[o+2],d[o+3],clamp(d[o+3]*.016,.12,.45)]);}}
    if(ok){if(this.tr.size>400)this.tr.clear();this.tr.set(k,L);}return L;}
  fires(c){return c.flip>0;}
  noise(a,c,scrape=false,glass=false){const p=this.w.cam.position,d=Math.hypot(c.p[0]-p.x,c.p[2]-p.z);if(d<150)this.w.sound(a*clamp(1.2-d/120,.05,1),scrape,glass);}
  splash(x,y,z,k){for(let i=0;i<Math.min(60,k*4);i++){const a=rnd(0,6.28),s=rnd(.5,1)*k*.22;this.look.emit(0,x+Math.cos(a)*1.2,y+.1,z+Math.sin(a)*1.8,Math.cos(a)*s,rnd(.3,1)*k*.42,Math.sin(a)*s,{size:rnd(.2,.5),grow:.7,life:rnd(.7,1.7),color:[.8,.86,.9],alpha:.75,gravity:7});}this.w.sound(.5);}
  // ---- parts lying about
  shed(c,p,n,dv){const m=c.m,b=m.box[p],mid=p>=PART.wheel?m.hubs[p-PART.wheel]:b[0].map((v,i)=>(v+b[1][i])/2),h=b[0].map((v,i)=>(b[1][i]-v)/2),P=c.world(mid);if(this.bits.length>=(this.w.LOW?10:26))this.look.drop(this.bits.shift().view);const r=[P[0]-c.p[0],P[1]-c.p[1],P[2]-c.p[2]],v=c.velAt(r),out=norm(r),q=c.view||null;const view=this.look.view(m,c.color,p,q?q.u:null);if(!q)view.u.uDents.value=0;
    this.bits.push({view,wheel:p>=PART.wheel,mid:p>=PART.wheel?[0,0,0]:mid,h,p:P,v:[v[0]*.75+n[0]*dv*.25+out[0]*rnd(1,3),v[1]*.5+rnd(1.5,3.5)+dv*.12,v[2]*.75+n[2]*dv*.25+out[2]*rnd(1,3)],w:[rnd(-5,5),rnd(-4,4),rnd(-5,5)],q:c.q.slice(),t:0});}
  stepBits(dt){const cp=this.w.cam.position;for(let i=this.bits.length-1;i>=0;i--){const b=this.bits[i];b.t+=dt;if(!b.rest){let R=matOf(b.q);b.v[1]-=9.81*dt;for(let k=0;k<3;k++)b.p[k]+=b.v[k]*dt;b.q=spin(b.q,b.w,dt);R=matOf(b.q);const hh=b.wheel?Math.abs(R[3])*b.h[0]+Math.sqrt(Math.max(0,1-R[3]*R[3]))*b.h[1]:Math.abs(R[3])*b.h[0]*.8+Math.abs(R[4])*b.h[1]*.8+Math.abs(R[5])*b.h[2]*.8,g=this.height(b.p[0],b.p[2],b.p[1]);
        if(this.kind==='wall'&&g-b.p[1]>.6){for(const k of[0,2]){b.p[k]-=b.v[k]*dt*1.5;b.v[k]*=-.4;}}
        else if(b.p[1]-hh<g){const f=-b.v[1];b.p[1]=g+hh;if(f>1.2)this.noise(clamp(f/30,.03,.3),{p:b.p});b.v[1]=f>1?f*.32:0;const roll=b.wheel&&Math.abs(R[3])<.5,e=Math.exp(-dt*(roll?.5:5));b.v[0]*=e;b.v[2]*=e;
          if(roll){const ax=norm([R[0],0,R[6]]),s=(-b.v[2]*ax[0]+b.v[0]*ax[2]);b.w=[ax[0]*s*3*-1,b.w[1]*.98,ax[2]*s*3*-1].map(x=>clamp(x,-25,25));b.w[0]+=-R[8]*.0;const l=Math.hypot(b.v[0],b.v[2]);if(l<1.5)b.w[2]+=.9;}
          else{const k=b.h.indexOf(Math.min(...b.h)),a=[R[k],R[3+k],R[6+k]],s=a[1]<0?-1:1,t=cross(a.map(x=>x*s),[0,1,0]);const q=Math.exp(-dt*6);for(let j=0;j<3;j++)b.w[j]=b.w[j]*q+t[j]*22*dt;}
          if(Math.hypot(...b.v)<.15&&Math.hypot(...b.w)<.25)b.rest=true;}
        if(this.sea&&b.p[1]<this.level-3)b.t=999;R=matOf(b.q);const o=mul(R,b.mid),m=b.view.mesh.matrix;m.set(R[0],R[1],R[2],b.p[0]-o[0],R[3],R[4],R[5],b.p[1]-o[1],R[6],R[7],R[8],b.p[2]-o[2],0,0,0,1);b.view.mesh.matrixWorldNeedsUpdate=true;}
      const d=Math.hypot(b.p[0]-cp.x,b.p[2]-cp.z);b.view.mesh.visible=d<220;if(b.t>90||b.t>8&&d>260){this.look.drop(b.view);this.bits.splice(i,1);}}}
  // ---- cars among each other: rectangles seen from above
  rect(c){const y=c.yaw,s=Math.sin(y),k=Math.cos(y),m=c.m,o=m.mid;return{x:c.p[0]+s*o,z:c.p[2]+k*o,s,k,a:m.half,b:m.len/2};}
  sat(A,B){const X=[[A.k,-A.s],[A.s,A.k],[B.k,-B.s],[B.s,B.k]],dx=B.x-A.x,dz=B.z-A.z;let best=far,n=null;for(const[u,v]of X){const d=dx*u+dz*v,ra=A.a*Math.abs(u*A.k-v*A.s)+A.b*Math.abs(u*A.s+v*A.k),rb=B.a*Math.abs(u*B.k-v*B.s)+B.b*Math.abs(u*B.s+v*B.k),o=ra+rb-Math.abs(d);if(o<=0)return null;if(o<best){best=o;n=d>0?[u,v]:[-u,-v];}}
    let px=0,pz=0,c=0;for(const[P,Q]of[[A,B],[B,A]])for(const[i,j]of[[-1,-1],[1,-1],[-1,1],[1,1]]){const x=P.x+P.k*P.a*i+P.s*P.b*j,z=P.z-P.s*P.a*i+P.k*P.b*j,ex=x-Q.x,ez=z-Q.z;if(Math.abs(ex*Q.k-ez*Q.s)<=Q.a+.03&&Math.abs(ex*Q.s+ez*Q.k)<=Q.b+.03){px+=x;pz+=z;c++;}}
    if(!c){px=(A.x+B.x)/2;pz=(A.z+B.z)/2;c=1;}return{n,d:best,x:px/c,z:pz/c};}
  meet(A,B){if(Math.abs(A.p[1]-B.p[1])>.95||A.up<.3&&B.up<.3&&0)return;const h=this.sat(this.rect(A),this.rect(B));if(!h)return;const y=(A.p[1]+B.p[1])/2+.05,P=[h.x,y,h.z],n=[-h.n[0],0,-h.n[1]],ra=[P[0]-A.p[0],y-A.p[1],P[2]-A.p[2]],rb=[P[0]-B.p[0],y-B.p[1],P[2]-B.p[2]],ma=A.m.mass,mb=B.m.mass,ua=A.velAt(ra),ub=B.velAt(rb),u=ua.map((a,i)=>a-ub[i]),vn=dot(u,n);
    if(vn<0){const Kn=(C,r,d)=>(1+dot(cross(C.iw(cross(r,d)),r),d))/C.m.mass,j=-1.12*vn/(Kn(A,ra,n)+Kn(B,rb,n));A.push(n.map(x=>x*j/ma),ra);B.push(n.map(x=>-x*j/mb),rb);const t=u.map((a,i)=>a-vn*n[i]);t[1]=0;const l=Math.hypot(...t);if(l>.05){const d=t.map(x=>x/l),f=Math.min(.3*j,l/(Kn(A,ra,d)+Kn(B,rb,d)));A.push(d.map(x=>-x*f/ma),ra);B.push(d.map(x=>x*f/mb),rb);}
      A.hits.push({P,n,dv:j/ma,slide:l,note:'car'});B.hits.push({P,n:n.map(x=>-x),dv:j/mb,slide:l,note:'car'});if(j>.05)B.awake=A.awake=true;}
    const c=Math.min(h.d,.3)*.5,s=ma+mb;for(const i of[0,2]){A.p[i]+=n[i]*c*mb/s;B.p[i]-=n[i]*c*ma/s;}}
  // a parked car becomes a real one
  take(i){const o=i*8,d=this.data,[x,z,y,yaw]=[d[o],d[o+1],d[o+2],d[o+3]];d[o+2]=-1e4;this.dirty=true;const g=this.w.groundAt(x,z);return this.add(this.type[i],this.tint[i],x,Math.abs(g-y)<2?g+.02:y,z,yaw);}
  add(type,color,x,y,z,yaw){const m=this.look.models[type],c=new Car(this,m,color,x,y,z,yaw);const n=this.normal(x,z,y+.3),s=Math.sin(yaw),k=Math.cos(yaw);c.q=quat(yaw,Math.atan(s*n[0]/n[1]+k*n[2]/n[1]),-Math.atan((k*n[0]-s*n[2])/n[1]));c.R=matOf(c.q);c.nearT=0;
    if(this.list.length>=(this.w.LOW?8:18)){let b=-1,bd=30;this.list.forEach((q,i)=>{const e=Math.hypot(q.p[0]-x,q.p[2]-z);if(q!==this.me&&e>bd){bd=e;b=i;}});if(b>=0){const q=this.list.splice(b,1)[0];if(q.view)this.look.drop(q.view);}}this.list.push(c);return c;}
  random(x,y,z,yaw){const n=this.look.models.length;this.last=((this.last??Math.floor(Math.random()*n))+1+Math.floor(Math.random()*(n-1)))%n;return this.add(this.last,Math.floor(Math.random()*4),x,y,z,yaw);}
  // nearest car a walker could get into: {car} or {id}, with name
  nearest(x,y,z,r=1.6){let best=null,bd=r;const gap=(cx,cz,yaw,m)=>{const s=Math.sin(yaw),k=Math.cos(yaw),dx=x-cx,dz=z-cz,lx=dx*k-dz*s,lz=dx*s+dz*k;return Math.hypot(Math.max(0,Math.abs(lx)-m.half),Math.max(0,m.front-lz,lz-m.rear));};
    for(const c of this.list)if(Math.abs(c.p[1]-y)<2.5){const d=gap(c.p[0],c.p[2],c.yaw,c.m);if(d<bd){bd=d;best={car:c,m:c.m};}}this.parked(x,z,5,i=>{const o=i*8,d=this.data,m=this.look.models[this.type[i]];if(Math.abs(d[o+2]-y)>2.5)return;const q=gap(d[o],d[o+1],d[o+3],m);if(q<bd){bd=q;best={id:i,m};}});return best;}
  // is something at x,z a car, for walkers, gliders and the search for a place to start
  solid(x,z,y,r){let hit=false;const T=(cx,cy,cz,yaw,m)=>{if(y>cy+m.roof[0]-.1||y<cy-3)return;const s=Math.sin(yaw),k=Math.cos(yaw),dx=x-cx,dz=z-cz,lx=dx*k-dz*s,lz=dx*s+dz*k;if(Math.abs(lx)<m.half+r&&lz>m.front-r&&lz<m.rear+r)hit=true;};
    this.parked(x,z,4,i=>{const o=i*8,d=this.data;T(d[o],d[o+2],d[o+1],d[o+3],this.look.models[this.type[i]]);});for(const c of this.list)T(c.p[0],c.p[1]-COM,c.p[2],c.yaw,c.m);return hit;}
  // ---- once per picture
  step(dt){const L=this.list.filter(c=>c.awake),n=dt>.034?6:dt>.012?3:2,h=dt/n;if(L.length){for(const c of L){c.near=[];const r=5.5+Math.hypot(c.v[0],c.v[2])*dt;this.parked(c.p[0],c.p[2],r,i=>c.near.push(i));}
      const tops=[],top=(x,y,z,yaw,m,car)=>tops.push({x,y,z,s:Math.sin(yaw),c:Math.cos(yaw),m,car});for(const c of L)for(const i of c.near){const o=i*8,d=this.data;top(d[o],d[o+2],d[o+1],d[o+3],this.look.models[this.type[i]]);}const all=this.list.map(c=>({c,t:{x:c.p[0],y:c.y,z:c.p[2],s:Math.sin(c.yaw),c:Math.cos(c.yaw),m:c.m,car:c}}));
      for(const c of L)c.tops=tops.concat(all.filter(a=>a.c!==c&&a.c.up>.8&&Math.hypot(a.c.p[0]-c.p[0],a.c.p[2]-c.p[2])<9).map(a=>a.t));
      for(const c of L){this.tops=c.tops;c.feel();}
      for(let k=0;k<n;k++){for(const c of L){this.tops=c.tops;c.step(h);}this.tops=[];
        for(const c of L)for(let q=c.near.length-1;q>=0;q--){const i=c.near[q],o=i*8,d=this.data,m=this.look.models[this.type[i]];if(d[o+2]<-1e3||Math.abs(d[o+2]+COM-c.p[1])>.95)continue;const s=Math.sin(d[o+3]),e=Math.cos(d[o+3]);if(this.sat(this.rect(c),{x:d[o]+s*m.mid,z:d[o+1]+e*m.mid,s,k:e,a:m.half,b:m.len/2})){const b=this.take(i);c.near.splice(q,1);b.near=[];b.tops=[];this.meet(c,b);if(!L.includes(b)){L.push(b);b.feel();}}}
        for(let i=0;i<this.list.length;i++)for(let j=i+1;j<this.list.length;j++){const a=this.list[i],b=this.list[j];if((a.awake||b.awake)&&Math.hypot(a.p[0]-b.p[0],a.p[2]-b.p[2])<5.6)this.meet(a,b);}}
      for(const c of L)c.settle(dt);}
    this.tops=[];for(const c of this.list)c.fume(dt);this.stepBits(dt);this.look.stepPuffs(dt,this.w.wind());}
  // which cars are drawn how: a few in full detail, the ones around as light models, the rest by main.js as simple boxes
  stage(boxes){const cp=this.w.cam.position,LOW=this.w.LOW,D=this.data,M=this.look.models,R1=LOW?14:34,N1=LOW?3:10,R2=LOW?75:230;
    if(this.dirty||Math.hypot(cp.x-this.sx,cp.y-this.sy,cp.z-this.sz)>(LOW?3:4)||this.sx===undefined){this.sx=cp.x;this.sy=cp.y;this.sz=cp.z;this.dirty=false;const a=[];this.parked(cp.x,cp.z,R2,(i,d)=>{a.push([Math.hypot(d,cp.y-D[i*8+2]),i]);});a.sort((p,q)=>p[0]-q[0]);
      const full=new Set();this.det??=new Map();const lows=[],lim=this.look.max;let last=R2;for(const[d,i]of a){if(d<R1&&full.size<N1)full.add(i);else if(lows.length<lim)lows.push(i);else{last=d;break;}}this.inner=new Set([...full,...lows]);
      for(const[i,v]of this.det)if(!full.has(i)){this.look.drop(v);this.det.delete(i);}
      const T=i=>{const o=i*8,x=D[o],z=D[o+1],yaw=D[o+3];let t=(this.tilt??=new Map()).get(i);if(!t){const s=Math.sin(yaw),k=Math.cos(yaw),g=(f,r)=>this.w.groundAt(x-s*f+k*r,z-k*f-s*r),a=g(1.3,-.7),b=g(1.3,.7),c=g(-1.3,-.7),e=g(-1.3,.7),y=(a+b+c+e)/4;t=Math.abs(y-D[o+2])<1.5?[clamp(Math.atan((a+b-c-e)/5.2),-.4,.4),clamp(Math.atan((b+e-a-c)/2.8),-.4,.4),y]:[0,0,D[o+2]];if(this.tilt.size>4000)this.tilt.clear();this.tilt.set(i,t);}return t;};
      for(const i of full)if(!this.det.has(i)){const v=this.look.view(M[this.type[i]],this.tint[i]),o=i*8,t=T(i),R=matOf(quat(D[o+3],t[0],t[1]));v.mesh.matrix.set(R[0],R[1],R[2],D[o],R[3],R[4],R[5],t[2],R[6],R[7],R[8],D[o+1],0,0,0,1);v.mesh.matrixWorldNeedsUpdate=true;this.det.set(i,v);}
      const cnt=M.map(()=>0),far_=this.parkShade=[];for(const i of lows){const k=this.type[i],g=M[k].many.geometry,o=i*8,n=cnt[k]++,t=T(i),A=g.attributes;A.iP.array.set([D[o],t[2],D[o+1],D[o+3]],n*4);A.iT.array.set([t[0],t[1]],n*2);A.iC.array.set(M[k].paint[this.tint[i]],n*3);}
      for(const i of this.inner){const o=i*8,m=M[this.type[i]],t=T(i),s=Math.sin(D[o+3]),k=Math.cos(D[o+3]);far_.push([D[o]+s*m.mid,t[2],D[o+1]+k*m.mid,D[o+3],t[0],t[1],m.half,m.len/2,m.roof[0]-.1,1]);}
      M.forEach((m,k)=>{const g=m.many.geometry;g.instanceCount=cnt[k];m.many.visible=cnt[k]>0;for(const a of['iP','iT','iC']){const q=g.attributes[a];q.clearUpdateRanges();q.addUpdateRange(0,cnt[k]*q.itemSize);q.needsUpdate=true;}});boxes(this.inner);}
    const ball=this.ball??=new this.w.T.Sphere(new this.w.T.Vector3(),2.9),see_=(v,e=v.mesh.matrix.elements)=>{ball.center.set(e[12],e[13]+.7,e[14]);v.mesh.visible=this.w.frustum.intersectsSphere(ball);};for(const v of this.det.values())see_(v);
    const S=[...this.parkShade];for(const c of this.list){const d=Math.hypot(c.p[0]-cp.x,c.p[1]-cp.y,c.p[2]-cp.z),see=d<(LOW?160:500);if(see&&!c.view){c.view=this.look.view(c.m,c.color);}else if(!see&&c.view){this.look.drop(c.view);c.view=null;}if(!c.view)continue;if(c.awake||c.stale!==false||c.openT.some(Boolean)){c.show();c.stale=c.awake;}see_(c.view);c.view.u.insideView.value=c===this.me&&this.inside?1:0;
      if(d<120){this.tops=[];const g=this.height(c.p[0],c.p[2],c.p[1]),lift=c.p[1]-COM*Math.max(c.up,0)-g;if(!this.sea&&lift<6&&lift>-1){const a=c.up>.5&&lift<.35,yaw=c.yaw,s=Math.sin(yaw),k=Math.cos(yaw),n=this.normal(c.p[0],c.p[2],c.p[1]),pi=a?Math.asin(clamp(-c.R[5],-1,1)):Math.atan(s*n[0]/n[1]+k*n[2]/n[1]),ro=a?Math.atan2(c.R[3],c.R[4]):-Math.atan((k*n[0]-s*n[2])/n[1]),sun=this.w.uniforms.uSun.value,o=Math.max(0,lift)/Math.max(sun.y,.2);S.push([c.p[0]+s*c.m.mid-sun.x*o,g,c.p[2]+k*c.m.mid-sun.z*o,yaw,pi,ro,c.m.half,c.m.len/2,c.m.roof[0]-.1,clamp(1-lift/6,0,1)]);}}}
    const g=this.look.shade.geometry,A=g.attributes,n=Math.min(S.length,this.look.shadeMax);for(let i=0;i<n;i++){const s=S[i];A.iP.array.set([s[0],s[1],s[2],s[3]],i*4);A.iT.array.set([s[4],s[5]],i*2);A.iS.array.set([s[6],s[7],s[8],s[9]],i*4);}g.instanceCount=n;for(const a of['iP','iT','iS']){const q=A[a];q.clearUpdateRanges();q.addUpdateRange(0,n*q.itemSize);q.needsUpdate=true;}}
}

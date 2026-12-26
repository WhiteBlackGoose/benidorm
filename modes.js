// Driving and motor paragliding. The camera never rolls; only the vehicles lean.
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),ease=(dt,k)=>1-Math.exp(-dt*k),wrap=a=>Math.atan2(Math.sin(a),Math.cos(a));
const PAVED=new Set([1,6,7,9]);
export class Modes{
  // w: {tiles, trees, cam, groundAt, topAt, thing, cars, say, sfx, wind(), sunny(), limit}
  constructor(w){this.w=w;this.first=false;this.idle=9;
    this.g={x:0,y:0,z:0,yaw:0,bank:0,v:0,vs:0,thr:0,flare:0,turn:0,bar:0,run:0,prop:0,air:false,lift:0};}
  // what the flight instrument shows
  get flight(){const g=this.g;return{climb:g.air?g.vs:0,air:g.v,ground:Math.hypot(this.vx||0,this.vz||0),bank:g.air?g.bank:0,load:g.air?1/Math.cos(g.bank):1,motor:g.thr,flying:g.air,yaw:g.yaw};}
  // ---- what is solid
  surface(x,z,y){const t=this.w.topAt(x,z);return this.w.thing.cls===9&&t<=y+1.3?t:this.w.groundAt(x,z);}
  trunk(x,z,r){const i=Math.floor((x+5000)/500),j=Math.floor((z+5000)/500);if(i<0||j<0||i>19||j>19)return false;const s=this.w.trees.slots[j*20+i];if(!s?.cells)return false;
    for(const c of s.cells){const b=c.box;if(x<b.min.x||x>b.max.x||z<b.min.z||z>b.max.z)continue;const a=c.data;for(let k=c.start;k<c.end;k+=12)if(a[k+3]>4&&Math.hypot(a[k]-x,a[k+2]-z)<r+clamp(a[k+3]*.016,.12,.45))return true;}return false;}
  parked(x,z,y,r){return this.w.cars.solid(x,z,y,r);}
  blocked(x,z,yaw,y){const s=Math.sin(yaw),c=Math.cos(yaw);if(this.trunk(x-s*1.3,z-c*1.3,.85)||this.trunk(x+s*1.3,z+c*1.3,.85))return 'tree';
    for(const f of[-2.15,-1.1,0,1.1,2.15])for(const r of[-.86,.86]){const px=x-s*f+c*r,pz=z-c*f-s*r,t=this.w.topAt(px,pz),k=this.w.thing.cls;
      if(k===5&&t>y+.7&&t-this.w.groundAt(px,pz)>.7)return 'wall';if(k===4)return 'water';if(this.parked(px,pz,y,.02))return 'car';if(Math.abs(this.surface(px,pz,y)-y)>1.5)return 'ledge';}return '';}
  // ---- find a street close to x,z and the direction it runs in
  street(x,z,yaw){let best=null;for(let r=0;r<1400&&!best;r+=r<20?2:r<160?4:14)for(let a=0,n=r?Math.ceil(r<160?r*1.2:r*.35):1;a<n;a++){const px=x+Math.cos(a/n*6.283)*r,pz=z+Math.sin(a/n*6.283)*r,t=this.w.tiles.thing(px,pz,{});if(t.cls!==1&&(t.cls!==7||r>60))continue;const y=this.w.groundAt(px,pz);let top=0,ty=0;
      for(let k=0;k<24;k++){const h=k/24*6.283;if(this.blocked(px,pz,h,y))continue;let l=0;for(;l<60;l+=2){const q=this.w.tiles.thing(px-Math.sin(h)*l,pz-Math.cos(h)*l,{});if(!PAVED.has(q.cls)||(l%6===0&&this.blocked(px-Math.sin(h)*l,pz-Math.cos(h)*l,h,this.w.groundAt(px-Math.sin(h)*l,pz-Math.cos(h)*l))))break;}
        const s=l+6*Math.cos(h-yaw);if(l>=(r<140?36:12)&&s>top){top=s;ty=h;}}
      if(top){best={x:px,z:pz,y,yaw:ty};break;}}return best;}
  // no road far and wide: any gentle bit of dry land will do
  meadow(x,z,yaw){const g=(a,b)=>this.w.groundAt(a,b);for(let r=0;r<1000;r+=r<200?6:15)for(let a=0,n=r?Math.ceil(r*.5):1;a<n;a++){const u=x+Math.cos(a/n*6.283)*r,v=z+Math.sin(a/n*6.283)*r,c=this.w.tiles.thing(u,v,{}).cls;if(c===4||c===5||g(u,v)<4)continue;if(Math.hypot(g(u+3,v)-g(u-3,v),g(u,v+3)-g(u,v-3))<3.2&&!this.trunk(u,v,3)&&!this.parked(u,v,g(u,v),3))return{x:u,z:v,y:g(u,v),yaw};}return null;}
  enterCar(yaw,car){const p=this.w.cam.position,C=this.w.cars;if(!car){const s=this.street(p.x,p.z,yaw)||this.meadow(p.x,p.z,yaw);if(!s)return false;car=C.random(s.x,s.y,s.z,s.yaw);}C.me=car;car.awake=true;car.still=0;return true;}
  enterGlider(yaw,vel){const p=this.w.cam.position,f=this.w.topAt(p.x,p.z),g=this.g,air=p.y-f>14;Object.assign(g,{x:p.x,z:p.z,y:air?p.y-1.5:f,yaw,bank:0,v:air?10.8:0,vs:0,thr:air?.33:0,flare:0,turn:0,air,run:0,spiral:0,body:0,bv:0,bp:0,down:0,time:0});return true;}
  // the car itself lives in cars.js
  drive(dt,k){const c=this.w.cars.me;c.control(k);return this.pose();}
  pose(){const c=this.w.cars.me;return{x:c.p[0],y:c.y,z:c.p[2],yaw:c.yaw,pitch:c.up>.3?Math.asin(clamp(-c.R[5],-1,1)):0,car:c,speed:c.speed,firstPerson:this.first&&c.up>.3};}
  glide(dt,k){const g=this.g,w=this.w,lr=clamp((k('KeyD')||k('ArrowRight'))-(k('KeyA')||k('ArrowLeft')),-1,1),up=k('KeyW')||k('ArrowUp'),dn=k('KeyS')||k('ArrowDown');
    const fl=k('Space')?1:0,hold=g.air&&!up&&!dn&&!fl;   // W climbs, S descends, hands off keeps the height in straight flight; turns cost height
    const level=(1.2+1.1*g.bar-g.lift)/4.2,want_=up?.35+.65*up:hold?clamp(level,0,1):0;g.thr+=clamp(want_-g.thr,-1.3*dt,.9*dt);g.down=(g.down||0)+((g.air?dn:0)-(g.down||0))*ease(dt,2);const f0=g.flare;g.flare+=(fl-g.flare)*ease(dt,3.5);g.bar+=((k('ShiftLeft')||k('ShiftRight')?1:0)-g.bar)*ease(dt,1.5);g.turn+=(lr-g.turn)*ease(dt,2.2);
    const[wx,wz]=w.wind(),top=w.topAt(g.x,g.z),cl=w.thing.cls,floor=cl===5||cl===9?(g.y>=top-1.2?top:w.groundAt(g.x,g.z)):top;let vx,vz;
    if(g.air){const va=(10.8+4.3*g.bar-4*g.flare)/Math.sqrt(Math.cos(g.bank));g.v+=(va-g.v)*ease(dt,.9);// keep the turn held and it winds up into a spiral
      g.spiral=clamp((g.spiral||0)+(Math.abs(lr)>.85?dt/3.5:-dt*1.2),0,1);g.bank+=(g.turn*(.6+.5*g.spiral)-g.bank)*ease(dt,1.7);g.yaw-=9.81*Math.tan(g.bank)/Math.max(g.v,6)*dt;
      // lift: wind pushed up by slopes, and weak thermals over sunny ground
      const D=25,agl=Math.max(0,g.y-floor),sx=(w.groundAt(g.x+D,g.z)-w.groundAt(g.x-D,g.z))/(2*D),sz=(w.groundAt(g.x,g.z+D)-w.groundAt(g.x,g.z-D))/(2*D),th=Math.sin(g.x*.0071+1.3)*Math.sin(g.z*.0083+.4)+.5*Math.sin(g.x*.019+g.z*.013);
      const lift=clamp((wx*sx+wz*sz)*1.3,-1.5,3)*Math.exp(-agl/140)+Math.max(0,th-.35)*1.5*w.sunny()*Math.min(1,agl/60);g.lift+=(lift-g.lift)*ease(dt,.8);
      const vs=-1.2-1.1*g.bar-.35*g.flare-2.6*(1/Math.cos(g.bank)**1.5-1)+4.2*g.thr+g.lift-g.down*1.9*clamp((agl-6)/25,0,1)+(g.flare-f0)/Math.max(dt,.004)*1.1;g.vs+=((hold?Math.min(vs,0):vs)-g.vs)*ease(dt,1.6);
      vx=-Math.sin(g.yaw)*g.v+wx;vz=-Math.cos(g.yaw)*g.v+wz;const nx=g.x+vx*dt,nz=g.z+vz*dt,t=w.topAt(nx,nz);
      if(w.thing.cls===5&&t>g.y+1.2){if(g.v>3){w.sfx('bump',.6);w.say('Too close to a building');}g.v=2.5;g.yaw+=dt*1.6;}else{g.x=nx;g.z=nz;}
      g.y+=g.vs*dt;if(g.y<=floor&&g.vs<=0){w.say(g.vs<-3.2?'Hard landing':cl===4?'Splash down':'Landed');if(g.vs<-3.2)w.sfx('bump',.7);g.y=floor;g.air=false;g.v=Math.min(g.v,6);g.thr=Math.min(g.thr,.0);g.vs=0;}
      if(g.y>4500){g.y=4500;g.vs=0;}}
    else{g.bank*=1-ease(dt,4);const want=g.thr>.2?7.6*g.thr:0;g.v+=clamp(want-g.v,-4*dt,2.9*dt);g.yaw-=g.turn*dt*1.1;vx=-Math.sin(g.yaw)*g.v;vz=-Math.cos(g.yaw)*g.v;const nx=g.x+vx*dt,nz=g.z+vz*dt,t=w.topAt(nx,nz);
      if((w.thing.cls===5&&t>g.y+.6)||this.parked(nx,nz,g.y,.3)||this.trunk(nx,nz,.3))g.v=0;else{g.x=nx;g.z=nz;}
      const s=w.topAt(g.x,g.z),y=(w.thing.cls===5||w.thing.cls===9)&&s>g.y+.6?w.groundAt(g.x,g.z):s;if(y<g.y-1.5){g.air=true;g.vs=0;g.v=Math.max(g.v,6);}else g.y+=(y-g.y)*ease(dt,14);
      g.run+=g.v*dt*2.6;if(g.v>6.2&&g.thr>.6){g.air=true;g.vs=1.2;g.v=9;w.say('Airborne');}}
    g.x=clamp(g.x,-w.limit,w.limit);g.z=clamp(g.z,-w.limit,w.limit);// the pilot swings after the wing, with a little overshoot
    for(let i=0;i<2;i++){g.bv=(g.bv||0)+((g.bank-(g.body||0))*20-(g.bv||0)*4.6)*dt/2;g.body=(g.body||0)+g.bv*dt/2;}g.bp=(g.bp||0)+((g.air?(g.thr-.29)*.2-g.flare*.12:0)-(g.bp||0))*ease(dt,2);
    g.prop+=dt*(g.thr>.02||g.air?12+110*g.thr:0);this.vx=vx;this.vz=vz;
    return{x:g.x,y:g.y,z:g.z,yaw:g.yaw,bank:g.bank,bodyBank:g.body,bodyPitch:g.bp,pitch:clamp((g.thr-.33)*.16-g.flare*.08,-.1,.14),throttle:g.thr,brakeL:clamp(g.flare+Math.max(0,-g.turn)*.7,0,1),brakeR:clamp(g.flare+Math.max(0,g.turn)*.7,0,1),prop:g.prop,run:g.run,airborne:g.air,firstPerson:this.first};}
  // chase camera: follows the heading, the mouse looks around, walls push it in
  camera(dt,s,o,look){const cam=this.w.cam,car=o.car;look.yawT+=wrap(s.yaw-(this.py??s.yaw));this.py=s.yaw;this.idle+=dt;if(look.moved){this.idle=0;look.moved=false;}
    if(this.idle>1.6){const m=ease(dt,(Math.abs(o.v)>1?1.7:.0));look.yawT+=wrap(s.yaw-look.yawT)*m;look.pitchT+=((this.first?-.03:car?-.13:-.10)-look.pitchT)*m;}
    look.yaw+=wrap(look.yawT-look.yaw)*ease(dt,this.first?20:9);look.pitch+=(look.pitchT-look.pitch)*ease(dt,12);const Y=look.yaw,P=look.pitch,p=cam.position;
    if(car&&this.first&&s.firstPerson){const q=s.car.world(o.eye);p.set(...q);cam.rotation.set(clamp(P+s.pitch,-1.5,1.5),Y,0);this.shake(dt,.4);return;}
    if(this.first&&!car){let e=o.eye;if(s.bodyBank){const h=e[1]-o.pivot;e=[e[0]+h*Math.sin(s.bodyBank),o.pivot+h*Math.cos(s.bodyBank),e[2]];}const sy=Math.sin(s.yaw),cy=Math.cos(s.yaw),a=s.pitch,y=e[1]*Math.cos(a)-e[2]*Math.sin(a),z=e[2]*Math.cos(a)+e[1]*Math.sin(a);p.set(s.x+cy*e[0]+sy*z,s.y+y,s.z-sy*e[0]+cy*z);cam.rotation.set(clamp(P,-1.5,1.5),Y,0);return;}
    const h=car?1.35:3.6,L=(car?6.4:12.5)*clamp(1.15/cam.aspect,1,car?1.35:1.9),dx=Math.sin(Y)*Math.cos(P),dy=-Math.sin(P),dz=Math.cos(Y)*Math.cos(P);let l=1.2;
    for(;l<L;l+=.4){const x=s.x+dx*l,y=s.y+h+dy*l,z=s.z+dz*l,t=this.w.topAt(x,z);if(this.w.thing.cls===5&&t>y-.1)break;}l=Math.min(L,Math.max(1.6,l-.5));this.len=(this.len??L)+(l-(this.len??L))*ease(dt,l<this.len?14:3);
    p.set(s.x+dx*this.len,s.y+h+dy*this.len,s.z+dz*this.len);p.y=Math.max(p.y,this.w.groundAt(p.x,p.z)+.45);cam.rotation.set(P,Y,0);if(car)this.shake(dt,1);}
  // a knock moves the camera, it never tilts
  shake(dt,k){const a=this.jolt||0;if(a<.004||this.calm)return;this.jolt=a*Math.exp(-dt*5);const t=performance.now()*.03,p=this.w.cam.position;p.x+=Math.sin(t*1.7)*a*k*.35;p.y+=Math.sin(t*2.3+1)*a*k*.3;p.z+=Math.sin(t*1.3+2)*a*k*.35;}
}

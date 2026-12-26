// Cars: loading the packed models, the paint and glass shader with dents, and the drawing of parked cars in three steps of detail.
// Vertex layout see tools/cars/build.py. Nose along -z, metres, origin on the road under the middle of the car.
export const PART={bumperF:1,bumperR:2,bonnet:3,boot:4,doorFL:5,doorFR:6,doorRL:7,doorRR:8,mirrorL:9,mirrorR:10,glassF:11,glassR:12,glassFL:13,glassFR:14,glassRL:15,glassRR:16,lampFL:17,lampFR:18,lampRL:19,lampRR:20,guts:21,steer:22,wheel:23};
export const DENTS=10;
const vert=/*glsl*/`
attribute vec4 aP,aN,aC;attribute vec2 aU;varying vec3 wp,wn,lp;varying vec2 st;varying float occ,crump;flat varying vec4 surface;flat varying float crack;flat varying vec3 coat;uniform vec3 uCam;
#ifdef MANY
attribute vec4 iP;attribute vec2 iT;attribute vec3 iC;
#else
uniform vec3 uPaint,uHub[4],uSteerC;uniform vec4 uWheel[4],uDent[${DENTS}],uDentV[${DENTS}];uniform float uOpen[6],uTilt,uTurn,insideView;uniform vec3 uHinge[3];uniform int uGone,uCrack,uDents,uOnly;
#endif
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}
void main(){int part=int(aP.w+.5);vec3 p=aP.xyz/8000.,n=aN.xyz;surface=vec4(aC.rgb*aC.rgb,floor(aC.a*255.+.5));occ=max(aN.w,0.);st=aU;crack=0.;crump=0.;lp=p;
#ifdef MANY
  coat=iC;p.yz=rot(iT.x)*p.yz;n.yz=rot(iT.x)*n.yz;p.xy=rot(iT.y)*p.xy;n.xy=rot(iT.y)*n.xy;float c=cos(iP.w),s=sin(iP.w);mat3 Y=mat3(c,0,-s,0,1,0,s,0,c);wp=Y*p+iP.xyz;wn=Y*n;vec2 r=wp.xz-uCam.xz;gl_Position=projectionMatrix*viewMatrix*vec4(wp.x,wp.y-dot(r,r)/1.47e7,wp.z,1.);
#else
  coat=uPaint;bool gone=false;float k=mod(surface.a,32.);
  if(part>=${PART.wheel}){int i=part-${PART.wheel};vec4 w=uWheel[i];gone=w.w>.5;p.yz=rot(-w.y)*p.yz;n.yz=rot(-w.y)*n.yz;p.xy=rot(w.w)*p.xy;p.xz=rot(-w.x)*p.xz;n.xz=rot(-w.x)*n.xz;p+=uHub[i]+vec3(0.,w.z,0.);}
  else if(part==${PART.steer}){vec3 q=p-uSteerC,m=n;q.yz=rot(uTilt)*q.yz;m.yz=rot(uTilt)*m.yz;q.xy=rot(uTurn)*q.xy;m.xy=rot(uTurn)*m.xy;q.yz=rot(-uTilt)*q.yz;m.yz=rot(-uTilt)*m.yz;p=q+uSteerC;n=m;}
  else{gone=((uGone>>part)&1)==1;crack=float((uCrack>>part)&1);vec3 o=vec3(0.);float soft=k==8.?.45:1.;
    for(int i=0;i<uDents;i++){float d=length((p-uDent[i].xyz)*vec3(1.,1.15,1.))/uDent[i].w;if(d<1.){float w=(1.-d)*(1.-d)*(1.+2.*d);vec3 g=p*11.+float(i)*3.7;float cr=.72+.38*sin(g.x+2.*sin(g.y*1.3))*sin(g.z*1.1+1.7*sin(g.x))+.25*sin(g.y*2.3+g.z*1.9);o+=uDentV[i].xyz*w*cr*soft;}}
    p+=o;crump=length(o)*(k==8.?0.:1.);
    if(part==3){vec2 h=uHinge[0].xy;p.yz-=h;p.yz=rot(uOpen[0])*p.yz;n.yz=rot(uOpen[0])*n.yz;p.yz+=h;}
    if(part==4){vec2 h=uHinge[1].xy;p.yz-=h;p.yz=rot(-uOpen[1])*p.yz;n.yz=rot(-uOpen[1])*n.yz;p.yz+=h;}
    if(part>=5&&part<=8||part>=13&&part<=16){int q=(part>=13?part-13:part-5);float sd=(q&1)==1?1.:-1.;vec2 h=vec2(uHinge[2].z*sd,q<2?uHinge[2].x:uHinge[2].y);float a=uOpen[2+q]*sd;p.xz-=h;p.xz=rot(-a)*p.xz;n.xz=rot(-a)*n.xz;p.xz+=h;}}
  if(uOnly>=0)gone=part!=uOnly;
  wp=(modelMatrix*vec4(p,1.)).xyz;wn=mat3(modelMatrix)*n;gl_Position=projectionMatrix*viewMatrix*vec4(wp,1.);if(insideView>.5&&gl_Position.z<.5*gl_Position.w)gl_Position.z=.5*gl_Position.w+.27*(gl_Position.z-.5*gl_Position.w);
  if(gone)gl_Position=vec4(2.,2.,2.,1.);
#endif
}`;
const frag=/*glsl*/`
varying vec3 wp,wn,lp;varying vec2 st;varying float occ,crump;flat varying vec4 surface;flat varying float crack;flat varying vec3 coat;uniform float lamps,insideView,roadSpeed,uSoot;uniform sampler2D details,tAtlas;
vec3 surroundings(vec3 r,float sun){vec3 d=normalize(vec3(r.x,max(.018,r.y),r.z)),dome=mix(sky(d),airlight(d),.15+.8*uOver),earth=vec3(.11,.099,.084)*(uSunE*sat(uSun.y)*sun+uSkyE)/PI;
  float a=atan(r.x,r.z),h=.035+.105*pow(sat(.5+.5*sin(a*7.+.4*sin(a*23.))),3.),walls=h1(floor(a*7.));h+=.049*walls;float sw=sat(dot(d,uSun));dome+=uSunE*(.055*pow(sw,9.)+.078*pow(sw,42.));
  vec3 z=mix(earth*.35,earth*.96,smoothstep(.02,.18,abs(r.y)));z*=.52+.65*smoothstep(-.24,-.05,-abs(r.y));z=mix(z,earth*(.18+.59*walls),smoothstep(-.032,.04,r.y));z+=earth*.48*exp(-abs(r.y+.095)*45.);return mix(z,dome,smoothstep(h-.016,h+.02,r.y));}
// shattered safety glass: 1 on the edges between splinters
float shards(vec2 p){vec2 i=floor(p),f=p-i;float a=9.,b=9.;for(int y=-1;y<2;y++)for(int x=-1;x<2;x++){vec2 g=vec2(x,y),o=h2(i+g),r=g+o-f;float d=dot(r,r);if(d<a){b=a;a=d;}else b=min(b,d);}return 1.-smoothstep(.02,.09,sqrt(b)-sqrt(a));}
void main(){int k=int(surface.a+.5);bool tx=k>=32;if(tx)k-=32;vec3 V=wp-uCam;float dist=length(V);V/=dist;vec3 N=normalize(wn);
#ifndef MANY
  if(crump>.012){vec3 g=normalize(cross(dFdx(wp),dFdy(wp)));if(dot(g,N)<0.)g=-g;N=normalize(mix(N,g,sat(crump*5.)));}
#endif
  if(dot(N,V)>0.)N=-N;float nv=sat(dot(-V,N)),f=pow(1.-nv,5.),sun=sunAt(wp+uSun*.14)*cloudShadow(wp)*sunK();vec3 a=surface.rgb;float ao=occ,sh=0.;
#ifndef MANY
  if(tx){vec4 t=texture2D(tAtlas,st);t.rgb*=t.rgb*sqrt(max(t.rgb,1e-4));if(k==1){if(t.a>.75)a=coat*min(t.g*1.5,1.);else{a=t.rgb;k=4;}}else a*=t.rgb;}else
#endif
  if(k==1)a=coat*a;
  if(crump>.02&&(k==1||k==4)){float s=texture2D(tNoise,vec2(lp.z*.8+lp.x*.5,lp.y*5.5+lp.x*1.3)).g*.7+texture2D(tNoise,lp.zy*vec2(.55,.8)+lp.x*.4).r*.3+min(crump,.3)*.22;a=mix(a,mix(vec3(.16,.155,.15),a,.25),smoothstep(.60,.66,s));ao*=1.-sat(crump*1.4)*.35;}
  a=mix(a,vec3(.012),uSoot*smoothstep(.35,.75,texture2D(tNoise,lp.zx*.7).r+uSoot*.4-.2)*float(k!=2));
  if(k==2){
#ifdef MANY
    a=vec3(.008,.011,.013);
#else
    if(crack>.5)sh=shards(lp.zy*vec2(15.,17.)+lp.x*13.)*.85+.13*shards(lp.zy*vec2(41.,38.)+lp.x*31.);
    if(ign()>sh&&(insideView>.5||fract(ign()+.48*step(0.,N.z+N.x))<(.31-.25*f)))discard;
#endif
  }
  if(k==16&&fract(ign()*1.7+.3)<.72-.5*f)discard;
  if(k==8){float in_=step(.5,insideView);sun*=mix(.16,.3,in_);ao*=mix(.56,1.,in_);a*=1.+.5*in_;}
  if(k==9||k==10){float groove=1.;if(k==10){vec2 p=vec2(st.x*8.,st.y*66.+abs(st.x-.5)*2.);groove=step(.13,fract(p.x+.065))*step(.15,fract(p.y));}else groove=.79+.21*sin(st.x*50.);a*=mix(.48,1.,groove);ao*=.7;sun*=.68;}
  if(k==19||k==3&&tx)a*=.5;if(k==18){ao*=.75;sun*=.7;}
  if(k==11||k==8&&!tx)a*=.90+.2*h2(floor(st*vec2(260.,175.))).x;
#ifndef MANY
  if(k==12||k==13||k==15){vec3 ink=texture2D(details,st).rgb;a=ink*ink;}
#endif
  vec3 c=a/PI*(uSunE*sun*sat(dot(N,uSun))*mix(.45,1.,ao)+skyLight(N,ao)),R=reflect(V,N);float rs=sat(dot(R,uSun));
  if(k<=6||k==14||k==16||k==17||k==19){vec3 env=surroundings(R,sun)*ao;float F=.046+.954*f;
    if(k==1){c*=(.33+.53*nv+.045*h2(floor(gl_FragCoord.xy)).x)*ao;c*=.81+.48*smoothstep(-.21,.35,N.y);c+=a*uSunE*sun*pow(rs,18.)*.145;c=c*1.25+a*skyLight(N,ao)*.05;float dull=sat(crump*3.);c=mix(c,env,F*(1.-dull))+env*.034*(1.-dull);}
    if(k==2)c=mix(c*.16+env*(.094+.72*f),vec3(.42,.46,.46)*(uSunE*sun*.3+skyLight(N,1.))/PI,sat(sh));
    if(k==3)c=mix(c*.77,env*(.86+.14*f)*max(a*1.8,vec3(.3)),.55);
    if(k==4)c+=env*F*.4;
    if(k==5)c=c*.51+env*F*.73+vec3(.12,.001,.002);
    if(k==6)c=c*.75+env*F*.6+a*(.12+lamps*13.);
    if(k==14)c=c*.22+env*vec3(.45,.68,.78);
    if(k==16)c=c*.2+env*(.15+.8*f);
    if(k==17)c=c*.8+env*(.22+.6*f)*max(a,vec3(.15));
    if(k==19)c=c*.85+env*F*.9;
    c+=uSunE*sun*pow(rs,k==3?320.:k==4||k==19?140.:1250.)*(k==4?.3:k==19?1.:k==3?2.5:7.)*ao*(1.-sat(crump*6.));
  }else if(k!=8&&k!=12)c+=uSunE*sun*pow(rs,42.)*.022*ao;
  if(k==7)c=a*3.4+c*.35;if(k==13||k==15)c=a*2.15;
  if(k==13){vec2 p=vec2(st.x*1024.,(1.-st.y)*1024.)-vec2(st.x<.5?167.:857.,369.);float v=abs(roadSpeed)*3.6,g=2.38+min(4.7,st.x<.5?.38+.012*v:v*.0188);vec2 t=vec2(cos(g),sin(g));c=mix(c,vec3(3.4,.046,.006),1.-smoothstep(2.,4.,length(p-t*clamp(dot(t,p),-9.,109.))));}
  gl_FragColor=vec4(fog(c,wp,V,dist),min(dist,60000.));}`;
// soft shadow and contact darkness on the plane the car stands on
const shadeV=/*glsl*/`attribute vec4 iP,iS;attribute vec2 iT;varying vec2 q;varying vec3 wp;flat varying vec4 dim;flat varying vec2 l;mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}uniform vec3 uSun,uCam;
void main(){dim=iS;float c=cos(iP.w),s=sin(iP.w);mat3 Y=mat3(c,0,-s,0,1,0,s,0,c);vec3 up=vec3(0,1,0);up.yz=rot(iT.x)*up.yz;up.xy=rot(iT.y)*up.xy;up=Y*up;vec3 d=uSun/max(dot(uSun,up),.2);vec3 e=d-up*dot(d,up);vec3 L=transpose(Y)*e;l=L.xz;
  q=vec2(position.x*(iS.x+2.2),position.z*(iS.y+2.2));vec3 p=vec3(q.x,.025,q.y);p.yz=rot(iT.x)*p.yz;p.xy=rot(iT.y)*p.xy;wp=Y*p+iP.xyz;gl_Position=projectionMatrix*viewMatrix*vec4(wp,1.);}`;
const shadeF=/*glsl*/`varying vec2 q;varying vec3 wp;flat varying vec4 dim;flat varying vec2 l;float rounded(vec2 p,vec2 s,float r){vec2 a=abs(p)-s+r;return length(max(a,0.))+min(0.,max(a.x,a.y))-r;}float soft(float d,float w){return 1.-smoothstep(-w,w,d);}
void main(){vec2 p=q;float ct=soft(rounded(p,dim.xy-vec2(.03,.1),.29),.36)*.72,d=100.;for(int i=0;i<4;i++){float t=float(i)/3.;d=min(d,rounded(p+l*(.18+t*.6),dim.xy,.32));d=min(d,rounded(p+l*(.80+t*(dim.z-.8))-vec2(0.,.3),mix(vec2(dim.x*.92,dim.y*.68),vec2(dim.x*.76,dim.y*.42),t),.19));}
  float s=max(ct,soft(d,.11)*.66)*dim.w,k=1.-s*mix(.45,1.,sunAt(wp+vec3(0.,.3,0.))*cloudShadow(wp)*sunK());if(k>.995)discard;gl_FragColor=vec4(vec3(k),1.);}`;
// smoke, dust, spray, sparks, glass: camera facing puffs, solid pixels in a changing pattern (the picture is blended over time anyway)
const puffV=/*glsl*/`attribute vec4 iP,iA;attribute vec3 iC;varying vec2 q;varying vec3 wp;flat varying vec4 A;flat varying vec3 C;void main(){q=position.xy;A=iA;C=iC;vec4 v=viewMatrix*vec4(iP.xyz,1.);float a=iA.z*6.28+iA.y*1.3,c=cos(a),s=sin(a);v.xy+=mat2(c,s,-s,c)*q*iP.w;wp=(inverse(viewMatrix)*v).xyz;gl_Position=projectionMatrix*v;}`;
const puffF=/*glsl*/`varying vec2 q;varying vec3 wp;flat varying vec4 A;flat varying vec3 C;void main(){float r=length(q);if(r>1.)discard;vec3 V=wp-uCam;float d=length(V);V/=d;vec3 c;
  if(A.x<.5){float n=texture2D(tNoise,q*.055+vec2(A.z*7.,A.y*.02+A.z)).r*.6+texture2D(tNoise,q*.15+A.z*3.+A.y*.015).g*.4,t=smoothstep(.0,.3,1.-r)*smoothstep(.44,.60,n+.28*(1.-r)-.05)*A.w;if(ign()>t*smoothstep(.6,5.,d))discard;float s=sunAt(wp)*cloudShadow(wp)*sunK();vec3 N=normalize(vec3(q.x*.6,q.y*.5+.6,.4));c=C/PI*(uSunE*s*(.42+.35*q.y+.35*(n-.5))+mix(uSkyE,vec3(dot(uSkyE,vec3(.3,.55,.15))),.65)*.8);}
  else if(A.x<1.5){if(ign()>A.w*(1.2-r))discard;c=C*uSunE.g;}
  else{if(max(abs(q.x),abs(q.y)*1.7)>.7)discard;c=C*(uSunE*sunAt(wp)*(.12+.35*step(.8,fract(A.z*17.+A.y*6.)))+uSkyE*.4)/PI;}
  gl_FragColor=vec4(fog(c,wp,V,d),min(d,60000.));}`;

const lin=h=>[0,2,4].map(i=>Math.pow(parseInt(h.slice(i,i+2),16)/255,2.2));
const gunzip=async b=>new Uint8Array(await new Response(b.stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
function unpack(T,u,nv,ni){const buf=new ArrayBuffer(nv*20),b=new Uint8Array(buf),p=new Int16Array(nv*4);let o=0;const plane=(at,w,dst,stride,off)=>{for(let c=0;c<w;c++)for(let i=0;i<nv;i++)dst[i*stride+off+c]=u[o++];};
  const pb=new Uint8Array(p.buffer);plane(0,8,pb,8,0);for(let i=4;i<p.length;i++)p[i]+=p[i-4];for(let i=0;i<nv;i++)for(let c=0;c<8;c++)b[i*20+c]=pb[i*8+c];
  plane(0,4,b,20,8);for(let i=1;i<nv;i++)for(let c=8;c<12;c++)b[i*20+c]+=b[i*20-20+c];plane(0,4,b,20,12);plane(0,4,b,20,16);
  const ib=new Uint8Array(ni*4);for(let c=0;c<4;c++)for(let i=0;i<ni;i++)ib[i*4+c]=u[o++];const d=new Int32Array(ib.buffer),ix=nv>65535?new Uint32Array(ni):new Uint16Array(ni);let a=0;for(let i=0;i<ni;i++)ix[i]=a+=d[i];
  const B=(C,n,at,norm)=>new T.InterleavedBufferAttribute(C,n,at,norm),I16=new T.InterleavedBuffer(new Int16Array(buf),10),I8=new T.InterleavedBuffer(new Int8Array(buf),20),U8=new T.InterleavedBuffer(b,20),U16=new T.InterleavedBuffer(new Uint16Array(buf),10);
  return{attr:{aP:B(I16,4,0,false),aN:B(I8,4,8,true),aC:B(U8,4,12,true),aU:B(U16,2,8,true)},index:new T.BufferAttribute(ix,1)};}

export class CarLook{
  // w: {T, uniforms, kitGLSL, details, LOW, groundAt}
  constructor(w){this.w=w;this.group=new w.T.Group();this.free=[];this.pool=[];}
  async load(bytes,base){const{T}=this.w,M=this.models=JSON.parse(await(await bytes(base+'cars.json')).text());
    await Promise.all(M.map(async m=>{const[a,b,c]=await Promise.all([bytes(base+m.id+'.bin').then(gunzip),bytes(base+m.id+'_low.bin').then(gunzip),m.tex?bytes(base+m.id+'.webp').then(x=>createImageBitmap(x,{colorSpaceConversion:'none',premultiplyAlpha:'none'})):null]);
      m.geo=unpack(T,a,m.nv,m.ni);m.low=unpack(T,b,m.lv,m.li);m.start=[];m.parts.reduce((s,n,i)=>(m.start[i]=s,s+n),0);m.paint=m.col.map(lin);m.len=m.rear-m.front;m.mid=(m.rear+m.front)/2;
      if(c){m.map=new T.Texture(c);m.map.flipY=false;m.map.generateMipmaps=true;m.map.minFilter=T.LinearMipmapLinearFilter;m.map.anisotropy=this.w.LOW?2:8;m.map.needsUpdate=true;}}));
    this.blank=new T.DataTexture(new Uint8Array([255,255,255,128]),1,1);this.blank.needsUpdate=true;return M;}
  build(max){const{T,uniforms,kitGLSL}=this.w,inst=(n,k)=>{const a=new T.InstancedBufferAttribute(new Float32Array(n*k),k);a.setUsage(T.DynamicDrawUsage);return a;};
    for(const m of this.models){const g=new T.InstancedBufferGeometry();for(const k in m.low.attr)g.setAttribute(k,m.low.attr[k]);g.setIndex(m.low.index);g.setAttribute('iP',inst(max,4));g.setAttribute('iT',inst(max,2));g.setAttribute('iC',inst(max,3));g.instanceCount=0;
      m.many=new T.Mesh(g,new T.ShaderMaterial({vertexShader:vert,fragmentShader:kitGLSL+frag,defines:{MANY:1},uniforms:{...uniforms,lamps:{value:0},insideView:{value:0},roadSpeed:{value:0},uSoot:{value:0},details:{value:this.w.details},tAtlas:{value:this.blank}},side:T.DoubleSide}));m.many.frustumCulled=false;this.group.add(m.many);}
    this.max=max;const quad=(attrs,pos)=>{const g=new T.InstancedBufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setIndex([0,1,2,2,1,3]);for(const[k,c,n]of attrs)g.setAttribute(k,inst(n,c));g.instanceCount=0;return g;};
    const n=max*3;this.shade=new T.Mesh(quad([['iP',4,n],['iT',2,n],['iS',4,n]],[-1,0,-1,-1,0,1,1,0,-1,1,0,1]),new T.ShaderMaterial({vertexShader:shadeV,fragmentShader:kitGLSL+shadeF,uniforms:{...uniforms},side:T.DoubleSide,blending:T.CustomBlending,blendSrc:T.ZeroFactor,blendDst:T.SrcColorFactor,blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.OneFactor,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-2}));this.shade.renderOrder=89;this.shade.frustumCulled=false;this.shadeMax=n;
    this.puffMax=this.w.LOW?160:560;this.puffs=[];this.puff=new T.Mesh(quad([['iP',4,this.puffMax],['iA',4,this.puffMax],['iC',3,this.puffMax]],[-1,-1,0,1,-1,0,-1,1,0,1,1,0]),new T.ShaderMaterial({vertexShader:puffV,fragmentShader:kitGLSL+puffF,uniforms:{...uniforms},side:T.DoubleSide}));this.puff.frustumCulled=false;this.group.add(this.shade,this.puff);}
  // one mesh for one car, or for a part that came off (only = its number)
  view(m,color,only=-1,from=null){const{T,uniforms,kitGLSL}=this.w;let v=this.free.pop();
    if(!v){const f=n=>Array.from({length:n},()=>new T.Vector4()),mat=new T.ShaderMaterial({vertexShader:vert,fragmentShader:kitGLSL+frag,side:T.DoubleSide,uniforms:{...uniforms,lamps:{value:0},insideView:{value:0},roadSpeed:{value:0},uSoot:{value:0},details:{value:this.w.details},tAtlas:{value:null},uPaint:{value:new T.Vector3()},uHub:{value:[0,1,2,3].map(()=>new T.Vector3())},uSteerC:{value:new T.Vector3()},uWheel:{value:f(4)},uDent:{value:f(DENTS)},uDentV:{value:f(DENTS)},uOpen:{value:new Float32Array(6)},uTilt:{value:0},uTurn:{value:0},uHinge:{value:[0,1,2].map(()=>new T.Vector3())},uGone:{value:0},uCrack:{value:0},uDents:{value:0},uOnly:{value:-1}}});
      v={mesh:new T.Mesh(new T.BufferGeometry(),mat),u:mat.uniforms};v.mesh.frustumCulled=false;v.mesh.matrixAutoUpdate=false;}
    const u=v.u;let g=(m.geos??={})[only];if(!g){g=m.geos[only]=new T.BufferGeometry();for(const k in m.geo.attr)g.setAttribute(k,m.geo.attr[k]);g.setIndex(m.geo.index);if(only>=0)g.setDrawRange(m.start[only],m.parts[only]);}v.mesh.geometry=g;v.m=m;
    u.tAtlas.value=m.map||this.blank;u.uPaint.value.fromArray(m.paint[color]);u.uOnly.value=only;u.uGone.value=u.uCrack.value=u.uDents.value=0;u.uSoot.value=u.lamps.value=u.insideView.value=u.uTurn.value=0;u.uOpen.value.fill(0);u.uTilt.value=m.wheel?.tilt||0;if(m.wheel)u.uSteerC.value.fromArray(m.wheel.c);
    for(let i=0;i<4;i++){u.uWheel.value[i].set(0,0,0,0);u.uHub.value[i].fromArray(only>=0?[0,0,0]:m.hubs[i]);}u.uHinge.value[0].set(m.hinge[0][0],m.hinge[0][1],0);u.uHinge.value[1].set(m.hinge[1][0],m.hinge[1][1],0);u.uHinge.value[2].set(m.hinge[2][0],m.hinge[2][1],m.half);
    if(from){for(let i=0;i<DENTS;i++){u.uDent.value[i].copy(from.uDent.value[i]);u.uDentV.value[i].copy(from.uDentV.value[i]);}u.uDents.value=from.uDents.value;u.uSoot.value=from.uSoot.value;}
    this.group.add(v.mesh);return v;}
  drop(v){this.group.remove(v.mesh);this.free.push(v);}
  // ---- puffs.  kind 0 smoke, 1 glowing, 2 splinter
  emit(kind,x,y,z,vx,vy,vz,o={}){if(this.puffs.length>=this.puffMax)this.puffs.shift();this.puffs.push({kind,x,y,z,vx,vy,vz,s:o.size??.3,grow:o.grow??0,life:o.life??1,t:0,c:o.color??[.6,.6,.6],a:o.alpha??1,g:o.gravity??0,drag:o.drag??0,seed:Math.random()});}
  stepPuffs(dt,wind){const A=this.puff.geometry.attributes,P=A.iP.array,B=A.iA.array,C=A.iC.array,L=this.puffs;let n=0;for(let i=0;i<L.length;i++){const p=L[i];p.t+=dt;if(p.t>p.life)continue;const k=Math.exp(-dt*p.drag),wx=p.kind?0:wind[0]*.5,wz=p.kind?0:wind[1]*.5;p.vx=wx+(p.vx-wx)*k;p.vz=wz+(p.vz-wz)*k;p.vy=p.vy*k-p.g*dt;p.x+=p.vx*dt;p.y+=p.vy*dt;p.z+=p.vz*dt;p.s+=p.grow*dt;
      if(p.kind&&p.vy<0){const g=this.w.groundAt(p.x,p.z)+.03;if(p.y<g){p.y=g;p.vy*=-.3;p.vx*=.5;p.vz*=.5;}}
      L[n]=p;const q=p.t/p.life;P.set([p.x,p.y,p.z,p.s],n*4);B.set([p.kind,p.t,p.seed,p.a*(p.kind===2?1:Math.min(1,q*8)*(1-q))],n*4);C.set(p.c,n*3);n++;}
    L.length=n;const g=this.puff.geometry;g.instanceCount=n;this.puff.visible=n>0;for(const k of['iP','iA','iC']){const a=A[k];a.clearUpdateRanges();a.addUpdateRange(0,n*a.itemSize);a.needsUpdate=true;}}
}

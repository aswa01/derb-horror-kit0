// عالم «الدرب المظلم» ثلاثي الأبعاد: الدرب، والبيت، والجد بالجلابة، والأضواء. كل الأفلام في films/ تستعمله.

import * as T from 'three';import * as BU from 'three/addons/utils/BufferGeometryUtils.js';
const Qs=new URLSearchParams(location.search);const OW=+(Qs.get('w')||1080),OH=+(Qs.get('h')||1920),SS=+(Qs.get('ss')||.667);
await Promise.all(['900 40px C','700 40px C'].map(f=>document.fonts.load(f,'دق')));await document.fonts.load('900 40px CL','19');
const W=Math.round(OW*SS),H=Math.round(OH*SS),r=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setSize(W,H,false);r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=1.25;
const S=new T.Scene();S.background=new T.Color('#060b12');S.fog=new T.FogExp2('#0a131c',.075);const cam=new T.PerspectiveCamera(50,W/H,.03,80);
let sd=7;const R=()=>(sd=(sd*16807)%2147483647)/2147483647,V=(x,y,z)=>new T.Vector3(x,y,z),cl=x=>Math.max(0,Math.min(1,x)),e=x=>{x=cl(x);return x*x*(3-2*x)},L=(a,b,k)=>a+(b-a)*k,ph=(t,a,b)=>cl((t-a)/(b-a));
// ---- textures
function noise(n,oct,seed){const g=[];let s=seed;const rr=()=>(s=(s*16807)%2147483647)/2147483647;const out=new Float32Array(n*n);let amp=1,tot=0,f=4;for(let o=0;o<oct;o++){const q=new Float32Array(f*f).map(rr);for(let y=0;y<n;y++)for(let x=0;x<n;x++){const u=x/n*f,v=y/n*f,i=u|0,j=v|0,a=u-i,b=v-j,A=a*a*(3-2*a),B=b*b*(3-2*b),i1=(i+1)%f,j1=(j+1)%f;out[y*n+x]+=amp*L(L(q[j*f+i],q[j*f+i1],A),L(q[j1*f+i],q[j1*f+i1],A),B)}tot+=amp;amp*=.55;f*=2}return out.map(v=>v/tot)}
function tex(n,fn,srgb=true,rep=[1,1]){const c=document.createElement('canvas');c.width=c.height=n;const x=c.getContext('2d'),d=x.createImageData(n,n);for(let y=0;y<n;y++)for(let i=0;i<n;i++){const v=fn(i,y),k=(y*n+i)*4;d.data[k]=v[0];d.data[k+1]=v[1];d.data[k+2]=v[2];d.data[k+3]=255}x.putImageData(d,0,0);const t=new T.CanvasTexture(c);t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(...rep);if(srgb)t.colorSpace=T.SRGBColorSpace;t.anisotropy=4;return t}
const N=512,n1=noise(N,7,11),n2=noise(N,5,77);
const mix=(a,b,k)=>a.map((v,i)=>L(v,b[i],k));
const plC=tex(N,(x,y)=>{const a=n1[y*N+x],b=n2[y*N+x];return mix(mix([176,132,98],[112,78,58],cl((a-.35)*2.4)),[74,58,50],cl((b-.6)*6))});
const plB=tex(N,(x,y)=>{const a=n1[y*N+x],b=n2[y*N+x],v=255*cl(a-.35*cl((b-.6)*9));return[v,v,v]},false);
// cobbles
const pts=[];const G=9;for(let j=0;j<G;j++)for(let i=0;i<G;i++)pts.push([(i+.5+(j%2?.25:-.25)+(R()-.5)*.35),(j+.5+(R()-.5)*.35),R()]);
const cob=new Float32Array(N*N),cobt=new Float32Array(N*N);for(let y=0;y<N;y++)for(let x=0;x<N;x++){const u=x/N*G,v=y/N*G;let a=9,b=9,c=0;for(const p of pts)for(const ox of[-G,0,G]){if(Math.abs(p[0]+ox-u)>2)continue;for(const oy of[-G,0,G]){if(Math.abs(p[1]+oy-v)>2)continue;const d=Math.hypot(p[0]+ox-u,p[1]+oy-v);if(d<a){b=a;a=d;c=p[2]}else if(d<b)b=d}}cob[y*N+x]=cl((b-a)*3.2);cobt[y*N+x]=c}
const fC=tex(N,(x,y)=>{const k=y*N+x;return mix([20,20,22],mix([92,86,82],[58,60,68],cobt[k]).map(v=>v*(.6+.7*n1[k])),cob[k])},true,[1.6,10]),fB=tex(N,(x,y)=>{const k=y*N+x,v=255*(Math.sqrt(cob[k])*.85+.15*n1[k]);return[v,v,v]},false,[1.6,10]),fR=tex(N,(x,y)=>{const k=y*N+x,v=255*(cob[k]<.3?.18:.34+.4*n2[k]);return[v,v,v]},false,[1.6,10]);
const wd=(A,B)=>tex(N,(x,y)=>{const pl=(x/N*5)%1,gr=n1[((y>>3)%N)*N+((x*3)%N)],k=(pl<.03||pl>.97)?.15:1;return mix(A,B,gr).map(v=>v*k*(.75+.4*n2[y*N+x]))});
const woodC=wd([44,84,92],[24,48,58]),wood2=wd([112,70,42],[58,34,22]),woodB=tex(N,(x,y)=>{const pl=(x/N*5)%1,v=(pl<.04||pl>.96)?0:140+110*n1[((y>>3)%N)*N+((x*3)%N)];return[v,v,v]},false);
const zel=tex(256,(x,y)=>{const u=(x%64)/32-1,v=(y%64)/32-1,s=Math.min(Math.max(Math.abs(u),Math.abs(v)),(Math.abs(u)+Math.abs(v))*.72);const c=s<.32?[212,170,74]:s<.38?[235,230,215]:s<.72?[22,92,104]:s<.78?[235,230,215]:[120,44,34];return c});
const M=(o)=>new T.MeshStandardMaterial(o);
const wallM=(ru,rv)=>{const a=plC.clone(),b=plB.clone();a.repeat.set(ru,rv);b.repeat.set(ru,rv);return M({map:a,bumpMap:b,bumpScale:6,roughness:.95})};
const doorM=M({map:woodC,bumpMap:woodB,bumpScale:3,roughness:.7}),iron=M({color:'#3b3430',metalness:.8,roughness:.45}),brass=M({color:'#a97c35',metalness:.9,roughness:.35}),zelM=M({map:zel,roughness:.35}),woodM=M({map:wood2,bumpMap:woodB,bumpScale:2,roughness:.75});
const add=(g,geo,m,x=0,y=0,z=0,cs=1,rs=1)=>{const o=new T.Mesh(geo,m);o.position.set(x,y,z);o.castShadow=!!cs;o.receiveShadow=!!rs;g.add(o);return o};
const Bx=(a,b,c)=>new T.BoxGeometry(a,b,c);
function arch(w,h,ro){const s=new T.Shape(),rr=w*.56,cy=h-rr,a0=-Math.acos(w/2/rr);s.moveTo(-w/2,0);s.lineTo(w/2,0);s.lineTo(w/2,cy+Math.sin(a0)*rr);s.absarc(0,cy,rr,a0,Math.PI-a0,false);s.lineTo(-w/2,0);return s}
function mkDoor(){const g=new T.Group();const leaf=new T.Group();g.add(leaf);const w=1.1,h=2.25;
 const s=new T.ShapeGeometry(arch(w,h),32);{const p=s.attributes.position,u=s.attributes.uv;for(let i=0;i<p.count;i++)u.setXY(i,p.getX(i)/w+.5,p.getY(i)/h)}
 leaf.position.x=-w/2;const eg=new T.ExtrudeGeometry(arch(w,h),{depth:.06,bevelEnabled:false,curveSegments:32});{const p=eg.attributes.position,u=eg.attributes.uv;for(let i=0;i<p.count;i++)u.setXY(i,p.getX(i)/w+.5,p.getY(i)/h)}
 add(leaf,eg,doorM,w/2,0,0);
 const st=new T.InstancedMesh(new T.SphereGeometry(.018,10,8),brass,60);let k=0;const mt=new T.Matrix4();for(const y of[.25,.62,1.02,1.42,1.8])for(let i=0;i<9;i++){mt.makeTranslation(.1+i*.1125,y,.065);st.setMatrixAt(k++,mt)}st.count=k;leaf.add(st);
 for(const y of[.25,1.02,1.8])add(leaf,Bx(1.02,.07,.012),iron,w/2,y,.064);
 const kn=new T.Group();kn.position.set(w*.5,1.27,.07);leaf.add(kn);add(kn,new T.CylinderGeometry(.05,.06,.02,24).rotateX(Math.PI/2),brass);add(kn,new T.TorusGeometry(.055,.011,12,32),brass,0,-.055,.022);
 const hd=new T.Group();hd.position.set(w*.88,1.05,.075);leaf.add(hd);add(hd,new T.CylinderGeometry(.035,.035,.02,20).rotateX(Math.PI/2),brass);add(hd,Bx(.13,.022,.02),brass,-.05,0,.035);g.hd=hd;g.kn=kn;g.leaf=leaf;return g}
function surround(tile){const o=arch(1.75,2.72),hl=arch(1.1,2.25);o.holes.push(hl);const g=new T.ExtrudeGeometry(o,{depth:.1,bevelEnabled:true,bevelSize:.012,bevelThickness:.012,curveSegments:40});const u=g.attributes.uv;for(let i=0;i<u.count;i++)u.setXY(i,u.getX(i)*1.6,u.getY(i)*1.6);return new T.Mesh(g,tile)}
const glowT=(()=>{const c=document.createElement('canvas');c.width=c.height=128;const x=c.getContext('2d'),g=x.createRadialGradient(64,64,0,64,64,64);g.addColorStop(0,'rgba(255,255,255,1)');g.addColorStop(.15,'rgba(255,255,255,.45)');g.addColorStop(.5,'rgba(255,255,255,.1)');g.addColorStop(1,'rgba(255,255,255,0)');x.fillStyle=g;x.fillRect(0,0,128,128);return new T.CanvasTexture(c)})();
// ---- alley
const A=new T.Group();S.add(A);const lamps=[];
{const LEN=22,HH=6.2,hw=1.45;
 const fl=add(A,new T.PlaneGeometry(2*hw+.4,LEN),M({map:fC,bumpMap:fB,bumpScale:9,roughnessMap:fR,roughness:1,metalness:.1}),0,0,LEN/2-1);fl.rotation.x=-Math.PI/2;
 for(const s of[-1,1]){const g=new T.PlaneGeometry(LEN,HH,120,34),p=g.attributes.position;for(let i=0;i<p.count;i++){const x=p.getX(i),y=p.getY(i);p.setZ(i,.05*Math.sin(x*1.7+s)+.04*Math.sin(y*2.1+x)+.05*(n1[(((y+4)*70|0)%N)*N+(((x+12)*40|0)%N)]-.5)+.06*cl(-y-2.4))}g.computeVertexNormals();const o=add(A,g,wallM(7,2),s*hw,HH/2,LEN/2-1);o.rotation.y=-s*Math.PI/2}
 const ew=add(A,Bx(2*hw+.6,HH,.4),wallM(1.1,2),0,HH/2,-.2);
 const su=surround(zelM);su.receiveShadow=su.castShadow=true;A.add(su);
 // overhead arches
 for(const z of[5.6,10.6,15.2]){const s=new T.Shape();s.moveTo(-hw-.1,2.5);s.absarc(0,2.75,hw*.98,Math.PI,0,true);s.lineTo(hw+.1,2.5);s.lineTo(hw+.1,HH);s.lineTo(-hw-.1,HH);const g=new T.ExtrudeGeometry(s,{depth:.75,bevelEnabled:false,curveSegments:32});const m=wallM(.35,.35);add(A,g,m,0,0,z)}
 // side doors, windows, steps, pots
 for(const[z,s]of[[3.4,-1],[8.1,1],[12.8,-1]]){const g=new T.Group();g.position.set(s*(hw-.03),0,z);g.rotation.y=-s*Math.PI/2;const d=mkDoor();d.scale.setScalar(.82);g.add(d);const q=surround(wallM(.7,.7));q.scale.setScalar(.82);q.castShadow=q.receiveShadow=true;g.add(q);add(g,Bx(1.2,.12,.3),wallM(.5,.2),0,.06,.12);A.add(g)}
 for(const[z,s]of[[1.9,1],[9.6,-1],[4.6,1]]){const g=new T.Group();g.position.set(s*(hw-.02),2.75,z);g.rotation.y=-s*Math.PI/2;add(g,Bx(.7,.9,.06),M({color:'#0a0d12',roughness:.3}));for(let i=-2;i<3;i++)add(g,new T.CylinderGeometry(.012,.012,.9,8),iron,i*.14,0,.07);for(let i=-1;i<2;i++)add(g,Bx(.72,.02,.02),iron,0,i*.3,.07);A.add(g)}
 const pot=new T.LatheGeometry([[0,0],[.13,0],[.2,.16],[.21,.3],[.13,.46],[.1,.52],[.14,.57]].map(p=>new T.Vector2(...p)),28),pm=M({color:'#8d4c2f',roughness:.85});add(A,pot,pm,1.12,0,.45);add(A,pot,pm,-1.15,0,.38).scale.setScalar(.75);
 for(const[z,s]of[[.35,-1],[6.9,1],[11.6,-1]]){const g=new T.Group();const x=s*(z<1?1.13:hw-.24);g.position.set(x,z<1?2.35:2.45,z);A.add(g);add(g,Bx(.24,.02,.02),iron,s*.12,.24,0);const gl=new T.MeshBasicMaterial({color:'#ffc36b'});add(g,new T.CylinderGeometry(.06,.08,.2,8),gl,0,.02,0,0,0);add(g,new T.ConeGeometry(.12,.13,8),iron,0,.18,0,0);add(g,new T.CylinderGeometry(.09,.07,.03,8),iron,0,-.1,0,0);for(let i=0;i<8;i++){const a=i*Math.PI/4;add(g,Bx(.012,.22,.012),iron,Math.cos(a)*.085,.02,Math.sin(a)*.085,0)}
  const l=new T.PointLight('#ff9c45',0,11,1.7);l.position.set(x-s*.16,z<1?2.3:2.4,z+.08);A.add(l);const sp=new T.Sprite(new T.SpriteMaterial({map:glowT,color:'#ff9a40',blending:T.AdditiveBlending,depthWrite:false,transparent:true,fog:false}));sp.scale.setScalar(1.9);sp.position.copy(g.position);A.add(sp);lamps.push({l,gl,sp,I:z<1?9:13})}
 lamps[0].l.castShadow=true;lamps[0].l.shadow.mapSize.set(512,512);lamps[0].l.shadow.bias=-.004;lamps[0].l.shadow.normalBias=.02;lamps[0].l.shadow.radius=3}
const hdoor=mkDoor();hdoor.position.z=.005;A.add(hdoor);
const moon=new T.DirectionalLight('#7fb0d8',.9);moon.position.set(3,10,12);S.add(moon);S.add(moon.target);const hemi=new T.HemisphereLight('#38567a','#1a1410',.55);S.add(hemi);
// ---- jeddi
const geo=async(n,a=.9)=>{const b=await(await fetch('models/'+n+'.bin')).arrayBuffer(),h=new DataView(b),nv=h.getUint32(0,true),ni=h.getUint32(4,true),f=new Float32Array(b,8,6),q=new Uint16Array(b,32,nv*3),p=new Float32Array(nv*3);for(let i=0;i<nv*3;i++)p[i]=f[i%3]+(f[3+i%3]-f[i%3])*q[i]/65535;let g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setIndex(new T.BufferAttribute(new Uint32Array(b,32+Math.ceil(nv*6/4)*4,ni),1));g=BU.toCreasedNormals(g,a);g.scale(.01,.01,.01);g.rotateX(-Math.PI/2);return g};
const [gc,gf,gb,ga,ghk,gl2,ghl]=await Promise.all(['cloth','face','beard','armk','handk','arml','handl'].map(n=>geo(n)));
const clothM=M({color:'#c9bb9f',roughness:1});clothM.onBeforeCompile=s=>{s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 vO;').replace('#include <begin_vertex>','#include <begin_vertex>\nvO=position;');s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 vO;').replace('#include <color_fragment>',`#include <color_fragment>
 float an=atan(vO.x,vO.z)/6.28318*22.;float q=abs(fract(an)-.5);float st=smoothstep(.17,.11,q);float q2=abs(fract(an+.5)-.5);st=max(st,.6*smoothstep(.05,.03,q2));
 float wv=.9+.1*sin(vO.y*900.)*sin(vO.x*900.);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.13,.075,.05),st*.85)*wv*mix(.45,1.,smoothstep(0.,.35,vO.y));`)};
const skin=M({color:'#94705a',roughness:.58}),hairM=M({color:'#d6d2c8',roughness:.9});
const J=new T.Group();S.add(J);const mm=(g,m,p=J)=>{const o=new T.Mesh(g,m);o.castShadow=o.receiveShadow=true;p.add(o);return o};
mm(gc,clothM);const head=new T.Group();J.add(head);mm(gf,skin,head);mm(gb,hairM,head);
const armK=new T.Group();armK.position.set(-.2,1.34,-.03);J.add(armK);for(const[g,m]of[[ga,clothM],[ghk,skin]]){const o=mm(g,m,armK);o.position.set(.2,-1.34,.03)}
mm(gl2,clothM);mm(ghl,skin);const armD=new T.Group();armD.scale.x=-1;J.add(armD);mm(gl2,clothM,armD);mm(ghl,skin,armD);
const eyes=[],eyeW=M({color:'#d9d2c4',roughness:.25});const irisM=new T.MeshStandardMaterial({color:'#1d120c',roughness:.15,transparent:true});for(const s of[-1,1]){const g=new T.Group();g.position.set(s*.046,1.611,.1015);head.add(g);const o=new T.Mesh(new T.SphereGeometry(.0262,28,20),eyeW);g.add(o);const i=new T.Mesh(new T.SphereGeometry(.0268,28,20,0,7,0,.46).rotateX(Math.PI/2),irisM);g.add(i);eyes.push(g)}
// ---- room (x offset 50)
const RX=50,Q=new T.Group();Q.position.x=RX;S.add(Q);const wm=M({map:plC.clone(),bumpMap:plB,bumpScale:3,roughness:.95,color:'#8fa09a'});wm.map.repeat.set(1.5,1);
const RW=2.1,RD=5.2,RH=3;{const fl=add(Q,new T.PlaneGeometry(2*RW,RD),M({map:zel.clone(),roughness:.4,color:'#8a8078'}),0,0,RD/2);fl.material.map.repeat.set(4,5);fl.rotation.x=-Math.PI/2;const ce=add(Q,new T.PlaneGeometry(2*RW,RD),wm,0,RH,RD/2);ce.rotation.x=Math.PI/2;for(let i=0;i<7;i++)add(Q,Bx(2*RW,.14,.12),woodM,0,RH-.07,.4+i*.75);
for(const s of[-1,1]){const o=add(Q,new T.PlaneGeometry(RD,RH),wm,s*RW,RH/2,RD/2);o.rotation.y=-s*Math.PI/2;const b=add(Q,Bx(RD,.9,.03),zelM.clone(),s*(RW-.015),.45,RD/2);b.material.map=zel.clone();b.material.map.repeat.set(9,1.6);b.rotation.y=-s*Math.PI/2}
for(const z of[0,RD]){const s=new T.Shape();s.moveTo(-RW,0);s.lineTo(RW,0);s.lineTo(RW,RH);s.lineTo(-RW,RH);s.holes.push(arch(1.1,2.25));const g=new T.ShapeGeometry(s,24);const u=g.attributes.uv;for(let i=0;i<u.count;i++)u.setXY(i,u.getX(i)*.35,u.getY(i)*.35);const o=add(Q,g,wm,0,0,z);if(z)o.rotation.y=Math.PI;const q=surround(woodM);q.scale.set(.93,.95,.5);q.position.z=z;if(z)q.rotation.y=Math.PI;Q.add(q)}
add(Q,Bx(1.5,.02,2.6),M({color:'#6b1f1c',roughness:1}),0,.012,2.6);for(const s of[-.62,.62])add(Q,Bx(.06,.024,2.6),M({color:'#c08a35',roughness:1}),s,.013,2.6);
add(Q,Bx(.5,.04,.5),woodM,-1.72,.75,1.5);for(const a of[-1,1])for(const b of[-1,1])add(Q,Bx(.04,.74,.04),woodM,-1.72+a*.2,.37,1.5+b*.2)}
const inner=mkDoor();inner.position.z=-.06;Q.add(inner);const entry=mkDoor();entry.position.set(0,0,RD+.06);entry.rotation.y=Math.PI;Q.add(entry);
const bolt=new T.Group();bolt.position.set(.0,1.35,RD-.05);Q.add(bolt);add(bolt,new T.CylinderGeometry(.018,.018,.42,16).rotateZ(Math.PI/2),iron);add(bolt,new T.CylinderGeometry(.012,.012,.07,12).rotateX(Math.PI/2),brass,-.1,0,-.04);
for(const x of[-.72,-.42])add(Q,Bx(.05,.08,.07),iron,x,1.35,RD-.05);
const back=new T.Mesh(new T.PlaneGeometry(3,3),new T.MeshBasicMaterial({color:'#000'}));back.position.set(0,1.5,-1.6);Q.add(back);
const strip=new T.Mesh(new T.PlaneGeometry(1.06,.035),new T.MeshBasicMaterial({color:'#ffb35a'}));strip.position.set(0,.03,.012);Q.add(strip);const feet=[-.17,.17].map(x=>{const o=new T.Mesh(new T.PlaneGeometry(.17,.06),new T.MeshBasicMaterial({color:'#050302'}));o.position.set(x,.03,.02);Q.add(o);return o});
const candle=new T.Group();candle.position.set(-1.72,.77,1.5);Q.add(candle);add(candle,new T.CylinderGeometry(.025,.028,.16,16),M({color:'#e8dcc0',roughness:.6}),0,.08,0);const flame=new T.Sprite(new T.SpriteMaterial({map:glowT,color:'#ffb050',blending:T.AdditiveBlending,depthWrite:false,fog:false}));flame.position.y=.2;flame.scale.set(.5,.6,1);candle.add(flame);const fl2=new T.Mesh(new T.SphereGeometry(.012,12,10),new T.MeshBasicMaterial({color:'#ffe9b0'}));fl2.scale.y=2.2;fl2.position.y=.19;candle.add(fl2);
const cl1=new T.PointLight('#ffa552',0,9,1.6);cl1.position.set(RX-1.5,1.25,1.7);S.add(cl1);const cl2=new T.PointLight('#ffb35a',0,4,1.8);cl2.position.set(RX,.12,.25);S.add(cl2);
// photo
const key=new T.PointLight('#ffd9a8',0,5,1.6);S.add(key);const rimL=new T.PointLight('#6fb4d8',0,5,1.5);S.add(rimL);
function snap(show){const rt=new T.WebGLRenderTarget(512,640,{colorSpace:T.SRGBColorSpace,samples:4});const s2=new T.Scene();s2.background=new T.Color('#6e6250');const hl=new T.HemisphereLight('#fff','#776',1.6),dl=new T.DirectionalLight('#fff',2.4);dl.position.set(-1.5,2.5,2.5);s2.add(hl,dl);if(show){J.position.set(0,0,0);J.rotation.y=.12;armK.visible=false;s2.add(J)}else{const st=new T.Mesh(Bx(.5,.9,.06),new T.MeshStandardMaterial({color:'#4a3526'}));st.position.set(0,1.12,-.1);s2.add(st)}const c=new T.PerspectiveCamera(24,.8,.1,10);c.position.set(0,1.56,2.05);c.lookAt(0,1.5,0);r.setRenderTarget(rt);r.render(s2,c);r.setRenderTarget(null);S.add(J);return rt.texture}
const T1=snap(1),T0=snap(0);const phM=M({map:T1,roughness:.35});phM.onBeforeCompile=s=>{s.fragmentShader=s.fragmentShader.replace('#include <map_fragment>','#include <map_fragment>\nfloat gg=dot(diffuseColor.rgb,vec3(.3,.6,.1));vec2 pp=vMapUv-.5;diffuseColor.rgb=mix(vec3(.05,.03,.02),vec3(.95,.8,.58),gg)*(1.15-1.5*dot(pp,pp));')};
const PH=new T.Group();PH.position.set(-RW+.03,1.72,2.35);PH.rotation.y=Math.PI/2;Q.add(PH);add(PH,new T.PlaneGeometry(.52,.65),phM,0,0,.02,0);for(const[w,h,x,y]of[[.66,.07,0,.355],[.66,.07,0,-.355],[.07,.72,-.295,0],[.07,.72,.295,0]])add(PH,Bx(w,h,.05),brass,x,y,.02);const rib=add(PH,Bx(.34,.055,.012),M({color:'#070707',roughness:.5}),.2,.27,.055);rib.rotation.z=-.78;
// dust
const dn=700,dp=new Float32Array(dn*3);for(let i=0;i<dn;i++){dp[i*3]=(R()-.5)*3;dp[i*3+1]=R()*3;dp[i*3+2]=R()*16}const dg=new T.BufferGeometry();dg.setAttribute('position',new T.BufferAttribute(dp,3));const dM=new T.PointsMaterial({map:glowT,size:.022,color:'#c8a884',transparent:true,opacity:.5,depthWrite:false,blending:T.AdditiveBlending});const dust=new T.Points(dg,dM);S.add(dust);
// mist cards
const mists=[];for(let i=0;i<10;i++){const s=new T.Sprite(new T.SpriteMaterial({map:glowT,color:'#4a6a80',opacity:.13,transparent:true,depthWrite:false}));s.scale.set(4,1.3,1);s.position.set((R()-.5)*2,.25,1+i*1.5);A.add(s);mists.push(s)}

export {T,BU,OW,OH,W,H,r,S,cam,R,V,cl,e,L,ph,mix,M,add,Bx,arch,mkDoor,surround,n1,n2,N,tex,J,head,armK,armD,eyes,irisM,Q,RX,RW,RD,RH,inner,entry,bolt,strip,feet,candle,flame,cl1,cl2,key,rimL,T1,T0,phM,PH,rib,dust,mists,A,lamps,hdoor,moon,hemi,glowT,zelM,iron,brass,woodM,wallM,doorM,clothM,skin,hairM};

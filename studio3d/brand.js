// هوية القناة ثلاثية الأبعاد: حروف عربية مجسّمة، أرض مبللة تعكس، لوحة الدرب، سلاسل، ميداليات، وشبح بلا وجه.
// تستعملها المقدمة والخاتمة، ويمكن لأي قصة أن تستعملها أيضًا.
import * as K from './stage.js';
import * as hb from './node_modules/harfbuzzjs/dist/index.mjs';
import {SVGLoader} from 'three/addons/loaders/SVGLoader.js';
import {Reflector} from 'three/addons/objects/Reflector.js';
const {G,x,OW,OH,U}=K,{T,S,A,r,add,Bx,iron,n1,n2,N,cl,L,glowT,J,head,skin,hairM,clothM,eyes,irisM}=G;

// ---- إضاءة منعكسة على المعدن (بدونها يظهر النحاس أسود)
const env=(()=>{const s=new T.Scene(),b=(c,k,w,h,p)=>{const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({color:new T.Color(c).multiplyScalar(k),side:T.DoubleSide}));m.position.set(...p);m.lookAt(0,0,0);s.add(m)};
 s.background=new T.Color('#0b0f16');b('#ffb066',9,3,3,[-4,4,3]);b('#ff7a2a',3,5,2,[4,-1,4]);b('#7fb4e0',3,4,6,[5,4,-3]);b('#ffe0b8',2.2,6,1,[0,5,4]);return new T.PMREMGenerator(r).fromScene(s,.03).texture})();
export const metal=(color,rough=.38,o={})=>new T.MeshStandardMaterial({color,metalness:.9,roughness:rough,envMap:env,envMapIntensity:.8,...o});
export const faceM=()=>new T.MeshStandardMaterial({color:'#f3e4c6',roughness:.5,metalness:.1,envMap:env,envMapIntensity:.45,emissive:'#ff9a4a',emissiveIntensity:.1});
export const sideM=()=>metal('#a8682c',.42,{emissive:'#ff4a10',emissiveIntensity:.12});

// ---- حروف مجسّمة: HarfBuzz يصل الحروف العربية كما يجب، ثم نعطيها سُمكًا
const font=new hb.Font(new hb.Face(new hb.Blob(await(await fetch('fonts/CairoFull-900.ttf')).arrayBuffer()))),UPM=1000,sl=new SVGLoader(),gc=new Map();
const shapesOf=g=>{if(!gc.has(g)){const d=font.glyphToPath(g);gc.set(g,d?sl.parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${d}"/></svg>`).paths.flatMap(p=>SVGLoader.createShapes(p)):[])}return gc.get(g)};
function run(s,rtl){const b=new hb.Buffer();b.addText(s);b.guessSegmentProperties();b.setDirection(rtl?hb.Direction.RTL:hb.Direction.LTR);hb.shape(font,b);const inf=b.getGlyphInfos(),pos=b.getGlyphPositions();let X=0;const g=inf.map((q,i)=>{const p=pos[i],o={id:q.codepoint,x:X+p.xOffset,y:p.yOffset};X+=p.xAdvance;return o});return{g,w:X}}
// سطر واحد: يقسم النص إلى قطع عربية ولاتينية/أرقام ويرتبها من اليمين
function line(s){s=s.replace(/ڭ/g,'گ').trim();const rtl=/[\u0600-\u06ff]/.test(s),P=s.match(rtl?/[A-Za-z0-9]+(?:[ .:\-][A-Za-z0-9]+)*|[^A-Za-z0-9]+/g:/.+/g)||[];const R=P.map(p=>run(p,rtl&&!/[A-Za-z0-9]/.test(p)));if(rtl)R.reverse();let X=0;const g=[];for(const q of R){q.g.forEach(o=>g.push({...o,x:o.x+X}));X+=q.w}return{g,w:X}}
// size = ارتفاع الخط بالمتر، depth = السُمك، maxW = أقصى عرض، lines = أقصى عدد أسطر (يختار الأوضح وحده)
export function text3d(str,{size=.4,depth=.07,maxW=9,lines=1,face,side,bevel=.012,lead=1.12}={}){
 const w=str.trim().split(/\s+/),opt=[[w.join(' ')]];if(lines>1)for(let i=1;i<w.length;i++){opt.push([w.slice(0,i).join(' '),w.slice(i).join(' ')]);if(lines>2)for(let j=i+1;j<w.length;j++)opt.push([w.slice(0,i).join(' '),w.slice(i,j).join(' '),w.slice(j).join(' ')])}
 let best=null;for(const o of opt){const l=o.map(line),mw=Math.max(...l.map(q=>q.w))/UPM,z=Math.min(size/(1+.12*(o.length-1)),maxW/mw);if(!best||z>best.z*1.12)best={l,z}}
 const g=new T.Group(),{l,z}=best,k=z/UPM,mats=[face||faceM(),side||sideM()];
 l.forEach((q,i)=>{const y0=((l.length-1)/2-i)*z*lead;for(const o of q.g){const sh=shapesOf(o.id);if(!sh.length)continue;const e=new T.ExtrudeGeometry(sh,{depth:depth/k,bevelEnabled:bevel>0,bevelSize:bevel*z/k,bevelOffset:bevel*z/k,bevelThickness:bevel*z/k,bevelSegments:2,curveSegments:8});e.scale(k,k,k);const m=new T.Mesh(e,mats);m.position.set((o.x-q.w/2)*k,y0+o.y*k,-depth);m.castShadow=true;g.add(m);
  // غطاء أمامي يخفي خطوط الوصل بين الحروف المتصلة
  const c=new T.ShapeGeometry(sh,8);c.scale(k,k,k);const f=new T.Mesh(c,mats[0]);f.position.copy(m.position);f.position.z=bevel*z+.0012;g.add(f)}});
 const bb=new T.Box3().setFromObject(g),cy=(bb.min.y+bb.max.y)/2,cx=(bb.min.x+bb.max.x)/2;g.children.forEach(m=>{m.position.y-=cy;m.position.x-=cx});g.userData={w:bb.max.x-bb.min.x,h:bb.max.y-bb.min.y,mats,size:z};return g}

// ---- أرض مبللة: انعكاس حقيقي للمشهد، متقطع كبرك الماء بين الحجارة
export function wetFloor(strength=.55){const d=new Uint8Array(N*N*4);for(let i=0;i<N*N;i++){d[i*4]=n1[i]*255;d[i*4+1]=n2[i]*255;d[i*4+3]=255}const nt=new T.DataTexture(d,N,N);nt.wrapS=nt.wrapT=T.RepeatWrapping;nt.magFilter=nt.minFilter=T.LinearFilter;nt.needsUpdate=true;
 const m=new Reflector(new T.PlaneGeometry(2.86,21),{textureWidth:Math.round(OW/2),textureHeight:Math.round(OH/2),clipBias:.002,multisample:0,shader:{name:'wet',uniforms:{color:{value:null},tDiffuse:{value:null},textureMatrix:{value:null},nt:{value:null},k:{value:strength}},
  vertexShader:'uniform mat4 textureMatrix;varying vec4 vP;varying vec3 vW;void main(){vP=textureMatrix*vec4(position,1.);vW=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`uniform sampler2D tDiffuse,nt;uniform float k;varying vec4 vP;varying vec3 vW;
  void main(){vec2 u=vP.xy/vP.w;vec3 a=texture2D(nt,vW.xz*.9).rgb,b=texture2D(nt,vW.xz*.17+.3).rgb;vec2 o=(a.rg-.5)*vec2(.05,.09);vec3 c=vec3(0.);for(int i=0;i<7;i++){float f=float(i)-3.;c+=texture2D(tDiffuse,u+o+vec2(f*.0012,f*.006)).rgb;}c/=7.;
   vec3 V=normalize(cameraPosition-vW);float fr=.12+.88*pow(1.-clamp(V.y,0.,1.),3.);float pud=mix(.35,1.,smoothstep(.42,.62,b.g))*mix(.55,1.,smoothstep(.35,.6,a.r));
   gl_FragColor=vec4(c*fr*pud*k*exp(-distance(cameraPosition,vW)*.06),1.);
   #include <tonemapping_fragment>
   #include <colorspace_fragment>
  }`}});
 m.material.uniforms.nt.value=nt;m.material.transparent=true;m.material.blending=T.AdditiveBlending;m.material.depthWrite=false;m.rotation.x=-Math.PI/2;m.position.set(0,.012,9.6);A.add(m);return m}

// ---- لوحة الدرب: حديد أزرق صدئ وحروف بارزة. الاسم ثابت: اسم القناة
export function plaque(){const g=new T.Group(),W=1.34,H=.733,c=document.createElement('canvas');c.width=1024;c.height=560;const q=c.getContext('2d'),d=q.createImageData(1024,560),B=q.createImageData(1024,560);
 for(let y=0;y<560;y++)for(let i=0;i<1024;i++){const k=(y*1024+i)*4,b=n2[((y>>1)%N)*N+((i>>1)%N)],f=n1[(y%N)*N+(i%N)],ed=cl(Math.min(i,y,1023-i,559-y)/80),ru=cl((b*.7+f*.3-.52-.16*ed)*8);for(let s=0;s<3;s++)d.data[k+s]=L([24,84,150][s],[84,38,18][s],ru)*(.7+.5*f);d.data[k+3]=255;const v=165-110*ru*f*1.6;B.data[k]=B.data[k+1]=B.data[k+2]=v;B.data[k+3]=255}
 q.putImageData(d,0,0);const map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace;map.anisotropy=8;const c2=document.createElement('canvas');c2.width=1024;c2.height=560;c2.getContext('2d').putImageData(B,0,0);
 add(g,Bx(W+.03,H+.03,.03),iron,0,0,-.017);add(g,new T.PlaneGeometry(W,H),new T.MeshStandardMaterial({map,bumpMap:new T.CanvasTexture(c2),bumpScale:3,roughness:.36,metalness:.2,envMap:env,envMapIntensity:.35}),0,0,.002);
 const iv=()=>new T.MeshStandardMaterial({color:'#efe3c8',roughness:.45,envMap:env,envMapIntensity:.3}),o={depth:.016,bevel:.006,face:iv(),side:iv()};
 const a=text3d('الدرب المظلم',{size:.24,maxW:W*.84,...o});a.position.set(0,.06,.018);g.add(a);const b=text3d('DERB AL MODLIM',{size:.078,maxW:W*.6,...o,depth:.01});b.position.set(0,-.2,.012);g.add(b);
 for(const[w,h,X,Y]of[[W-.09,.014,0,H/2-.05],[W-.09,.014,0,-H/2+.05],[.014,H-.086,-W/2+.05,0],[.014,H-.086,W/2-.05,0]])add(g,Bx(w,h,.012),o.face,X,Y,.006);
 for(const X of[-.64,.64])for(const Y of[-.335,.335])add(g,new T.SphereGeometry(.014,14,10),iron,X,Y,.006);return g}

// ---- سلسلة من y0 إلى y1
const linkG=(()=>{const g=new T.TorusGeometry(.02,.0055,8,16);g.scale(.75,1.25,1);return g})(),chainM=metal('#5d5148',.5);
export function chain(len){const n=Math.ceil(len/.038),m=new T.InstancedMesh(linkG,chainM,n),q=new T.Object3D();for(let i=0;i<n;i++){q.position.set(0,.02+i*.038,0);q.rotation.y=i%2?Math.PI/2:0;q.updateMatrix();m.setMatrixAt(i,q.matrix)}m.castShadow=true;return m}

// ---- ميدالية: 0 لايك، 1 اشتراك، 2 جرس
function iconShape(i){const s=new T.Shape();if(i==0){s.moveTo(-16,-42);s.lineTo(24,-42);s.quadraticCurveTo(34,-42,37,-34);s.lineTo(46,-6);s.quadraticCurveTo(50,8,38,10);s.lineTo(13,10);s.lineTo(16,28);s.quadraticCurveTo(18,46,2,46);s.lineTo(-16,6);s.closePath();const b=new T.Shape();b.moveTo(-46,-42);b.lineTo(-24,-42);b.lineTo(-24,8);b.lineTo(-46,8);b.closePath();return[s,b]}
 if(i==1){const w=50,h=35,q=16;s.moveTo(-w+q,-h);s.lineTo(w-q,-h);s.quadraticCurveTo(w,-h,w,-h+q);s.lineTo(w,h-q);s.quadraticCurveTo(w,h,w-q,h);s.lineTo(-w+q,h);s.quadraticCurveTo(-w,h,-w,h-q);s.lineTo(-w,-h+q);s.quadraticCurveTo(-w,-h,-w+q,-h);const p=new T.Path();p.moveTo(-13,18);p.lineTo(20,0);p.lineTo(-13,-18);p.closePath();s.holes.push(p);return[s]}
 s.moveTo(-38,-26);s.lineTo(38,-26);s.quadraticCurveTo(26,-14,26,8);s.quadraticCurveTo(24,38,0,40);s.quadraticCurveTo(-24,38,-26,8);s.quadraticCurveTo(-26,-14,-38,-26);const a=new T.Shape();a.absarc(0,43,6,0,7);const b=new T.Shape();b.absarc(0,-36,11,Math.PI,Math.PI*2);return[s,a,b]}
export function medal(i,label,R=.19){const g=new T.Group(),fm=faceM(),sm=sideM(),brassM=metal('#b07a34',.35);
 add(g,new T.CylinderGeometry(R,R,.03,64).rotateX(Math.PI/2),new T.MeshStandardMaterial({color:'#12406e',roughness:.4,envMap:env,envMapIntensity:.4}));add(g,new T.TorusGeometry(R,.016,16,72),brassM,0,0,.008);add(g,new T.TorusGeometry(.026,.007,10,24),brassM,0,R+.03,0);
 const k=R/82,ig=new T.ExtrudeGeometry(iconShape(i),{depth:.03/k,bevelEnabled:true,bevelSize:1.5,bevelThickness:1.5,bevelSegments:2,curveSegments:16});ig.scale(k,k,k);const im=new T.Mesh(ig,[fm,sm]);im.position.z=.016;im.castShadow=true;g.add(im);
 const c=chain(3);c.position.y=R+.05;g.add(c);const t=text3d(label,{size:R*.62,depth:.02,maxW:R*3.1,face:fm,side:sm});t.position.y=-R-R*.52;g.add(t);
 const h=new T.Sprite(new T.SpriteMaterial({map:glowT,color:'#ff7a26',blending:T.AdditiveBlending,depthWrite:false,transparent:true,fog:false,opacity:0}));h.scale.setScalar(R*5);h.position.z=-.06;g.add(h);
 g.lit=v=>{fm.emissiveIntensity=.12+.95*v;sm.emissiveIntensity=.12+1.6*v;h.material.opacity=.55*v};return g}

// ---- شبح: الوجه لا يُرى أبدًا، ظل أسود داخل القب وعينان فقط
export function faceless(){head.children[0].material=new T.MeshBasicMaterial({color:'#020202'});skin.color.set('#050403');skin.roughness=1;head.children.slice(1).forEach(m=>{if(!eyes.includes(m))m.visible=false});eyes.forEach(g=>{g.children[0].material=new T.MeshBasicMaterial({color:'#030202'});const o=new T.Mesh(new T.SphereGeometry(.0275,24,16,0,7,0,.2).rotateX(Math.PI/2),new T.MeshBasicMaterial({color:new T.Color('#ffd49a').multiplyScalar(2.4),transparent:true,fog:false}));g.children[1].visible=false;g.add(o);g.glow=o;const h=new T.Sprite(new T.SpriteMaterial({map:glowT,color:'#ff9a4a',blending:T.AdditiveBlending,depthWrite:false,transparent:true,fog:false}));h.scale.setScalar(.12);h.position.z=.04;g.add(h);g.halo=h});ghostEyes(0)}
export function ghostEyes(v){eyes.forEach(g=>{g.glow.visible=v>0;g.glow.material.opacity=v;g.halo.visible=v>0;g.halo.material.opacity=.8*v})}

// ---- توهج سينمائي حول الأضواء
const bc=document.createElement('canvas');bc.width=Math.round(OW/6);bc.height=Math.round(OH/6);const bx=bc.getContext('2d');
export function bloom(a=.5){bx.globalCompositeOperation='copy';bx.filter=`brightness(1.1) contrast(1.9) blur(${Math.round(7*U)}px)`;bx.drawImage(x.canvas,0,0,bc.width,bc.height);bx.filter='none';x.save();x.globalCompositeOperation='screen';x.globalAlpha=a;x.imageSmoothingQuality='high';x.drawImage(bc,0,0,OW,OH);x.restore()}

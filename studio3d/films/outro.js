// الخاتمة الثابتة (15 ثانية)، كلها ثلاثية الأبعاد: ثلاث دقات على الباب، ومع كل دقة تهبط ميدالية (لايك، اشتراك، جرس)،
// ثم ينفتح الباب ويبقى مكان شاشة نهاية يوتيوب من 7 إلى 12.5: الفيديو فوق الإطار (يمين)، وزر الاشتراك فوق الدائرة (يسار).
import * as K from '../stage.js';
import * as D from '../brand.js';
const {G,U,CX,CY,OW,OH,look,reset,render,wash,grain}=K,{T,S,e,L,ph,J,armK,armD,key,rimL,moon,hemi,hdoor,arch,A,cam,add,Bx,woodM,clothM}=G;
export const dur=15;const KN=[1.5,3.0,4.5],LB=['دير لايك','اشترك','فعّل الجرس'],port=OH>OW,FOV=port?52:36;
D.faceless();D.wetFloor(.6);A.children.forEach(o=>{if(o.geometry?.parameters?.widthSegments===120)o.receiveShadow=false});
// حروف واضحة تُقرأ من الهاتف
const bright=()=>{const f=D.faceM();f.emissive.set('#ffd9a8');f.emissiveIntensity=1.1;return f},dim=()=>D.metal('#3a1c0a',.6,{emissive:'#ff4a10',emissiveIntensity:.06});
const glow=new T.Mesh(new T.ShapeGeometry(arch(1.1,2.25),32),new T.MeshBasicMaterial({color:'#ff7a26'}));glow.position.z=.004;A.add(glow);glow.material.onBeforeCompile=s=>{s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 vO;').replace('#include <begin_vertex>','#include <begin_vertex>\nvO=position;');s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 vO;').replace('#include <color_fragment>','diffuseColor.rgb=mix(vec3(1.,.42,.1),vec3(.12,.018,.0),smoothstep(-.1,2.2,vO.y));')};
const gl=new T.PointLight('#ff7a26',0,8,1.4);gl.position.set(.35,1.1,.4);A.add(gl);
const look0=t=>look([0,1.55,L(5.1,4.5,e(t/6))],[0,port?1.0:L(1.66,1.35,e(t/6)),.3],FOV,t>6?0:.006,t);
// كل شيء معلّق أمام الكاميرا في وضعها الثابت؛ px بالبكسل على شاشة 1920x1080 (أو 1080x1920)
look0(10);cam.updateMatrixWorld();const Z=2.45,m=2*Z*Math.tan(FOV*Math.PI/360)/OH,HUD=new T.Group();HUD.position.copy(cam.position);HUD.quaternion.copy(cam.quaternion);A.add(HUD);
const at=(o,px,py,z=0)=>{o.position.set((px-CX)*m,(CY-py)*m,-Z+z);return o};
// الدقات الثلاث
const h1=D.text3d('عجباتك الحكاية؟ دق ثلاثة',{size:(port?150:130)*U*m,depth:.05,face:bright(),side:dim(),maxW:OW*(port?.86:.6)*m});at(h1,CX,OH*(port?.2:.885),.12);HUD.add(h1);
const MD=LB.map((l,i)=>{const g=D.medal(i,l,(port?105:112)*U*m),a=new T.Group();at(a,port?CX+(1-i)*310*U:CX+[1,0,-1][i]*(i==1?0:1)*610*U,-900*U);g.position.y=-((port?OH*.7:i==1?OH*.165:OH*.4)+900*U)*m;a.add(g);a.g=g;HUD.add(a);return a});
// شاشة النهاية
const E=new T.Group();HUD.add(E);const vw=(port?800:600)*U,vh=vw*9/16,vx=port?CX:OW-vw/2-90*U,vy=port?OH*.3:OH*.5,cx=port?CX:90*U+vw/2,cy=port?OH*.84:OH*.5,cr=(port?120:150)*U;
{const h=D.text3d('الحكاية الجاية كاتسناك',{size:(port?125:135)*U*m,depth:.05,face:bright(),side:dim(),maxW:OW*(port?.86:.62)*m});E.add(at(h,CX,OH*(port?.11:.12),.12));
 const f=at(new T.Group(),vx,vy),b=.05,W=vw*m,H=vh*m,br=D.metal('#b07a34',.35),dark=new T.MeshStandardMaterial({color:'#07080b',roughness:.35});add(f,new T.PlaneGeometry(W,H),dark,0,0,-.01);for(const[w,h,x,y]of[[W+2*b,b,0,H/2+b/2],[W+2*b,b,0,-H/2-b/2],[b,H,-W/2-b/2,0],[b,H,W/2+b/2,0]])add(f,Bx(w,h,.05),woodM,x,y,0);
 for(const s of[-1,1]){for(const y of[-1,1])add(f,Bx(.085,.085,.06),br,s*(W/2+b/2),y*(H/2+b/2),0);const c=D.chain(2.4);c.position.set(s*W*.42,H/2+b,0);f.add(c)}E.add(f);
 const o=at(new T.Group(),cx,cy),R=cr*m;add(o,new T.CylinderGeometry(R,R,.02,72).rotateX(Math.PI/2),dark,0,0,-.012);add(o,new T.TorusGeometry(R+.018,.02,18,90),br);const c=D.chain(2.4);c.position.y=R+.04;o.add(c);E.add(o);
 for(const[s,x,y]of[['الحلقة الجاية',vx,vy+vh/2+88*U],['اشترك فالقناة',cx,cy+cr+72*U]])E.add(at(D.text3d(s,{size:74*U*m,depth:.02,maxW:560*U*m,face:(()=>{const f=bright();f.color.set('#ffb45e');f.emissive.set('#ff9a3c');return f})(),side:dim()}),x,y))}
export function draw(t){
 reset(t,KN);clothM.color.set(t>8.5&&t<13?'#1c1814':'#c9bb9f');D.ghostEyes(0);moon.intensity=1.3;hemi.intensity=.7;const op=e(ph(t,5.6,7.2)),dark=t>12.85&&t<13.12;hdoor.leaf.rotation.y=-.95*op;glow.visible=op>0;gl.intensity=12*op*(.9+.1*Math.sin(t*17)*Math.sin(t*5));
 look0(t);
 // الظل: يدق، ثم يختفي، ثم يظهر واقفًا وراء الباب، ثم أمامك
 if(t>5.5){J.visible=t>8.6&&t<12.85;J.position.set(.2,0,.32);J.rotation.y=0;armK.visible=false;armD.visible=true;rimL.intensity=0}
 const end=t>13.12;if(end){J.visible=true;J.position.set(0,0,L(2.5,2.75,ph(t,13.12,14.6)));J.rotation.y=0;D.ghostEyes(1);rimL.position.set(.5,1.95,1.9);rimL.intensity=5;key.position.set(-.7,1.9,2.2);key.intensity=1.2;gl.intensity*=.5}
 // الميداليات
 const o1=ph(t,5.3,5.75);MD.forEach((a,i)=>{const d=t-KN[i]+.16;a.visible=d>0&&t<5.8;const f=Math.min(1,d/.16),im=Math.max(0,d-.16);a.position.y=(CY+900*U)*m+1.6*(1-f*f)+1.8*o1*o1;a.rotation.z=.05*Math.exp(-im*1.1)*Math.sin(im*5.2)*(i%2?-1:1);a.g.rotation.y=.5*Math.exp(-im*1.5)*Math.sin(im*6);a.g.lit(im>0?.45+.9*Math.exp(-im*3):0)});
 h1.visible=t>.45&&t<5.8;{const k=e(ph(t,.45,.95));h1.position.y=(CY-OH*(port?.2:.885))*m-(port?-1:1)*(.5*(1-k)+.6*o1*o1)}
 const o2=ph(t,6.2,6.75);E.visible=t>6.2&&t<12.85;{const im=Math.max(0,t-6.75);E.position.y=1.6*(1-o2*o2)-.012*Math.exp(-im*9)*Math.sin(im*30)}
 let on=[1,1,1];if(t>5.35&&t<5.6)on=[Math.sin(t*90)>0?1:.1,1,1];if(t>5.6)on=[.28,.5,.5];if(t>12.6)on=[Math.sin(t*80)>0?.5:.05,.3,.3];if(end)on=[.35,0,0];
 if(dark){on=[0,0,0];glow.visible=false;gl.intensity=0;moon.intensity=.1;hemi.intensity=.05}
 render(t,on,false,15,.55);D.bloom(.5);
 if(t<.35)wash(1-t/.35,'0,0,0');if(t>14.5)wash(e((t-14.5)/.15),'2,2,3');grain(t)}

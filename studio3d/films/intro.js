// المقدمة الثابتة (8.5 ثوانٍ)، كلها ثلاثية الأبعاد: الدرب المبلل وظل واقف في آخره، ثم لوحة «الدرب المظلم»، ثم عنوان الحلقة
// بحروف حديدية ثقيلة تهبط بالسلاسل وسط الدرب. لا يتغير من حلقة إلى أخرى إلا العنوان (--title).
import * as K from '../stage.js';
import * as D from '../brand.js';
const {G,OW,OH,look,reset,render,wash,grain}=K,{T,A,e,L,ph,J,armK,armD,key,rimL,moon,hemi,iron,add,clothM}=G;
const q=new URLSearchParams(location.search),port=OH>OW,title=q.get('title')||'عنوان الحلقة',series=q.get('series')||'حكايات الليل';
export const dur=8.5;
D.faceless();D.wetFloor();
const PL=D.plaque();PL.position.set(-1.31,1.86,7.1);PL.rotation.y=Math.PI/2;A.add(PL);
// العنوان المجسّم
const TT=new T.Group(),hang=new T.Group();TT.position.set(0,5.2,4);TT.add(hang);hang.position.y=-4;A.add(TT);
const tx=D.text3d(title,{size:.62,depth:.12,maxW:port?1.12:2.3,lines:port?3:2}),se=D.text3d(series,{size:.17,depth:.04,maxW:port?.8:1.1,face:D.metal('#d59a45',.4,{emissive:'#ff8a30',emissiveIntensity:.25})});
const w=tx.userData.w,h=tx.userData.h;hang.add(tx);se.position.y=-h/2-.2;hang.add(se);
add(hang,new T.CylinderGeometry(.014,.014,w*1.02,12).rotateZ(Math.PI/2),iron,0,h/2+.07,-.06);
for(const s of[-1,1]){const c=D.chain(4);c.position.set(s*w*.4,h/2+.08,-.06);hang.add(c);for(const p of[.4,.2])add(hang,new T.CylinderGeometry(.008,.008,h*.5+.07,8),iron,s*w*p,h/4+.035,-.07)}
export function draw(t){
 reset(t);clothM.color.set('#c9bb9f');armK.visible=false;armD.visible=true;TT.visible=false;D.ghostEyes(0);moon.intensity=1.5;hemi.intensity=.7;let on=[1,1,1];
 if(t<2.6){const k=t/2.6,off=t>1.72&&t<1.9;J.rotation.y=0;J.position.set(0,0,3.1);J.visible=t<1.8;on=off?[0,0,.15]:[1,1,.9];rimL.position.set(.5,2.4,1.9);rimL.intensity=off?0:5;
  look([L(.42,.12,k),L(.24,.6,e(k)),L(14.6,10.6,e(k*.92))],[0,1.2,4],46,.005,t,L(.03,0,e(k)))}
 else if(t<5.4){const u=t-2.6,k=e(u/2.8);look([L(.72,.42,k),L(1.6,1.78,k),L(8.0,7.3,k)],[-1.31,1.85,7.1],port?60:37,.006,t);
  const fl=u<.18?.05:u<.26?1:u<.36?.1:u>2.35?(Math.sin(u*95)>0?.9:.08):1;on=[.3,fl*.55,.4];key.position.set(L(-.75,-.6,k),2.45,L(8.1,6.4,k));key.intensity=2.6*fl;
  J.position.set(-.42,0,L(5.7,8.9,ph(u,.95,2.3)));J.rotation.y=0;J.visible=u>.95&&u<2.3;clothM.color.set('#3d372e')}
 else{const u=t-5.4,d=[2.62,1.75,1.25];on=d.map((b,i)=>u>b?0:b-u<.16?(Math.sin(u*90)>0?1:.1):1);
  TT.visible=true;const f=ph(u,.28,.6),im=Math.max(0,u-.6),fall=f*f;hang.position.y=-4+3.2*(1-fall)-.05*Math.exp(-im*7)*Math.sin(im*26)*(im>0);TT.rotation.x=im>0?.03*Math.exp(-im*1.5)*Math.sin(im*5.5):0;TT.rotation.z=im>0?.008*Math.exp(-im*1.6)*Math.sin(im*4+1):0;
  const sh=im>0?Math.exp(-im*8)*.03:0,z=port?L(7.35,7.0,e(u/3)):L(7.15,6.6,e(u/3));look([L(.16,-.06,e(u/3))+Math.sin(im*70)*sh,1.32+Math.cos(im*83)*sh,z],[0,port?1.35:1.3,4],port?46:39,.006,t);
  key.position.set(-.9,2.5,5.9);key.intensity=(u<2.62?3.4:0);rimL.position.set(.9,2.3,3.2);rimL.intensity=5;
  tx.userData.mats[1].emissiveIntensity=.12+.4*e(ph(u,1.2,2.4));J.visible=u>2.0;J.rotation.y=0;J.position.set(0,0,3.35);J.scale.setScalar(1.12);
  if(u>1.25)moon.intensity=.8;if(u>2.62)rimL.intensity=1.4;D.ghostEyes(u>1.75?e((u-1.75)/.3):0);
  if(u>1.75)J.visible=true}
 render(t,on,false,15,.8);D.bloom(.5);
 if(t<.4)wash(1-t/.4,'0,0,0');if(t>8.2)wash(e((t-8.2)/.12),'2,2,3');grain(t)}

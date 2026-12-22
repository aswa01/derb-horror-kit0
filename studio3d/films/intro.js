// المقدمة الثابتة (8.5 ثوانٍ): الدرب المبلل، ثم لوحة «الدرب المظلم» والرجل بالجلابة يمر أمامها، ثم عنوان الحلقة.
// يتغير شيء واحد فقط من حلقة إلى أخرى: العنوان (?title=...)
import * as K from '../stage.js';
const {G,x,U,CX,CY,OW,OH,n,look,reset,render,black,wash,grain,txt,fit}=K,{T,S,A,cl,e,L,ph,J,armK,armD,irisM,key,rimL,moon,hemi,add,Bx,iron,n2,N}=G;
export const dur=8.5;const title=new URLSearchParams(location.search).get('title')||'الدقة الثالثة';
// لوحة الدرب: حديد مطلي بالأزرق، كلوحات الأزقة القديمة
const PL=new T.Group();{const c=document.createElement('canvas');c.width=1024;c.height=560;const g=c.getContext('2d');g.fillStyle='#1c5fa8';g.fillRect(0,0,1024,560);g.strokeStyle='#efe6d0';g.lineWidth=16;g.beginPath();g.roundRect(34,34,956,492,34);g.stroke();g.lineWidth=4;g.beginPath();g.roundRect(58,58,908,444,24);g.stroke();
 g.fillStyle='#f4ecd8';g.textAlign='center';g.textBaseline='middle';g.direction='rtl';g.font='900 146px C';g.fillText('الدرب المظلم',512,236);g.font='900 58px CL';g.letterSpacing='10px';g.direction='ltr';g.fillText('DERB AL MODLIM',516,418);
 const d=g.getImageData(0,0,1024,560),B=g.createImageData(1024,560);for(let y=0;y<560;y++)for(let i=0;i<1024;i++){const k=(y*1024+i)*4,b=n2[((y>>1)%N)*N+((i>>1)%N)],ed=Math.min(i,y,1023-i,559-y)/90,ru=cl((b-.56-.12*cl(ed))*9);for(let q=0;q<3;q++)d.data[k+q]=L(d.data[k+q],[86,40,20][q],ru)*(.8+.35*b);const v=150-90*ru+40*b;B.data[k]=B.data[k+1]=B.data[k+2]=v;B.data[k+3]=255}g.putImageData(d,0,0);
 const m=new T.CanvasTexture(c);m.colorSpace=T.SRGBColorSpace;m.anisotropy=8;const c2=document.createElement('canvas');c2.width=1024;c2.height=560;c2.getContext('2d').putImageData(B,0,0);const bt=new T.CanvasTexture(c2);
 add(PL,Bx(1.36,.76,.03),iron,0,0,-.017);add(PL,new T.PlaneGeometry(1.34,.733),new T.MeshStandardMaterial({map:m,bumpMap:bt,bumpScale:2.5,roughness:.38,metalness:.15}),0,0,.002);for(const a of[-.61,.61])for(const b of[-.31,.31])add(PL,new T.SphereGeometry(.016,12,8),iron,a,b,.006);
 PL.position.set(-1.31,1.86,7.1);PL.rotation.y=Math.PI/2;A.add(PL)}
export function draw(t){
 reset(t);armK.visible=false;armD.visible=true;let on=[1,1,1];
 if(t<2.6){const k=t/2.6;J.visible=false;look([L(.5,.2,k),L(.3,.62,e(k)),L(15.4,12.6,k)],[-.1,1.25,4],52,.006,t);on=[.9,1,1]}
 else if(t<5.4){const u=t-2.6,k=e(u/2.8);look([L(.75,.6,k),1.72,L(7.75,7.35,k)],[-1.31,1.84,7.12],OH>OW?62:36,.006,t);
  const fl=u<.18?.05:u<.26?1:u<.36?.1:u>2.25?(Math.sin(u*95)>0?.9:.08):1;on=[.3,fl*.9,.4];key.position.set(.2,2.75,7.5);key.intensity=(u>.9&&u<2.3?2.2:3.6)*fl;
  J.position.set(-.35,0,L(4.6,11,ph(u,.75,2.45)));J.rotation.y=0;J.visible=u>.75&&u<2.5}
 else{const u=t-5.4;const d=[2.5,1.35,.6];on=[u<2.55?1:0,u<1.35?1:0,u<.6?1:0].map((v,i)=>v&&d[i]-u<.2&&d[i]-u>0?(Math.sin(u*90)>0?1:.1):v);
  look([0,1.5,L(9.6,8.5,e(u/3))],[0,OH>OW?1.5:1.62,0],OH>OW?46:33,.008,t);J.position.z=.7;
  if(u>2.25&&u<2.55){J.rotation.y=0;irisM.opacity=0;J.position.z=5.4;key.position.set(-.3,1.3,6.6);key.intensity=2;if(u<2.31)on=[0,0,0]}}
 render(t,on);
 if(t<.4)wash(1-t/.4,'0,0,0');
 if(t>5.4){const u=t-5.4,sz=fit(title,OH>OW?210:230,OW*.84),a=e((u-.62)/.35),jx=u<.8?Math.sin(u*130)*8*U*(1-cl((u-.6)/.25)):0;if(u>.6)wash(.26*a,'2,3,6');
  txt('حكاية الليلة',CX,CY-190*U,58,'#d8a24a',e((u-1.0)/.4),700);txt(title,CX+jx,CY-20*U,sz,'#fff1dc',a,900,'rgba(255,110,30,.95)',60);txt(title,CX+jx,CY-20*U,sz,'#fff1dc',a,900,'rgba(0,0,0,0)',0);
  const k=e((u-1.05)/.5);x.fillStyle='#a3281b';x.fillRect(CX-230*U*k,CY+135*U,460*U*k,6*U)}
 if(t>7.95){wash(1,'3,4,5');}
 grain(t)}

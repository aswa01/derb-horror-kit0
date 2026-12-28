// أدوات الأفلام: الكاميرا، والحالة الافتراضية للمشهد، والكلمات على الشاشة، ودوائر الدقات، والمعالجة النهائية للصورة.
import * as G from './world.js';
const {T,OW,OH,r,S,cam,V,cl,e,L,ph,J,head,armK,armD,irisM,Q,RX,inner,entry,bolt,strip,feet,candle,flame,cl1,cl2,key,rimL,T1,T0,phM,rib,dust,mists,A,lamps,hdoor,moon,hemi,R}=G;
const U=Math.min(OW,OH)/1080,CX=OW/2,CY=OH/2;
const n=(t,s)=>Math.sin(t*2.1+s)*.5+Math.sin(t*3.7+s*2.3)*.3+Math.sin(t*7.3+s*5)*.2;
const kP=(t,ks)=>{let a=0;for(const k of ks){const d=t-k;if(d>-.42&&d<0)a=Math.max(a,Math.sin(Math.PI*Math.min(1,(d+.42)/.36*.62))*(d>-.1?cl(-d/.1):1));}return a};
const jolt=(t,ks)=>{let a=0;for(const k of ks){const d=t-k;if(d>=0&&d<.35)a+=Math.exp(-d*13)*Math.cos(d*70)}return a};
const cv=document.getElementById('o');cv.width=OW;cv.height=OH;const x=cv.getContext('2d');
function look(p,q,f,sh=.004,t=0,roll=0){cam.fov=f;cam.updateProjectionMatrix();cam.position.set(p[0]+n(t,1)*sh,p[1]+n(t,2)*sh,p[2]+n(t,3)*sh);cam.up.set(Math.sin(roll),Math.cos(roll),0);cam.lookAt(q[0]+n(t,4)*sh*2,q[1]+n(t,5)*sh*2,q[2])}

// يعيد كل شيء إلى وضعه الأصلي؛ يُستدعى في أول كل إطار. kn = أوقات الدق
function reset(t,kn=[]){J.visible=true;J.position.set(0,0,.56);J.scale.setScalar(.97);J.rotation.set(0,Math.PI,0);armK.visible=true;armD.visible=false;head.rotation.set(0,0,0);irisM.opacity=1;key.intensity=rimL.intensity=0;moon.intensity=.9;hemi.intensity=.55;hdoor.leaf.rotation.y=0;strip.visible=false;feet.forEach(f=>f.visible=false);cl2.intensity=0;phM.map=T1;rib.visible=false;entry.leaf.rotation.y=0;inner.leaf.rotation.y=0;inner.hd.rotation.z=0;bolt.position.x=-.5;
 armK.rotation.x=-.42*kP(t,kn);const j=jolt(t,kn);hdoor.position.x=j*.006;hdoor.kn.rotation.x=-Math.abs(j)*.5;inner.position.x=j*.012;inner.kn.rotation.x=-Math.abs(j)*.7}
// vig = قوة تعتيم الأطراف (1 كامل)
// on = قوة القناديل الثلاثة (0 باب الدار، 1 الوسط، 2 المدخل)؛ inRoom = المشهد داخل البيت
function render(t,on,inRoom=false,roomLight=15,vig=1){const fk=.86+.14*n(t*3,9);A.visible=!inRoom;Q.visible=inRoom;if(inRoom)J.visible=false;
 lamps.forEach((o,i)=>{const v=inRoom?0:on[i]*(.88+.12*n(t*4,i*3));o.l.intensity=o.I*v;o.sp.material.opacity=.75*v;o.gl.color.set('#ffc36b').multiplyScalar(.08+.92*v)});
 cl1.intensity=inRoom?roomLight*fk:0;if(inRoom){moon.intensity=.12;hemi.intensity=roomLight<10?.3:.9;flame.scale.set(.5*fk,.62*fk,1);if(strip.visible&&!cl2.intensity)cl2.intensity=.8}
 dust.position.set(inRoom?RX:0,-(t*.03)%.2,inRoom?0:cam.position.z-6);dust.position.x+=Math.sin(t*.3)*.1;mists.forEach((m,i)=>m.position.x=Math.sin(t*.2+i*1.7)*.9);
 r.render(S,cam);x.globalAlpha=1;x.globalCompositeOperation='source-over';x.imageSmoothingQuality='high';x.drawImage(r.domElement,0,0,OW,OH);x.globalAlpha=vig;x.fillStyle=vg;x.fillRect(0,0,OW,OH);x.globalAlpha=1}
const black=()=>{x.globalAlpha=1;x.globalCompositeOperation='source-over';x.fillStyle='#030405';x.fillRect(0,0,OW,OH)};
const wash=(a,rgb='150,10,5')=>{x.fillStyle=`rgba(${rgb},${a})`;x.fillRect(0,0,OW,OH)};
const gr=document.createElement('canvas');gr.width=gr.height=256;{const g=gr.getContext('2d'),d=g.createImageData(256,256);for(let i=0;i<d.data.length;i+=4){const v=R()*255;d.data[i]=d.data[i+1]=d.data[i+2]=v;d.data[i+3]=20}g.putImageData(d,0,0)}
const vg=x.createRadialGradient(0,0,.36,0,0,1.16);{const g=vg;g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'rgba(2,3,6,.88)')}
// التدرج مرسوم على وحدة واحدة، فنمدّه على مقاس الصورة
const fr0=x.fillRect.bind(x);x.fillRect=(a,b,w,h)=>{if(x.fillStyle===vg){x.save();x.translate(CX,CY);x.scale(CX,CY);fr0(-1,-1,2,2);x.restore()}else fr0(a,b,w,h)};
function grain(t){x.globalCompositeOperation='overlay';x.save();const p=x.createPattern(gr,'repeat'),f=Math.floor(t*24);x.translate(-(f*97%256),-(f*61%256));x.fillStyle=p;fr0(0,0,OW+400,OH+400);x.restore();x.globalCompositeOperation='source-over'}
function txt(s,X,Y,size,c,a=1,w=900,glow='rgba(0,0,0,.9)',gb=24){if(a<=0)return;x.save();x.globalAlpha=Math.min(1,a);x.direction='rtl';x.textAlign='center';x.textBaseline='middle';x.font=`${w} ${size*U}px C,CL`;x.fillStyle=c;x.shadowColor=glow;x.shadowBlur=gb*U;x.fillText(s,X,Y);x.restore()}
function fit(s,size,maxw,w=900){x.font=`${w} ${size*U}px C,CL`;const m=x.measureText(s).width;return m>maxw?size*maxw/m:size}
// كلمات الراوي: lines = [[البداية، النهاية، النص], ...] والتوقيت من تسجيل الصوت
function makePages(lines){return lines.flatMap(([a,b,s])=>{const w=s.split(' '),P=[];let c=[];for(const q of w){c.push(q);if(c.length==3||/[،؟:]$/.test(q)){P.push(c);c=[]}}if(c.length)P.push(c);const tot=w.reduce((n,q)=>n+q.length+1,0);let k=a;return P.map(p=>{const ws=p.map(q=>{const d=(q.length+1)/tot*(b-a-.15);const o={q,a:k};k+=d;return o});return{ws,a:ws[0].a,b:k}}).map((p,i,A)=>({...p,b:i<A.length-1?A[i+1].a:b+.25}))})}
function caps(pages,t){const p=pages.find(p=>t>=p.a&&t<p.b);if(!p)return;const k=1-Math.pow(1-cl((t-p.a)/.16),3);x.save();x.translate(CX,OH*(OH>OW?.75:.86));x.scale(.86+.14*k,.86+.14*k);x.globalAlpha=k;x.direction='rtl';x.textAlign='right';x.textBaseline='middle';let fs=(OH>OW?92:74)*U;const sp=fs*.26,F=()=>{x.font=`900 ${fs}px C,CL`;const w=p.ws.map(o=>x.measureText(o.q).width);return[w,w.reduce((a,b)=>a+b,0)+sp*(w.length-1)]};let[w,tot]=F();if(tot>OW*.85){fs*=OW*.85/tot;[w,tot]=F()}let X=tot/2,act=0;p.ws.forEach((o,i)=>{if(t>=o.a)act=i});x.lineJoin='round';p.ws.forEach((o,i)=>{x.shadowColor='rgba(0,0,0,.8)';x.shadowBlur=22*U;x.strokeStyle='#0a0705';x.lineWidth=16*U;x.strokeText(o.q,X,0);x.shadowBlur=0;x.fillStyle=i==act?'#ff8f3a':'#fff4e2';x.fillText(o.q,X,0);X-=w[i]+sp});x.restore()}
// دوائر الدقات 1 2 3: علامة القناة. ks أوقات الدق، bad وقت ظهور علامة الدقة الناقصة
function knocks(t,a,b,ks,bad){if(t<a||t>b)return;const o=e(ph(t,a,a+.3))*(1-e(ph(t,b-.25,b)));for(let i=0;i<3;i++){const X=CX+(1-i)*190*U,Y=OH*(OH>OW?.172:.15),k=ks[i],hit=k!==undefined&&t>=k,d=t-(k??0),dead=i==2&&t>=bad;x.save();x.globalAlpha=o;x.translate(X+(dead?Math.sin(t*60)*6*Math.exp(-(t-bad)*5):0),Y);x.scale(U,U);x.lineWidth=7;
 if(hit&&d<.7){x.save();x.globalAlpha=o*(1-d/.7);x.strokeStyle='#ff8f3a';x.beginPath();x.arc(0,0,66+150*d,0,7);x.stroke();x.restore()}
 const s=hit?1+.35*Math.exp(-d*9):1;x.scale(s,s);x.beginPath();x.arc(0,0,66,0,7);
 if(dead){x.setLineDash([14,14]);x.strokeStyle='#e23b2e';x.fillStyle='rgba(40,4,4,.65)';x.fill();x.stroke();x.setLineDash([]);x.lineCap='round';const g=e((t-bad)/.25)*26;x.beginPath();x.moveTo(-g,-g);x.lineTo(g,g);x.moveTo(g,-g);x.lineTo(-g,g);x.stroke()}
 else{x.fillStyle=hit?'#ff8f3a':'rgba(8,10,14,.55)';x.fill();x.strokeStyle=hit?'#ffd9a8':'rgba(255,244,226,.6)';x.stroke();x.fillStyle=hit?'#1a0d05':'rgba(255,244,226,.75)';x.font='900 72px CL';x.textAlign='center';x.textBaseline='middle';x.fillText(i+1,0,6)}x.restore()}}
export {G,x,U,CX,CY,OW,OH,n,kP,jolt,look,reset,render,black,wash,grain,txt,fit,makePages,caps,knocks};

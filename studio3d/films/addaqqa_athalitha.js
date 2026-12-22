// مثال كامل: «الدقة الثالثة» (61.5 ثانية). انسخ هذا الملف لبناء قصة جديدة.
import * as K from '../stage.js';
const {G,x,U,CX,CY,OW,OH,n,look,reset,render,black,wash,grain,txt,makePages,caps,knocks}=K;
const {cl,e,L,ph,J,head,armK,armD,irisM,Q,RX,RW,RD,inner,entry,bolt,strip,feet,cl2,key,rimL,T0,phM,rib}=G;
export const dur=61.5;
const SC=await(await fetch('films/addaqqa_athalitha.json')).json(),pages=makePages(SC.lines);
const KN=[1.0,1.75,22.0,23.15,54.4,55.35];
export function draw(t){
 if(t<57.7){reset(t,KN);let on=[1,1,1],inRoom=false;
 if(t<4.3){const k=e(t/4.3);on=[t<.25?0:1,0,0];look([L(1.02,.86,k),1.5,L(.72,.52,k)],[.12,1.24,.12],44,.004,t);key.intensity=1.1;key.position.set(.9,1.9,.9)}
 else if(t<9.7){inRoom=true;const k=ph(t,4.3,9.7);look([RX-L(.55,1.0,k),1.62,L(2.75,2.45,k)],[RX-RW,1.66,2.36],47,.006,t)}
 else if(t<14.05){const u=t-9.7;J.visible=false;on=[.8,1,1];look([Math.sin(u*2.9)*.035,1.6+Math.abs(Math.sin(u*2.9))*.045,L(17.5,11.8,u/4.35)],[Math.sin(u*.8)*.25,1.55,0],58,.01,t)}
 else if(t<17.1){J.visible=false;const u=t-14.05;on=[u<2.35?1:0,u<1.5?1:0,u<.6?1:0].map((v,i)=>{const d=[2.35,1.5,.6][i]-u;return v&&d<.3?(Math.sin(d*90)>0?1:.1):v});look([0,1.6,L(11.8,11.2,u/3)],[0,1.7,0],54,.012,t)}
 else if(t<21.05){const u=t-17.1;const f=u<.25?0:u<.32?1:u<.42?.05:u<.5?.9:u<.62?.15:1;on=[f,0,0];J.visible=true;look([L(.35,.18,u/4),1.55,L(6.6,4.4,e(u/4))],[0,1.35,.3],40,.012,t)}
 else if(t<25.05){const k=ph(t,21.05,25.05);on=[1,0,0];look([L(-1.05,-.92,k),1.5,L(.95,.78,k)],[.05,1.3,.12],42,.005,t);key.intensity=.7;key.position.set(-.8,1.7,1.7)}
 else if(t<28.2){const u=t-25.05;on=[1,0,0];look([Math.sin(u*2.4)*.03,1.6+Math.abs(Math.sin(u*2.4))*.03,L(3.9,2.35,e(u/3))],[0,1.52,.5],40,.014,t)}
 else if(t<32.4){const u=t-28.2,k=e((u-.3)/2.9);on=[L(1,.75,k)*(u>2.9&&u<3.0?.1:1),0,0];armK.visible=false;armD.visible=true;J.rotation.y=Math.PI*(1-k);J.position.z=.62;head.rotation.y=0;look([L(.12,.05,k),1.55,L(2.35,1.62,e(u/4.2))],[0,1.56,.62],L(38,29,e(u/4.2)),.008,t);key.position.set(-.55,1.75,1.75);key.intensity=1.5*k;rimL.position.set(.7,1.9,.35);rimL.intensity=2}
 else if(t<36.4){const u=t-32.4;on=[.7,0,0];armK.visible=false;armD.visible=true;J.rotation.y=0;J.position.z=.62;head.rotation.z=.0;J.rotation.x=.05*e((u-1)/2);look([.04,1.5,L(1.95,1.66,e(u/4))],[-.0,1.56,.75],30,.007,t);key.position.set(-.25,1.2,1.4);key.intensity=1.1;rimL.position.set(.6,1.95,.45);rimL.intensity=2.5;irisM.opacity=1-e((u-1.9)/1.1)}
 else if(t<40.05){inRoom=true;rib.visible=true;const k=ph(t,36.4,40.05);look([RX-L(.5,1.12,e(k)),1.72,L(2.6,2.36,k)],[RX-RW,1.74,2.35],46,.004,t)}
 else if(t<43.6){const u=t-40.05;armK.visible=false;armD.visible=true;J.rotation.y=0;irisM.opacity=0;const ds=[.62,4.2,8.2,10.9],i=u<.85?0:u<1.65?1:u<2.45?2:3,edge=[.85,1.65,2.45].some(q=>Math.abs(u-q)<.09);J.position.z=ds[i];const f=edge?0:1;on=[f,f,f];const z=L(3.4,14.3,ph(u,0,3.55)*.85+.15*e(u/3.55));look([Math.sin(u*9)*.09,1.55+Math.abs(Math.sin(u*9))*.09,z],[Math.sin(u*4)*.2,1.45,0],56,.05,t*2.4,Math.sin(u*9)*.035);if(i==3){key.position.set(.2,1.5,12.4);key.intensity=2.2*f}}
 else if(t<49.3){inRoom=true;const u=t-43.6;entry.leaf.rotation.y=-1.15*(1-e(ph(u,.05,.5)));bolt.position.x=L(-.12,-.5,e(ph(u,1.0,1.35)));const s=u>.5&&u<.9?Math.exp(-(u-.5)*9)*Math.sin(u*80)*.02:0;look([RX+.12+s,1.5+Math.sin(u*4.6)*.012,L(4.0,2.3,e(ph(u,1.3,5.4)))],[RX-.12*(1-ph(u,1.5,3)),1.4,RD],44,.012,t)}
 else if(t<54.05){inRoom=true;phM.map=T0;strip.visible=true;const u=t-49.3,k=.5*e(ph(u,.2,1.0))+.5*e(ph(u,2.1,3.0)),a=Math.PI*k;/* pan via left wall */look([RX+.25,1.52,L(2.5,2.9,k)],[RX+.25-Math.sin(a)*3,1.5+.2*Math.sin(a),2.6-.25*Math.sin(a)+Math.cos(a)*3],50,.012,t)}
 else {inRoom=true;phM.map=T0;strip.visible=true;const u=t-54.05;feet.forEach(f=>f.visible=true);inner.hd.rotation.z=.75*e(ph(u,2.1,2.6));inner.leaf.rotation.y=-.3*e(ph(u,2.75,3.6));look([RX+.02,L(1.35,1.3,u/3),L(2.75,2.0,e(u/3.5))],[RX+L(.03,.27,e(ph(u,1.6,2.3))),L(1.0,1.12,e(ph(u,1.6,2.4))),0],46,.006,t,-.02);cl2.intensity=1.1}

 render(t,on,inRoom,t<43?6:15);for(const s of[31.15,34.9,36.42]){const d=t-s;if(d>=0&&d<.5)wash(.4*Math.exp(-d*7))}}else black();
 grain(t);
 if(t>36.9&&t<40.05){const k=e((t-37.2)/.6);x.fillStyle='#d8a24a';x.fillRect(CX-190*U*k,OH*.194,380*U*k,5*U);txt('1941 — 2024',CX,OH*.161,84,'#fff4e2',k)}
 knocks(t,6.3,9.6,[6.75,7.15,7.55],8.35);knocks(t,21.6,25,[22.0,23.15],24);knocks(t,54.1,57.55,[54.4,55.35],56);caps(pages,t);
 if(t>57.9){const o=1-e(ph(t,61.1,61.45));txt('وانت؟',CX,CY-160*U,190,'#fff4e2',e((t-57.95)/.25)*o);txt('كون كنتي بلاصتي، واش تحل؟',CX,CY+25*U,70,'#ff8f3a',e((t-58.7)/.3)*o,700);const k=e((t-59.6)/.5)*o;x.fillStyle='#7d1f16';x.fillRect(CX-160*U*k,CY+150*U,320*U*k,5*U);txt('الدرب المظلم',CX,CY+245*U,96,'#d6d2c8',k)}
 if(t<.25)wash(1-t/.25,'0,0,0')}

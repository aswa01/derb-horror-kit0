// الخاتمة الثابتة (15 ثانية): ثلاث دقات = لايك، اشتراك، جرس. ثم ينفتح الباب، ويبقى مكان «الحلقة الجاية» لشاشة نهاية يوتيوب.
import * as K from '../stage.js';
const {G,x,U,CX,CY,OW,OH,look,reset,render,wash,grain,txt}=K,{T,cl,e,L,ph,J,armK,armD,irisM,key,rimL,hdoor,arch,A}=G;
export const dur=15;const KN=[1.5,3.0,4.5],LB=['دير لايك','اشترك','فعّل الجرس'],port=OH>OW;
const glow=new T.Mesh(new T.ShapeGeometry(arch(1.1,2.25),32),new T.MeshBasicMaterial({color:'#ff7a26'}));glow.position.z=.004;A.add(glow);glow.material.onBeforeCompile=s=>{s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 vO;').replace('#include <begin_vertex>','#include <begin_vertex>\nvO=position;');s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 vO;').replace('#include <color_fragment>','diffuseColor.rgb=mix(vec3(1.,.36,.08),vec3(.05,.008,.0),smoothstep(-.1,2.1,vO.y));')};
const gl=new T.PointLight('#ff7a26',0,7,1.5);gl.position.set(.35,1.0,.35);A.add(gl);
function icon(i){x.beginPath();x.lineJoin=x.lineCap='round';if(i==0){x.roundRect(-46,-8,20,50,5);x.fill();x.beginPath();x.moveTo(-16,-6);x.lineTo(2,-46);x.quadraticCurveTo(18,-46,16,-28);x.lineTo(13,-10);x.lineTo(38,-10);x.quadraticCurveTo(50,-8,46,6);x.lineTo(37,34);x.quadraticCurveTo(34,42,24,42);x.lineTo(-16,42);x.closePath();x.fill()}
 else if(i==1){x.roundRect(-50,-35,100,70,20);x.fill();x.save();x.globalCompositeOperation='destination-out';x.restore();x.fillStyle=x._bg;x.beginPath();x.moveTo(-13,-18);x.lineTo(20,0);x.lineTo(-13,18);x.closePath();x.fill()}
 else{x.moveTo(-38,26);x.quadraticCurveTo(-26,14,-26,-8);x.quadraticCurveTo(-24,-38,0,-40);x.quadraticCurveTo(24,-38,26,-8);x.quadraticCurveTo(26,14,38,26);x.closePath();x.fill();x.beginPath();x.arc(0,-43,6,0,7);x.arc(0,36,11,0,Math.PI);x.fill()}}
export function draw(t){
 reset(t,KN);const op=e(ph(t,5.6,7.2));hdoor.leaf.rotation.y=-.85*op;glow.visible=op>0;gl.intensity=9*op*(.9+.1*Math.sin(t*17)*Math.sin(t*5));
 const gone=t>5.5;J.position.z=.56;if(gone){J.visible=false}
 const end=t>13.1;if(end){J.visible=true;J.position.set(0,0,2.5);J.rotation.y=0;armK.visible=false;armD.visible=true;irisM.opacity=0;key.position.set(-.25,1.2,3.4);key.intensity=1.2}
 const px=port?0:-1.15*0;look([L(0,0,1),1.55,L(5.1,4.5,e(t/6))],[0,port?1.0:1.35,.3],port?52:36,.007,t);
 let on=[1,1,1];if(t>5.35&&t<5.6)on=[Math.sin(t*90)>0?1:.1,1,1];if(t>5.6)on=[.35,.5,.5];if(t>12.85)on=t<13.1?[0,0,0]:[.5,.2,0];if(t>13.1)gl.intensity*=.5;render(t,on);
 if(t<.35)wash(1-t/.35,'0,0,0');
 const o1=1-e(ph(t,5.3,5.7));
 if(o1>0){txt('عجباتك الحكاية؟ دق ثلاثة',CX,OH*(port?.12:.11),port?74:72,'#fff1dc',e(ph(t,.5,.9))*o1);
  for(let i=0;i<3;i++){const X=port?CX+(1-i)*300*U:CX+[1,0,-1][i]*(i==1?0:1)*620*U,Y=port?OH*.79:(i==1?OH*.83:OH*.47),d=t-KN[i],h=d>=0,s=h?1+.35*Math.exp(-d*8):.92;x.save();x.globalAlpha=o1*e(ph(t,.7+i*.12,1.05+i*.12));x.translate(X,Y);x.scale(U*1.25,U*1.25);if(h&&d<.8){x.save();x.globalAlpha*=1-d/.8;x.strokeStyle='#ff8f3a';x.lineWidth=7;x.beginPath();x.arc(0,0,80+170*d,0,7);x.stroke();x.restore()}
   x.scale(s,s);x.beginPath();x.arc(0,0,82,0,7);x._bg=h?'#ff8f3a':'#12161c';x.fillStyle=h?'#ff8f3a':'rgba(10,13,18,.8)';x.fill();x.lineWidth=6;x.strokeStyle=h?'#ffd9a8':'rgba(255,244,226,.5)';x.stroke();x.fillStyle=h?'#1a0d05':'rgba(255,244,226,.8)';icon(i);x.restore();txt(LB[i],X,Y+142*U,h?56:50,h?'#ff8f3a':'#e9dfcb',o1*e(ph(t,.8+i*.12,1.15+i*.12)))}}
 const o2=e(ph(t,6.6,7.2))*(1-e(ph(t,12.6,12.85)));
 if(o2>0){txt('الحكاية الجاية كاتسناك',CX,OH*(port?.11:.105),port?80:76,'#fff1dc',o2);
  const w=(port?800:600)*U,h=w*9/16,X=port?CX:OW-w/2-90*U,Y=port?OH*.3:OH*.5;x.save();x.globalAlpha=o2;x.fillStyle='rgba(6,8,12,.72)';x.strokeStyle='#ff8f3a';x.lineWidth=5*U;x.beginPath();x.roundRect(X-w/2,Y-h/2,w,h,16*U);x.fill();x.stroke();
  const cxl=port?CX:90*U+w/2,cy=port?OH*.84:OH*.5,cr=(port?120:150)*U;x.beginPath();x.arc(cxl,cy,cr,0,7);x.fill();x.stroke();x.restore();
  txt('الحلقة الجاية',X,Y+h/2+52*U,48,'#ff8f3a',o2);txt('اشترك فالقناة',cxl,cy+cr+52*U,48,'#ff8f3a',o2)}
 if(t>14.55)wash(1,'3,4,5');grain(t)}

// Low-Poly Stories - applying a baked frame to a character: FK joints, two-bone leg IK with planted feet, face, hands.
import * as THREE from 'three';
import { clamp } from './core.js';

export const FK_JOINTS = ['hips', 'spine', 'chest', 'neck', 'head', 'shoulderL', 'shoulderR', 'armL', 'armR', 'foreL', 'foreR', 'handL', 'handR'];
export const ORDER = {
  hips: 'YXZ', spine: 'YXZ', chest: 'YXZ', neck: 'YXZ', head: 'YXZ', shoulderL: 'XYZ', shoulderR: 'XYZ',
  armL: 'XZY', armR: 'XZY', foreL: 'XZY', foreR: 'XZY', handL: 'XZY', handR: 'XZY',
};

const _t = new THREE.Vector3(), _p = new THREE.Vector3(), _a = new THREE.Vector3(), _b = new THREE.Vector3();
const _X = new THREE.Vector3(), _Y = new THREE.Vector3(), _Z = new THREE.Vector3();
const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _e = new THREE.Euler();
const UP = new THREE.Vector3(0, 1, 0);

// frame format:
// { root:[x,y,z,yaw], hip:[x,y,z], j:{joint:[x,y,z] radians}, sh:[liftL, liftR], foot:{L:[x,y,z,yaw,toesUp], R:[...]}, face:{...}, hand:{L,R} }
export function applyFrame(C, F) {
  const J = C.J;
  C.root.position.set(F.root[0], F.root[1], F.root[2]);
  C.root.rotation.set(0, F.root[3], 0);
  J.hips.position.set(F.hip[0], F.hip[1], F.hip[2]);
  for (const n of FK_JOINTS) {
    const e = F.j[n];
    if (e) J[n].rotation.set(e[0], e[1], e[2], ORDER[n]); else J[n].rotation.set(0, 0, 0, ORDER[n]);
  }
  if (F.sh) {
    J.shoulderL.position.y = C.shoulder0.L.y + F.sh[0];
    J.shoulderR.position.y = C.shoulder0.R.y + F.sh[1];
  }
  C.root.updateMatrixWorld(true);
  legIK(C, 'L', F.foot.L);
  legIK(C, 'R', F.foot.R);
  if (F.face) C.setFace(F.face);
  if (F.hand) { C.setHand('L', F.hand.L || 'open'); C.setHand('R', F.hand.R || 'open'); }
}

// two-bone IK: thigh/shin chain to an ankle target in world space; knee points along the foot direction.
export function legIK(C, s, foot) {
  const J = C.J, hips = J.hips, thigh = J['thigh' + s], shin = J['shin' + s], fj = J['foot' + s];
  const L1 = C.dim.thigh, L2 = C.dim.shin;
  _t.set(foot[0], foot[1], foot[2]);
  hips.worldToLocal(_t); _t.sub(thigh.position);           // hip joint -> ankle, hips space
  hips.getWorldQuaternion(_q).invert();
  const yaw = foot[3];
  _p.set(Math.sin(yaw), 0.15, Math.cos(yaw)).applyQuaternion(_q); // pole: forward along the foot, a bit up
  const t = _t.length();
  const tc = clamp(t, Math.abs(L1 - L2) + 1e-4, (L1 + L2) * 0.9995);
  const Tn = _a.copy(_t).divideScalar(t || 1);
  const P = _b.copy(_p).addScaledVector(Tn, -_p.dot(Tn));
  if (P.lengthSq() < 1e-9) P.set(0, 0, 1);
  P.normalize();
  const A = Math.acos(clamp((L1 * L1 + tc * tc - L2 * L2) / (2 * L1 * tc), -1, 1));
  const flex = Math.PI - Math.acos(clamp((L1 * L1 + L2 * L2 - tc * tc) / (2 * L1 * L2), -1, 1));
  // thigh direction d1 = cosA*Tn + sinA*P
  _Y.copy(Tn).multiplyScalar(Math.cos(A)).addScaledVector(P, Math.sin(A)); // d1
  _Z.copy(P).addScaledVector(_Y, -P.dot(_Y)).normalize();                     // knee forward
  _Y.negate();                                                                // local +Y = -d1
  _X.crossVectors(_Y, _Z).normalize();
  _m.makeBasis(_X, _Y, _Z);
  thigh.quaternion.setFromRotationMatrix(_m);
  shin.rotation.set(flex, 0, 0);
  thigh.updateMatrixWorld(true);
  // foot: world orientation = yaw, then toes-up pitch
  shin.getWorldQuaternion(_q2).invert();
  _e.set(-(foot[4] || 0), yaw, 0, 'YXZ');
  _q.setFromEuler(_e);
  fj.quaternion.copy(_q2.multiply(_q));
  fj.updateMatrixWorld(true);
}

// world position of a named anchor of a character ('head', 'face', 'chest', 'hips', 'handL', 'handR', 'feet', 'top')
export function anchorWorld(C, name, out = new THREE.Vector3()) {
  const J = C.J;
  switch (name) {
    case 'head': case 'face': J.head.localToWorld(out.set(0, 0.11 * C.hs, name === 'face' ? 0.1 * C.hs : 0)); break;
    case 'top': J.head.localToWorld(out.set(0, 0.26 * C.hs, 0)); break;
    case 'mouth': J.head.localToWorld(out.set(0, 0.055 * C.hs, 0.1 * C.hs)); break;
    case 'eyes': J.head.localToWorld(out.set(0, 0.113 * C.hs, 0.09 * C.hs)); break;
    case 'chest': J.chest.localToWorld(out.set(0, 0.1 * C.k, 0.05 * C.k)); break;
    case 'hips': case 'body': J.hips.getWorldPosition(out); break;
    case 'handL': case 'handR': J[name].localToWorld(out.set(0, -0.06 * C.k, 0)); break;
    case 'feet': case 'ground': C.root.getWorldPosition(out); break;
    default: J.head.localToWorld(out.set(0, 0.11 * C.hs, 0));
  }
  return out;
}

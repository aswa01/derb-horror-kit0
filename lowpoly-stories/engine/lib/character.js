// Low-Poly Stories - procedural faceted low-poly 3D characters with a simple rig and an animatable face.
// Units: meters. Y is up, characters face +Z, their left is +X.
import * as THREE from 'three';
import { D2R, clamp, lerp } from './core.js';

export const CHARACTER_DEFAULTS = {
  height: 1.75, build: 'normal', head: 1, age: 'adult', sex: 'm',
  skin: '#c58a64', eyes: '#4a2c17',
  hair: 'short', hairColor: '#211812', beard: 'none', beardColor: null, browColor: null,
  top: 'tshirt', topColor: '#3d6fb6', top2Color: '#f1efe8', pants: '#2f3542', shoes: '#f0f0f0', sole: '#d9d4cc',
  hat: 'none', hatColor: null, glasses: false, glassesColor: '#1d1d1d',
};

// low-poly geometry helpers: few segments + flat shading = visible facets
const lpSphere = (r, w = 12, h = 8, ...rest) => new THREE.SphereGeometry(r, Math.max(6, Math.round(w * 0.36)), Math.max(4, Math.round(h * 0.4)), ...rest);
const lpTorus = (r, tube, rs = 8, ts = 24, arc) => new THREE.TorusGeometry(r, tube, Math.max(4, Math.round(rs * 0.5)), Math.max(6, Math.round(ts * 0.4)), arc);
const lpCyl = (a, b, h, s = 16, ...rest) => new THREE.CylinderGeometry(a, b, h, Math.max(5, Math.round(s * 0.35)), ...rest);
const unitSphere = new THREE.SphereGeometry(1, 12, 8);
const lowSphere = new THREE.SphereGeometry(1, 8, 6);

// tapered limb along -Y: rounded top of radius r0 at y=0, rounded bottom of radius r1 at y=-len
function limbGeo(r0, r1, len, seg = 20) {
  seg = Math.max(5, Math.round(seg * 0.4));
  const pts = [];
  const n = 2;
  for (let i = 0; i <= n; i++) { const a = (i / n) * Math.PI / 2; pts.push(new THREE.Vector2(r0 * Math.sin(a), r0 * Math.cos(a))); }
  for (let i = 0; i <= n; i++) { const a = Math.PI / 2 + (i / n) * Math.PI / 2; pts.push(new THREE.Vector2(r1 * Math.sin(a), -len + r1 * Math.cos(a))); }
  pts[0].x = 0.0001; pts[pts.length - 1].x = 0.0001;
  pts.reverse();
  return new THREE.LatheGeometry(pts, seg);
}
// lathe from a list of [radius, y] (y downward negative), closed at both ends
function latheProfile(prof, seg = 32) {
  seg = Math.max(6, Math.round(seg * 0.3));
  let pts = [new THREE.Vector2(0.0001, prof[0][1])];
  for (const [r, y] of prof) pts.push(new THREE.Vector2(r, y));
  pts.push(new THREE.Vector2(0.0001, prof[prof.length - 1][1]));
  if (pts[0].y > pts[pts.length - 1].y) pts.reverse();
  return new THREE.LatheGeometry(pts, seg);
}
function roundedBoxGeo(w, h, d, r = 0.2) {
  // box made from a scaled sphere-ish superellipsoid (cheap rounded box)
  const g = new THREE.BoxGeometry(1, 1, 1, 2, 2, 2);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    let x = p.getX(i) * 2, y = p.getY(i) * 2, z = p.getZ(i) * 2;
    const k = 1 - r;
    const cx = clamp(x, -k, k), cy = clamp(y, -k, k), cz = clamp(z, -k, k);
    const dx = x - cx, dy = y - cy, dz = z - cz; const dl = Math.hypot(dx, dy, dz) || 1;
    x = cx + (dx / dl) * r; y = cy + (dy / dl) * r; z = cz + (dz / dl) * r;
    p.setXYZ(i, (x / 2) * w, (y / 2) * h, (z / 2) * d);
  }
  g.computeVertexNormals(); weldNormals(g); return g;
}
export function weldNormals(g) {
  const pos = g.attributes.position, nrm = g.attributes.normal; if (!nrm) return g;
  const map = new Map(); const key = (i) => Math.round(pos.getX(i) * 1e4) + ',' + Math.round(pos.getY(i) * 1e4) + ',' + Math.round(pos.getZ(i) * 1e4);
  for (let i = 0; i < pos.count; i++) { const k = key(i); let a = map.get(k); if (!a) { a = [0, 0, 0]; map.set(k, a); } a[0] += nrm.getX(i); a[1] += nrm.getY(i); a[2] += nrm.getZ(i); }
  for (let i = 0; i < pos.count; i++) { const a = map.get(key(i)); const l = Math.hypot(a[0], a[1], a[2]) || 1; nrm.setXYZ(i, a[0] / l, a[1] / l, a[2] / l); }
  nrm.needsUpdate = true; return g;
}
function shade(hex, mul = 0.75, toward = null, amt = 0) {
  const c = new THREE.Color(hex); c.multiplyScalar(mul);
  if (toward) c.lerp(new THREE.Color(toward), amt);
  return '#' + c.getHexString();
}

export function buildCharacter(style, spec = {}, name = 'char') {
  const P = { ...CHARACTER_DEFAULTS, ...spec };
  if (P.age === 'old' && !spec.hairColor) P.hairColor = '#d9d6cf';
  if (P.age === 'child' && !spec.height) P.height = 1.2;
  P.beardColor = P.beardColor || P.hairColor; P.browColor = P.browColor || shade(P.hairColor === '#d9d6cf' ? '#b8b2a8' : P.hairColor, 0.9);
  P.hatColor = P.hatColor || { fez: '#a3161c', turban: '#f2efe6', cap: '#2c4d8f', hood: P.topColor, hijab: '#7b4b8f' }[P.hat] || '#444444';
  const H = P.height;
  const child = P.age === 'child';
  const bw = { slim: 0.88, normal: 1, heavy: 1.24 }[P.build] ?? 1;
  const bd = { slim: 0.9, normal: 1, heavy: 1.32 }[P.build] ?? 1;
  const k = child ? H / 1.45 : H / 1.75; // body scale
  const hs = (child ? H / 1.2 * 1.05 : H / 1.75) * P.head * style.headScale * (child ? 1.0 : 1); // head scale
  const es = style.eyeScale * (child ? 1.12 : 1);

  // skeleton dimensions
  const dim = child ? {
    hipY: 0.5 * H, spine: 0.058 * H, chest: 0.1 * H, neck: 0.115 * H, headPivot: 0.045 * H, shX: 0.1 * H * bw, shY: 0.095 * H,
    upper: 0.16 * H, fore: 0.142 * H, thX: 0.055 * H, thDrop: 0.035 * H, thigh: 0.215 * H, shin: 0.2 * H,
  } : {
    hipY: 0.53 * H, spine: 0.063 * H, chest: 0.114 * H, neck: 0.12 * H, headPivot: 0.049 * H, shX: 0.106 * H * bw, shY: 0.1 * H,
    upper: 0.166 * H, fore: 0.146 * H, thX: 0.054 * H, thDrop: 0.034 * H, thigh: 0.234 * H, shin: 0.223 * H,
  };
  dim.ankleY = dim.hipY - dim.thDrop - dim.thigh - dim.shin;

  const root = new THREE.Group(); root.name = name;
  const J = {};
  const joint = (nm, parent, pos) => { const j = new THREE.Group(); j.name = name + ':' + nm; j.position.set(...pos); parent.add(j); J[nm] = j; return j; };
  joint('hips', root, [0, dim.hipY, 0]);
  joint('spine', J.hips, [0, dim.spine, 0]);
  joint('chest', J.spine, [0, dim.chest, 0]);
  joint('neck', J.chest, [0, dim.neck, 0]);
  joint('head', J.neck, [0, dim.headPivot, 0]);
  for (const [s, sx] of [['L', 1], ['R', -1]]) {
    joint('shoulder' + s, J.chest, [sx * dim.shX, dim.shY, -0.01 * k]);
    joint('arm' + s, J['shoulder' + s], [0, 0, 0]);
    joint('fore' + s, J['arm' + s], [0, -dim.upper, 0]);
    joint('hand' + s, J['fore' + s], [0, -dim.fore, 0]);
    joint('thigh' + s, J.hips, [sx * dim.thX, -dim.thDrop, 0]);
    joint('shin' + s, J['thigh' + s], [0, -dim.thigh, 0]);
    joint('foot' + s, J['shin' + s], [0, -dim.shin, 0]);
  }
  const meshes = [];
  const M = (role, hex, extra) => style.mat(role, hex, extra);
  const mk = (geo, mat, parent, pos = [0, 0, 0], scl = [1, 1, 1], rot = [0, 0, 0], opts = {}) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(...pos); m.scale.set(...scl); m.rotation.set(...rot);
    m.castShadow = opts.cast ?? true; m.receiveShadow = true;
    parent.add(m); meshes.push(m);
    return m;
  };
  const ell = (mat, parent, c, r, rot, opts) => mk(opts && opts.low ? lowSphere : unitSphere, mat, parent, c, r, rot, opts);

  const skin = M('skin', P.skin);
  const lipHex = shade(P.skin, 0.78, '#9b3f3a', 0.35);
  const lips = M('lips', lipHex);
  const top = M('cloth', P.topColor);
  const top2 = M('cloth2', P.top2Color);
  const pants = M('cloth', P.pants);
  const shoes = M('shoe', P.shoes);
  const soleM = M('sole', P.sole);
  const hairM = M('hair', P.hairColor);
  const beardM = M('beard', P.beardColor);
  const browM = M('brow', P.browColor);
  const robe = P.top === 'robe';
  const dress = P.top === 'dress';
  const longSleeve = ['shirt', 'jacket', 'hoodie', 'robe', 'long'].includes(P.top) || dress && P.longSleeve;

  // ---------------- torso ----------------
  const kk = k;
  const belly = P.build === 'heavy' ? 1.12 : 1;
  const tw = (P.sex === 'f' && !child) ? 0.94 : 1;
  const prof = (pts) => latheProfile(pts.map(([r, y]) => [r * kk, y * kk]), 36);
  mk(prof([[0.12, -0.115], [0.148, -0.07], [0.157 * (P.sex === 'f' ? 1.06 : 1), 0.0], [0.15, 0.06], [0.142, 0.09]]), robe || dress ? top : pants, J.hips, [0, 0, 0], [bw, 1, 0.76 * bd]);
  mk(prof([[0.142, -0.07], [0.142 * tw, 0.02], [0.148 * tw, 0.1], [0.15, 0.15]]), top, J.spine, [0, 0, 0.004 * kk], [bw, 1, 0.78 * bd * belly]);
  mk(prof([[0.148 * tw, -0.1], [0.158, -0.02], [0.17, 0.07], [0.168, 0.13], [0.13, 0.185], [0.07, 0.205], [0.04, 0.21]]), top, J.chest, [0, 0, 0], [bw, 1, 0.72 * bd]);
  if (P.sex === 'f' && !child) ell(top, J.chest, [0, 0.065 * kk, 0.075 * kk * bd], [0.1 * kk, 0.055 * kk, 0.045 * kk]);
  for (const sx of [1, -1]) ell(top, J.chest, [sx * dim.shX * 0.97, dim.shY - 0.012 * kk, -0.01 * kk], [0.06 * kk * bw, 0.056 * kk, 0.058 * kk]);
  if (P.top === 'jacket') {
    mk(roundedBoxGeo(0.06 * kk, 0.3 * kk, 0.02 * kk, 0.4), top2, J.chest, [0, 0.05 * kk, 0.112 * kk * bd], [1, 1, 1], [-0.05, 0, 0], {});
    ell(top2, J.chest, [0, 0.19 * kk, 0.05 * kk], [0.06 * kk, 0.03 * kk, 0.06 * kk]);
  }
  if (P.top === 'hoodie') {
    mk(lpSphere(1, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.6), top, J.chest, [0, 0.21 * kk, -0.07 * kk], [0.11 * kk, 0.09 * kk, 0.07 * kk], [-1.9, 0, 0]);
    ell(top, J.spine, [0, 0.03 * kk, 0.1 * kk * bd], [0.09 * kk, 0.05 * kk, 0.02 * kk]);
  }
  if (P.top === 'tshirt' || P.top === 'vest') {
    mk(lpTorus(0.05 * kk, 0.012 * kk, 10, 24), top, J.chest, [0, 0.2 * kk, 0.008 * kk], [1, 1, 0.8], [Math.PI / 2 + 0.15, 0, 0]);
  }
  if (robe || dress) {
    const bottom = robe ? -(dim.hipY - 0.12 * kk) : -(dim.hipY - dim.ankleY) * 0.55;
    const prof = [[0.15 * bw * kk, 0.06 * kk], [0.165 * bw * kk, -0.05 * kk], [0.19 * bw * kk, -0.2 * kk], [0.24 * bw * kk, bottom * 0.6], [0.3 * kk, bottom]];
    mk(latheProfile(prof, 40), top, J.hips, [0, 0, 0], [1, 1, bd * 0.95]);
    if (robe && P.hat !== 'hood') { // hood hanging on the back
      mk(lpSphere(1, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.55), top, J.chest, [0, 0.12 * kk, -0.12 * kk * bd], [0.1 * kk, 0.13 * kk, 0.06 * kk], [-2.6, 0, 0]);
    }
  }
  // neck
  mk(limbGeo(0.051 * kk, 0.054 * kk, 0.1 * kk), skin, J.neck, [0, 0.085 * kk, 0], [1, 1, 1], [0, 0, 0]);

  // ---------------- arms & hands ----------------
  const hsc = style.handScale * kk;
  const hands = {};
  for (const [s, sx] of [['L', 1], ['R', -1]]) {
    const arm = J['arm' + s], fore = J['fore' + s], hand = J['hand' + s];
    if (P.top === 'tshirt' || P.top === 'dress' && !P.longSleeve) {
      mk(limbGeo(0.056 * kk * bw, 0.052 * kk * bw, dim.upper * 0.42), top, arm, [0, 0.005, 0]);
      mk(limbGeo(0.047 * kk * bw, 0.04 * kk, dim.upper), skin, arm);
    } else if (P.top === 'vest') {
      mk(limbGeo(0.047 * kk * bw, 0.04 * kk, dim.upper), skin, arm);
    } else {
      mk(limbGeo(0.053 * kk * bw, 0.046 * kk, dim.upper), top, arm);
    }
    if (longSleeve) {
      const cuff = robe ? 0.062 * kk : 0.042 * kk;
      mk(limbGeo(0.046 * kk, cuff, dim.fore * 0.98), top, fore);
      mk(limbGeo(0.03 * kk, 0.028 * kk, 0.03 * kk), skin, fore, [0, -dim.fore + 0.02 * kk, 0]);
    } else {
      mk(limbGeo(0.042 * kk * bw, 0.034 * kk, dim.fore), skin, fore);
    }
    // hand: palm + fingers + thumb (palm faces the thigh when hanging) + an index finger shown when pointing
    ell(skin, hand, [0, -0.042 * hsc, 0.002 * hsc], [0.018 * hsc, 0.045 * hsc, 0.036 * hsc], [0, 0, 0], { low: true });
    const fingers = ell(skin, hand, [0, -0.09 * hsc, 0.006 * hsc], [0.015 * hsc, 0.04 * hsc, 0.032 * hsc], [0.12, 0, 0], { low: true });
    mk(limbGeo(0.011 * hsc, 0.009 * hsc, 0.035 * hsc, 10), skin, hand, [sx * 0.006 * hsc, -0.03 * hsc, 0.03 * hsc], [1, 1, 1], [-0.7, 0, -sx * 0.35]);
    const index = mk(limbGeo(0.0085 * hsc, 0.0075 * hsc, 0.085 * hsc, 10), skin, hand, [0, -0.06 * hsc, 0.016 * hsc], [1, 1, 1], [0, 0, 0]);
    index.visible = false;
    hands[s] = { fingers, index, pos: fingers.position.clone(), scl: fingers.scale.clone(), rot: fingers.rotation.x, hsc };
  }
  // ---------------- legs & feet ----------------
  for (const [s, sx] of [['L', 1], ['R', -1]]) {
    const thigh = J['thigh' + s], shin = J['shin' + s], foot = J['foot' + s];
    mk(limbGeo(0.083 * kk * bw, 0.062 * kk, dim.thigh), pants, thigh);
    mk(limbGeo(0.061 * kk, 0.047 * kk, dim.shin), pants, shin);
    ell(shoes, foot, [0, -0.03 * kk, 0.045 * kk], [0.05 * kk, 0.045 * kk, 0.125 * kk]);
    mk(roundedBoxGeo(0.105 * kk, 0.022 * kk, 0.27 * kk, 0.5), soleM, foot, [0, -0.062 * kk, 0.045 * kk], [1, 1, 1], [0, 0, 0], {});
  }

  // ---------------- head ----------------
  const head = J.head;
  const HS = hs;
  ell(skin, head, [0, 0.112 * HS, 0], [0.098 * HS, 0.112 * HS, 0.107 * HS]);
  ell(skin, head, [0, 0.062 * HS, 0.018 * HS], [0.082 * HS, 0.072 * HS, 0.086 * HS]);
  for (const sx of [1, -1]) {
    ell(skin, head, [sx * 0.098 * HS, 0.098 * HS, -0.004 * HS], [0.012 * HS, 0.028 * HS, 0.02 * HS], [0, 0, sx * 0.1], { low: true });
  }
  const noseScale = 1;
  ell(skin, head, [0, 0.085 * HS, 0.108 * HS], [0.0145 * HS * noseScale, 0.017 * HS * noseScale, 0.017 * HS * noseScale], [0, 0, 0], { low: true });
  ell(skin, head, [0, 0.101 * HS, 0.1 * HS], [0.0105 * HS, 0.022 * HS, 0.012 * HS], [0, 0, 0], { low: true });

  // eyes
  const face = { eyes: [], lids: [], brows: [], mouth: null };
  const eyeWhite = M('eyeWhite', P.eyeWhite || (P.glow ? '#2a2422' : '#f7f5f0'));
  const iris = P.glow ? M('emissive', P.glow) : M('iris', P.eyes); const pupil = P.glow ? M('emissive', '#fff4e0') : M('pupil', '#0b0908');
  const re = 0.019 * HS * es;
  const irisGeo = lpSphere(re * 1.004, 24, 8, 0, Math.PI * 2, 0, 0.62); irisGeo.rotateX(Math.PI / 2);
  const pupGeo = lpSphere(re * 1.008, 20, 6, 0, Math.PI * 2, 0, 0.27); pupGeo.rotateX(Math.PI / 2);
  const lidGeo = lpSphere(re * 1.07, 28, 12, 0, Math.PI * 2, 0, Math.PI / 2);
  const lowLidGeo = lpSphere(re * 1.06, 28, 8, 0, Math.PI * 2, Math.PI * 0.68, Math.PI * 0.32);
  for (const sx of [1, -1]) {
    const eg = new THREE.Group(); eg.position.set(sx * 0.036 * HS, 0.113 * HS, 0.088 * HS + (es - 1) * re * 0.35); head.add(eg);
    const ball = new THREE.Mesh(unitSphere, eyeWhite); ball.scale.setScalar(re); ball.castShadow = false; eg.add(ball);
    const look = new THREE.Group(); eg.add(look);
    const ir = new THREE.Mesh(irisGeo, iris); look.add(ir);
    const pu = new THREE.Mesh(pupGeo, pupil); look.add(pu);
    { // catch-light: the glossy, alive look of the eyes
      const hl = new THREE.Mesh(lowSphere, M('emissive', '#ffffff')); hl.scale.setScalar(re * 0.13); hl.position.set(re * 0.3, re * 0.32, re * 0.95); hl.castShadow = false; look.add(hl);
    }
    const lid = new THREE.Mesh(lidGeo, skin); lid.castShadow = false; eg.add(lid);
    const lowLid = new THREE.Mesh(lowLidGeo, skin); lowLid.castShadow = false; eg.add(lowLid);
    face.eyes.push(look); face.lids.push(lid);
    // brows
    const bg = new THREE.Group(); bg.position.set(sx * 0.038 * HS, 0.142 * HS + (es - 1) * re * 0.5, 0.101 * HS); head.add(bg);
    mk(limbGeo(0.0062 * HS, 0.0045 * HS, 0.034 * HS, 10), browM, bg, [-0.017 * HS, 0, 0], [1, 1, 1], [0, 0, Math.PI / 2], { cast: false });
    face.brows.push({ g: bg, sx, y0: bg.position.y });
  }
  // mouth: two dynamic lip tubes + an opening
  const beardFull = P.beard === 'full' || P.beard === 'stubble';
  const mouthZ = (beardFull && P.beard === 'full' ? 0.112 : 0.1) * HS;
  const mouth = new THREE.Group(); mouth.position.set(0, 0.052 * HS, mouthZ); head.add(mouth);
  const lipW = 0.026 * HS, lipR = 0.0037 * HS;
  const LSEG = 16, RSEG = 8;
  const mkLip = () => {
    const g = new THREE.TubeGeometry(new THREE.LineCurve3(new THREE.Vector3(-1, 0, 0), new THREE.Vector3(1, 0, 0)), LSEG, lipR, RSEG, false);
    const m = new THREE.Mesh(g, lips); m.castShadow = false; mouth.add(m); return m;
  };
  const lipU = mkLip(), lipL = mkLip();
  const cavity = new THREE.Mesh(lowSphere, M('mouth', '#3b0d0d')); cavity.position.set(0, 0, -0.004 * HS); mouth.add(cavity);
  const teeth = new THREE.Mesh(roundedBoxGeo(0.03 * HS, 0.007 * HS, 0.008 * HS, 0.5), M('teeth', '#f4f1ea')); mouth.add(teeth);
  const tongue = new THREE.Mesh(lowSphere, M('tongue', '#b2474a')); tongue.scale.set(0.014 * HS, 0.005 * HS, 0.01 * HS); mouth.add(tongue);
  const curveTmp = [];
  function setLip(mesh, curv, yOff, widthMul) {
    const pts = [];
    for (let i = 0; i <= 24; i++) {
      const u = i / 24 * 2 - 1; const x = u * lipW * widthMul;
      const y = yOff + curv * 0.0075 * HS * (u * u) - curv * 0.0025 * HS;
      const z = -0.012 * HS * (u * u);
      pts.push(new THREE.Vector3(x, y, z));
    }
    const curve = new THREE.CatmullRomCurve3(pts);
    const g = new THREE.TubeGeometry(curve, LSEG, lipR, RSEG, false);
    mesh.geometry.dispose(); mesh.geometry = g;
  }
  face.mouth = { group: mouth, lipU, lipL, cavity, teeth, tongue, setLip };
  face.lastMouth = '';

  // hair
  const capGeo = (thetaLen) => lpSphere(1, 36, 20, 0, Math.PI * 2, 0, thetaLen);
  const hairStyle = P.hat === 'hijab' || P.hat === 'hood' ? 'covered' : P.hair;
  if (hairStyle === 'short' || hairStyle === 'curly' || hairStyle === 'long' || hairStyle === 'bun' || hairStyle === 'ponytail') {
    mk(capGeo(Math.PI * 0.535), hairM, head, [0, 0.113 * HS, -0.004 * HS], [0.109 * HS, 0.127 * HS, 0.118 * HS], [-0.5, 0, 0]);
    for (const sx of [1, -1]) ell(hairM, head, [sx * 0.094 * HS, 0.115 * HS, -0.02 * HS], [0.012 * HS, 0.04 * HS, 0.05 * HS], [0, 0, 0], { low: true });
  } else if (hairStyle === 'buzz') {
    mk(capGeo(Math.PI * 0.52), hairM, head, [0, 0.112 * HS, -0.003 * HS], [0.105 * HS, 0.122 * HS, 0.114 * HS], [-0.5, 0, 0]);
  } else if (hairStyle === 'bald' && P.age === 'old') {
    mk(lpTorus(0.085 * HS, 0.02 * HS, 10, 28, Math.PI * 1.2), hairM, head, [0, 0.105 * HS, -0.01 * HS], [1, 1, 1], [Math.PI / 2, 0, -0.1 * Math.PI - Math.PI * 0.5]);
  } else if (hairStyle === 'afro') {
    ell(hairM, head, [0, 0.15 * HS, -0.012 * HS], [0.15 * HS, 0.14 * HS, 0.15 * HS]);
  }
  if (hairStyle === 'curly') {
    const R = [];
    for (let i = 0; i < 16; i++) { const a = (i / 16) * Math.PI * 2; R.push([Math.cos(a) * 0.075, 0.19 - 0.02 * Math.abs(Math.sin(a)), Math.sin(a) * 0.075 - 0.01]); }
    R.push([0, 0.215, 0]); R.push([0.03, 0.21, 0.04]); R.push([-0.03, 0.21, -0.04]);
    for (const [x, y, z] of R) ell(hairM, head, [x * HS, y * HS, z * HS], [0.03 * HS, 0.03 * HS, 0.03 * HS], [0, 0, 0], { low: true });
  }
  if (hairStyle === 'long') {
    ell(hairM, head, [0, 0.05 * HS, -0.07 * HS], [0.1 * HS, 0.16 * HS, 0.055 * HS]);
    for (const sx of [1, -1]) ell(hairM, head, [sx * 0.085 * HS, 0.04 * HS, 0.0], [0.025 * HS, 0.12 * HS, 0.05 * HS], [0, 0, 0], { low: true });
  }
  if (hairStyle === 'bun') ell(hairM, head, [0, 0.2 * HS, -0.075 * HS], [0.045 * HS, 0.045 * HS, 0.045 * HS]);
  if (hairStyle === 'ponytail') mk(limbGeo(0.03 * HS, 0.015 * HS, 0.16 * HS), hairM, head, [0, 0.16 * HS, -0.1 * HS], [1, 1, 1], [0.5, 0, 0]);

  // beard
  if (P.beard === 'full' || P.beard === 'stubble') {
    const st = P.beard === 'stubble';
    const g = lpSphere(1, 36, 18, 0, Math.PI * 2, 1.68, Math.PI - 1.68);
    mk(g, st ? M('skin', shade(P.skin, 0.72, P.beardColor, 0.35)) : beardM, head, [0, 0.062 * HS, 0.018 * HS],
      st ? [0.0835 * HS, 0.0735 * HS, 0.0875 * HS] : [0.092 * HS, 0.084 * HS, 0.096 * HS]);
    if (!st) { // sideburn bridge and mustache
      for (const sx of [1, -1]) ell(beardM, head, [sx * 0.078 * HS, 0.075 * HS, 0.02 * HS], [0.016 * HS, 0.04 * HS, 0.05 * HS], [0, 0, 0], { low: true });
    }
  }
  if (P.beard === 'full' || P.beard === 'mustache' || P.beard === 'goatee') {
    const mz = P.beard === 'full' ? 0.113 : 0.104;
    mk(limbGeo(0.0075 * HS, 0.0075 * HS, 0.042 * HS, 10), beardM, head, [-0.021 * HS, 0.066 * HS, mz * HS], [1, 1, 1], [0, 0, Math.PI / 2]);
  }
  if (P.beard === 'goatee') ell(beardM, head, [0, 0.022 * HS, 0.092 * HS], [0.026 * HS, 0.03 * HS, 0.022 * HS], [0, 0, 0], { low: true });

  // hats and head coverings
  const hatM = M('cloth', P.hatColor);
  const hatM2 = M('cloth', P.hatColor, { side: 'double' });
  if (P.hat === 'fez') {
    mk(lpCyl(0.064 * HS, 0.083 * HS, 0.1 * HS, 32), hatM, head, [0, 0.215 * HS, -0.006 * HS], [1, 1, 1], [-0.12, 0, 0]);
    mk(limbGeo(0.006 * HS, 0.012 * HS, 0.07 * HS, 8), M('cloth', '#141414'), head, [0, 0.27 * HS, -0.015 * HS], [1, 1, 1], [1.2, 0, 0.3]);
  } else if (P.hat === 'turban') {
    for (let i = 0; i < 3; i++) mk(lpTorus(0.096 * HS - i * 0.012 * HS, 0.03 * HS, 14, 32), hatM, head, [0, (0.17 + i * 0.03) * HS, -0.005 * HS], [1, 1, 1.05], [Math.PI / 2 - 0.12 + i * 0.05, 0, i * 0.3]);
    ell(hatM, head, [0, 0.235 * HS, -0.01 * HS], [0.07 * HS, 0.035 * HS, 0.07 * HS]);
  } else if (P.hat === 'cap') {
    mk(capGeo(Math.PI * 0.5), hatM, head, [0, 0.13 * HS, -0.005 * HS], [0.107 * HS, 0.1 * HS, 0.115 * HS], [-0.1, 0, 0]);
    mk(lpCyl(0.075 * HS, 0.075 * HS, 0.008 * HS, 28, 1, false, -Math.PI / 2, Math.PI), hatM, head, [0, 0.145 * HS, 0.1 * HS], [1, 1, 1.2], [0.15, Math.PI, 0]);
  } else if (P.hat === 'hijab' || P.hat === 'hood') {
    const isHood = P.hat === 'hood';
    const g1 = lpSphere(1, 36, 24, Math.PI / 2 + 0.95, Math.PI * 2 - 1.9, 0, Math.PI * 0.86);
    mk(g1, hatM2, head, [0, 0.1 * HS, -0.005 * HS], [0.118 * HS, 0.135 * HS, 0.122 * HS]);
    mk(lpSphere(1, 36, 12, 0, Math.PI * 2, 0, 0.62), hatM, head, [0, 0.1 * HS, -0.005 * HS], [0.119 * HS, 0.136 * HS, 0.123 * HS]);
    mk(latheProfile([[0.08 * HS, 0.02 * HS], [0.1 * HS, -0.06 * HS], [0.17 * HS * bw, -0.16 * HS]], 32), hatM, head, [0, 0, -0.01 * HS], [1, 1, 0.9]);
    if (isHood) mk(limbGeo(0.04 * HS, 0.004 * HS, 0.12 * HS, 12), hatM, head, [0, 0.22 * HS, -0.07 * HS], [1, 1, 1], [2.3, 0, 0]);
  }
  if (P.glasses) {
    const gm = M('metal', P.glassesColor, { metalness: 0.2, roughness: 0.4 });
    for (const sx of [1, -1]) mk(lpTorus(0.024 * HS, 0.0028 * HS, 8, 28), gm, head, [sx * 0.037 * HS, 0.112 * HS, 0.115 * HS + (es - 1) * re * 0.35], [1, 0.85, 1], [0, 0, 0], { cast: false });
    mk(limbGeo(0.0025 * HS, 0.0025 * HS, 0.026 * HS, 6), gm, head, [-0.013 * HS, 0.115 * HS, 0.116 * HS], [1, 1, 1], [0, 0, Math.PI / 2], { cast: false });
    for (const sx of [1, -1]) mk(limbGeo(0.0025 * HS, 0.0025 * HS, 0.1 * HS, 6), gm, head, [sx * 0.06 * HS, 0.114 * HS, 0.11 * HS], [1, 1, 1], [Math.PI / 2, 0, 0], { cast: false });
  }

  // rest pose: arms slightly away from the body
  J.armL.rotation.z = 0.08; J.armR.rotation.z = -0.08;
  if (P.age === 'old') { J.spine.rotation.x = 0.1; J.neck.rotation.x = 0.12; }

  const ankleH = 0.075 * kk;
  const hipBase = ankleH + dim.thDrop + 0.985 * (dim.thigh + dim.shin);
  J.hips.position.y = hipBase;
  const C = { name, root, J, P, dim, face, meshes, k, hs: HS, eyeR: re, lipW, hands, ankleH, hipBase, style: style.name };
  C.shoulder0 = { L: J.shoulderL.position.clone(), R: J.shoulderR.position.clone() };
  C.setHand = (side, state) => setHand(C, side, state);
  C.lens = { upper: dim.upper, fore: dim.fore, thigh: dim.thigh, shin: dim.shin, hand: 0.1 * hsc };
  C.setFace = (f = {}) => setFace(C, f);
  setFace(C, {});
  return C;
}

// face parameters: blink 0..1, wide 0..1, squint 0..1, lookYaw/lookPitch (deg), browUp -1..1, browIn -1..1 (inner ends up),
// smile -1..1, open 0..1, mouthWide -1..1
export function setFace(C, f) {
  const blink = clamp(f.blink ?? 0, 0, 1), wide = clamp(f.wide ?? 0, 0, 1), squint = clamp(f.squint ?? 0, 0, 1);
  const lidAngle = lerp(-62, 84, Math.max(blink, squint * 0.42)) - wide * 20;
  for (const lid of C.face.lids) lid.rotation.x = lidAngle * D2R;
  const yaw = clamp(f.lookYaw ?? 0, -32, 32), pitch = clamp(f.lookPitch ?? 0, -25, 25);
  for (const e of C.face.eyes) e.rotation.set(pitch * D2R, yaw * D2R, 0, 'YXZ');
  const up = clamp(f.browUp ?? 0, -1, 1), inn = clamp(f.browIn ?? 0, -1, 1);
  for (const b of C.face.brows) {
    b.g.position.y = b.y0 + up * 0.009 * C.hs - Math.max(0, -inn) * 0.003 * C.hs;
    b.g.rotation.z = -b.sx * inn * 0.32;
  }
  const smile = clamp(f.smile ?? 0, -1, 1), open = clamp(f.open ?? 0, 0, 1), mw = clamp(f.mouthWide ?? 0, -1, 1);
  const key = smile.toFixed(2) + open.toFixed(2) + mw.toFixed(2);
  const m = C.face.mouth;
  if (key !== C.face.lastMouth) {
    const sep = open * 0.021 * C.hs;
    const w = 1 + 0.25 * mw + 0.12 * Math.max(0, smile) - 0.25 * open * (1 - Math.max(0, mw));
    m.setLip(m.lipU, smile * (1 - open * 0.6), sep * 0.45, w);
    m.setLip(m.lipL, smile * (1 - open * 0.3) - open * 0.6, -sep * 0.55, w * (1 - open * 0.12));
    C.face.lastMouth = key;
  }
  const o = Math.max(open, 0.0001);
  m.cavity.scale.set(C.lipW * (0.82 + 0.2 * mw + 0.1 * Math.max(0, smile)), 0.0015 * C.hs + 0.019 * C.hs * o, 0.009 * C.hs);
  m.cavity.position.y = -0.0012 * C.hs * o;
  m.cavity.visible = open > 0.02;
  m.teeth.visible = open > 0.12; m.teeth.position.set(0, 0.006 * C.hs * o, -0.002 * C.hs);
  m.tongue.visible = open > 0.3; m.tongue.position.set(0, -0.009 * C.hs * o, -0.004 * C.hs);
}

// hand shapes: 'open' | 'fist' | 'point'
export function setHand(C, side, state = 'open') {
  const h = C.hands[side]; if (!h || h.state === state) return; h.state = state;
  if (state === 'open') { h.fingers.position.copy(h.pos); h.fingers.scale.copy(h.scl); h.fingers.rotation.x = h.rot; h.index.visible = false; }
  else {
    h.fingers.position.set(0, -0.068 * h.hsc, 0.012 * h.hsc); h.fingers.scale.set(0.017 * h.hsc, 0.026 * h.hsc, 0.033 * h.hsc); h.fingers.rotation.x = 0.5;
    h.index.visible = state === 'point';
  }
}

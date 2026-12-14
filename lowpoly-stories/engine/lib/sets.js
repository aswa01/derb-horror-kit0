// Low-Poly Stories - environments ("sets") and props, built from few-polygon primitives (faceted look).
// The action happens around the origin; the default camera looks from +Z toward -Z, so backdrops sit at negative Z.
import * as THREE from 'three';
import { rng, clamp } from './core.js';

export const SET_NAMES = ['studio', 'street', 'room', 'village', 'desert', 'forest', 'souk', 'night-street', 'cemetery', 'oldhouse', 'field', 'road', 'cave'];
export const PROP_NAMES = ['table', 'chair', 'stool', 'box', 'chest', 'crate', 'phone', 'cup', 'teaGlass', 'teapot', 'lantern', 'tree', 'palm', 'bush', 'rock', 'car', 'bench', 'lamp', 'sign', 'ball', 'book', 'sword', 'bag', 'pot', 'well', 'door', 'fence', 'bed', 'tv', 'laptop', 'plant', 'rug', 'stall', 'sofa', 'coin', 'key', 'cactus', 'camel', 'moon', 'deadTree', 'grave', 'candle', 'ghost', 'shadowFigure', 'crow', 'campfire', 'oldHouse', 'coffin', 'torch', 'grass'];

function mesh(S, geo, role, hex, parent, pos = [0, 0, 0], rot = [0, 0, 0], scl = [1, 1, 1], o = {}) {
  const m = new THREE.Mesh(geo, S.mat(role, hex, o.extra || {}));
  m.position.set(...pos); m.rotation.set(...rot); m.scale.set(...scl);
  m.castShadow = o.cast ?? true; m.receiveShadow = o.receive ?? true;
  parent.add(m);
  return m;
}
const box = (w, h, d, seg = 1) => new THREE.BoxGeometry(w, h, d, seg, seg, seg);
const rbox = (w, h, d, r = 0.08) => { // rounded box via RoundedBox-like sphere projection
  const g = new THREE.BoxGeometry(w, h, d, 2, 2, 2); const p = g.attributes.position;
  const hx = w / 2 - r, hy = h / 2 - r, hz = d / 2 - r; const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.set(p.getX(i), p.getY(i), p.getZ(i));
    const c = new THREE.Vector3(clamp(v.x, -hx, hx), clamp(v.y, -hy, hy), clamp(v.z, -hz, hz));
    const d2 = v.clone().sub(c); if (d2.lengthSq() > 1e-12) { d2.setLength(r); v.copy(c).add(d2); }
    p.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals(); return g;
};
const lpCyl = (a, b, h, s = 16, ...rest) => new THREE.CylinderGeometry(a, b, h, Math.max(5, Math.round(s * 0.4)), ...rest);
const lpCone = (r, h, s = 8, ...rest) => new THREE.ConeGeometry(r, h, Math.max(4, Math.round(s * 0.7)), ...rest);
const lpTorus = (r, t, rs = 8, ts = 16, arc) => new THREE.TorusGeometry(r, t, Math.max(4, Math.round(rs * 0.5)), Math.max(6, Math.round(ts * 0.45)), arc);
const lpSphere = (r, a = 20, b = 14, ...rest) => new THREE.SphereGeometry(r, Math.max(6, Math.round(a * 0.4)), Math.max(4, Math.round(b * 0.4)), ...rest);
const cyl = (r0, r1, h, s = 20) => lpCyl(r0, r1, h, s);
const sph = (r, a = 20, b = 14) => lpSphere(r, a, b);
const ico = (r, d = 0) => new THREE.IcosahedronGeometry(r, d);

function textTexture(text, { w = 512, h = 256, bg = '#f2e6c9', fg = '#2a1d12', font = 'Cairo', size = 110 } = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d');
  x.fillStyle = bg; x.fillRect(0, 0, w, h);
  x.fillStyle = fg; x.font = `900 ${size}px ${font}, sans-serif`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.direction = 'rtl';
  x.fillText(text, w / 2, h / 2 + size * 0.08);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

// ---------------- props ----------------
export function makeProp(S, type, o = {}) {
  const g = new THREE.Group(); g.name = 'prop:' + type;
  const c = o.color;
  switch (type) {
    case 'table': {
      const top = c || '#9b6b43';
      mesh(S, rbox(1.2, 0.06, 0.75, 0.02), 'wood', top, g, [0, 0.74, 0]);
      for (const [x, z] of [[0.52, 0.3], [-0.52, 0.3], [0.52, -0.3], [-0.52, -0.3]]) mesh(S, cyl(0.03, 0.025, 0.72, 10), 'wood', top, g, [x, 0.36, z]);
      break;
    }
    case 'chair': case 'stool': {
      const w = c || '#7c5233';
      mesh(S, rbox(0.46, 0.05, 0.44, 0.015), 'wood', w, g, [0, 0.46, 0]);
      for (const [x, z] of [[0.19, 0.18], [-0.19, 0.18], [0.19, -0.18], [-0.19, -0.18]]) mesh(S, cyl(0.022, 0.02, 0.46, 8), 'wood', w, g, [x, 0.23, z]);
      if (type === 'chair') { mesh(S, rbox(0.46, 0.5, 0.04, 0.015), 'wood', w, g, [0, 0.74, -0.2]); }
      break;
    }
    case 'sofa': {
      const w = c || '#5a6f8f';
      mesh(S, rbox(1.9, 0.42, 0.85, 0.1), 'cloth', w, g, [0, 0.25, 0]);
      mesh(S, rbox(1.9, 0.6, 0.22, 0.1), 'cloth', w, g, [0, 0.58, -0.33]);
      for (const x of [-0.92, 0.92]) mesh(S, rbox(0.2, 0.55, 0.85, 0.08), 'cloth', w, g, [x, 0.36, 0]);
      for (const x of [-0.45, 0.45]) mesh(S, rbox(0.85, 0.16, 0.62, 0.07), 'cloth', '#e8e1d4', g, [x, 0.52, 0.06]);
      break;
    }
    case 'box': case 'crate': {
      const s = o.size || 0.5;
      mesh(S, rbox(s, s, s, 0.02), 'wood', c || (type === 'crate' ? '#a77b4a' : '#c9a06b'), g, [0, s / 2, 0]);
      if (type === 'crate') for (const y of [0.15, 0.85]) mesh(S, box(s * 1.02, s * 0.08, s * 1.02), 'wood', '#7b5633', g, [0, s * y, 0]);
      break;
    }
    case 'chest': {
      const w = c || '#7a4a26';
      mesh(S, rbox(0.8, 0.42, 0.5, 0.03), 'wood', w, g, [0, 0.21, 0]);
      const lid = new THREE.Group(); lid.position.set(0, 0.42, -0.25); g.add(lid); g.userData.lid = lid;
      mesh(S, lpCyl(0.25, 0.25, 0.8, 20, 1, false, 0, Math.PI), 'wood', w, lid, [0, 0, 0.25], [0, 0, Math.PI / 2], [1, 0.75, 1]);
      for (const x of [-0.3, 0.3]) mesh(S, box(0.06, 0.44, 0.52), 'gold', '#d4a537', g, [x, 0.21, 0]);
      mesh(S, box(0.12, 0.12, 0.04), 'gold', '#d4a537', g, [0, 0.38, 0.26]);
      mesh(S, sph(0.3, 20, 10), 'gold', '#f2c94c', g, [0, 0.42, 0], [0, 0, 0], [1.2, 0.22, 0.72], {});
      for (let i = 0; i < 7; i++) mesh(S, cyl(0.045, 0.045, 0.012, 14), 'gold', '#ffd75e', g, [(i - 3) * 0.08, 0.475 + (i % 2) * 0.01, ((i * 37) % 5 - 2) * 0.04], [0.5 * (i % 3), i, 0.3], [1, 1, 1], {});
      if (o.open) { lid.rotation.x = -1.6; for (let i = 0; i < 18; i++) mesh(S, cyl(0.05, 0.05, 0.012, 14), 'gold', '#f2c94c', g, [(i % 6 - 2.5) * 0.11, 0.42 + (i % 3) * 0.02, (Math.floor(i / 6) - 1) * 0.12], [0.3 * (i % 2), 0, 0.2]); }
      break;
    }
    case 'phone': {
      mesh(S, rbox(0.075, 0.15, 0.011, 0.008), 'prop', c || '#1d1f24', g, [0, 0, 0], [0, 0, 0], [1, 1, 1]);
      mesh(S, box(0.064, 0.132, 0.002), 'emissive', o.screen || '#8fd3ff', g, [0, 0, 0.0065], [0, 0, 0], [1, 1, 1], {});
      break;
    }
    case 'cup': case 'teaGlass': {
      if (type === 'teaGlass') { mesh(S, cyl(0.032, 0.026, 0.09, 16), 'glass', '#f5e9c8', g, [0, 0.045, 0]); mesh(S, cyl(0.03, 0.025, 0.06, 16), 'prop', '#b8742c', g, [0, 0.03, 0], [0, 0, 0], [1, 1, 1], {}); }
      else { mesh(S, cyl(0.045, 0.038, 0.1, 18), 'prop', c || '#f1ede6', g, [0, 0.05, 0]); mesh(S, lpTorus(0.025, 0.008, 8, 16), 'prop', c || '#f1ede6', g, [0.05, 0.055, 0], [0, 0, 0]); }
      break;
    }
    case 'teapot': {
      const m = c || '#c9ccd1';
      mesh(S, sph(0.1, 20, 14), 'metal', m, g, [0, 0.1, 0], [0, 0, 0], [1, 0.85, 1]);
      mesh(S, cyl(0.03, 0.06, 0.08, 14), 'metal', m, g, [0, 0.2, 0]);
      mesh(S, sph(0.025), 'metal', m, g, [0, 0.25, 0]);
      mesh(S, cyl(0.012, 0.022, 0.16, 10), 'metal', m, g, [0.13, 0.14, 0], [0, 0, -0.9]);
      mesh(S, lpTorus(0.06, 0.01, 8, 18, Math.PI), 'metal', m, g, [-0.1, 0.13, 0], [0, 0, Math.PI / 2]);
      break;
    }
    case 'lantern': {
      const m = c || '#b8862f';
      mesh(S, cyl(0.07, 0.09, 0.22, 8), 'glass', '#ffd58a', g, [0, 0.13, 0]);
      mesh(S, sph(0.05), 'emissive', '#ffcf73', g, [0, 0.13, 0], [0, 0, 0], [1, 1, 1], { cast: false });
      mesh(S, lpCone(0.1, 0.12, 8), 'metal', m, g, [0, 0.3, 0]);
      mesh(S, cyl(0.1, 0.1, 0.02, 8), 'metal', m, g, [0, 0.02, 0]);
      if (o.light !== false) { const pl = new THREE.PointLight('#ffb65c', 1.2, 4, 2); pl.position.set(0, 0.15, 0); g.add(pl); }
      break;
    }
    case 'tree': {
      const h = o.height || 3.2;
      mesh(S, cyl(0.11, 0.17, h * 0.5, 10), 'wood', '#6b4a2f', g, [0, h * 0.25, 0]);
      const leaf = c || '#4f8a3c';
      const R = rng((o.seed || 3) * 31);
      for (let i = 0; i < 4; i++) mesh(S, ico(h * (0.22 + R() * 0.08), 0), 'leaf', leaf, g, [(R() - 0.5) * h * 0.25, h * (0.58 + R() * 0.25), (R() - 0.5) * h * 0.25], [R() * 3, R() * 3, 0]);
      break;
    }
    case 'palm': {
      const h = o.height || 4.5;
      const trunk = new THREE.Group(); g.add(trunk);
      for (let i = 0; i < 9; i++) mesh(S, cyl(0.12 - i * 0.004, 0.14 - i * 0.004, h / 9 + 0.02, 9), 'wood', '#8a6a45', trunk, [Math.sin(i * 0.2) * 0.12 * i / 9, (i + 0.5) * h / 9, 0], [0, i * 0.4, Math.sin(i * 0.2) * 0.04]);
      for (let k = 0; k < 9; k++) {
        const a = k / 9 * Math.PI * 2;
        const fr = new THREE.Group(); fr.position.set(0.1, h, 0); fr.rotation.set(0, a, 0); g.add(fr);
        mesh(S, lpCone(0.22, 1.9, 4, 1), 'leaf', c || '#5c8f34', fr, [0, -0.2, 0.85], [Math.PI / 2 + 0.35, 0, 0], [1, 1, 0.12]);
      }
      break;
    }
    case 'bush': { const R = rng((o.seed || 2) * 17); for (let i = 0; i < 3; i++) mesh(S, ico(0.34 + R() * 0.15, 0), 'leaf', c || '#4b7f38', g, [(R() - 0.5) * 0.6, 0.25 + R() * 0.15, (R() - 0.5) * 0.5], [R() * 3, R() * 3, 0]); break; }
    case 'cactus': { const m = c || '#5f8f4a'; mesh(S, cyl(0.16, 0.18, 1.6, 12), 'leaf', m, g, [0, 0.8, 0]); mesh(S, sph(0.16), 'leaf', m, g, [0, 1.6, 0]); for (const sx of [-1, 1]) { mesh(S, cyl(0.09, 0.1, 0.5, 10), 'leaf', m, g, [sx * 0.3, 1.0, 0]); mesh(S, cyl(0.09, 0.09, 0.3, 10), 'leaf', m, g, [sx * 0.2, 0.8, 0], [0, 0, sx * 1.57]); } break; }
    case 'rock': { const R = rng((o.seed || 5) * 13); const s = o.size || 0.6; const geo = new THREE.DodecahedronGeometry(s, 0); const p = geo.attributes.position; for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) * (0.8 + R() * 0.3), p.getY(i) * (0.55 + R() * 0.2), p.getZ(i) * (0.8 + R() * 0.3)); geo.computeVertexNormals(); mesh(S, geo, 'stone', c || '#8d8579', g, [0, s * 0.35, 0]); break; }
    case 'car': {
      const m = c || '#c0392b';
      mesh(S, rbox(1.8, 0.55, 4.0, 0.18), 'metal', m, g, [0, 0.55, 0], [0, 0, 0], [1, 1, 1], { extra: { metalness: 0.3, roughness: 0.35 } });
      mesh(S, rbox(1.55, 0.5, 2.0, 0.18), 'metal', m, g, [0, 1.0, -0.2], [0, 0, 0], [1, 1, 1], { extra: { metalness: 0.3, roughness: 0.35 } });
      mesh(S, box(1.5, 0.4, 1.9), 'glass', '#9fc3d6', g, [0, 1.02, -0.2], [0, 0, 0], [1.04, 1, 1.03], {});
      for (const [x, z] of [[0.82, 1.25], [-0.82, 1.25], [0.82, -1.25], [-0.82, -1.25]]) mesh(S, cyl(0.34, 0.34, 0.25, 18), 'prop', '#1c1c1c', g, [x, 0.34, z], [0, 0, Math.PI / 2]);
      for (const x of [0.6, -0.6]) mesh(S, sph(0.1), 'emissive', '#fff6d5', g, [x, 0.62, 2.0], [0, 0, 0], [1, 0.7, 0.3], {});
      break;
    }
    case 'bench': { const w = c || '#8b5a2b'; for (const z of [-0.1, 0.1]) mesh(S, box(1.6, 0.05, 0.16), 'wood', w, g, [0, 0.45, z]); mesh(S, box(1.6, 0.3, 0.05), 'wood', w, g, [0, 0.72, -0.2]); for (const x of [-0.7, 0.7]) mesh(S, box(0.06, 0.45, 0.4), 'metal', '#2b2b2b', g, [x, 0.22, 0]); break; }
    case 'lamp': { mesh(S, cyl(0.05, 0.08, 3.6, 10), 'metal', c || '#2d3238', g, [0, 1.8, 0]); mesh(S, box(0.5, 0.06, 0.12), 'metal', c || '#2d3238', g, [0.22, 3.55, 0]); mesh(S, sph(0.13), o.on ? 'emissive' : 'glass', '#fff1c4', g, [0.42, 3.45, 0], [0, 0, 0], [1, 0.7, 1], {}); if (o.on) { const pl = new THREE.PointLight('#ffd58f', 2.5, 8, 2); pl.position.set(0.42, 3.3, 0); g.add(pl); } break; }
    case 'sign': {
      const tex = textTexture(o.text || 'مرحبا', { bg: o.bg || '#f2e6c9', fg: o.fg || '#2a1d12' });
      mesh(S, cyl(0.035, 0.035, 1.5, 8), 'wood', '#6b4a2f', g, [0, 0.75, 0]);
      const board = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 0.55), new THREE.MeshBasicMaterial({ map: tex })); board.position.set(0, 1.45, 0.04); g.add(board);
      mesh(S, box(1.16, 0.6, 0.05), 'wood', '#7a5333', g, [0, 1.45, 0]);
      break;
    }
    case 'ball': mesh(S, sph(o.size || 0.11, 20, 14), 'prop', c || '#e74c3c', g, [0, o.size || 0.11, 0]); break;
    case 'book': mesh(S, rbox(0.17, 0.035, 0.24, 0.006), 'prop', c || '#2e5aa8', g, [0, 0.018, 0]); mesh(S, box(0.16, 0.028, 0.232), 'prop', '#f4efe3', g, [0.006, 0.018, 0], [0, 0, 0], [1, 1, 1], {}); break;
    case 'sword': mesh(S, box(0.05, 0.8, 0.008), 'metal', '#d9dde2', g, [0, 0.5, 0]); mesh(S, box(0.22, 0.03, 0.04), 'gold', '#c99a2e', g, [0, 0.09, 0]); mesh(S, cyl(0.016, 0.016, 0.15, 8), 'wood', '#3b2a1c', g, [0, 0, 0]); break;
    case 'bag': mesh(S, rbox(0.34, 0.4, 0.18, 0.06), 'cloth', c || '#8a5a2b', g, [0, 0.2, 0]); mesh(S, lpTorus(0.1, 0.012, 8, 16, Math.PI), 'cloth', '#5b3a1b', g, [0, 0.4, 0]); break;
    case 'pot': { const pts = [[0.001, 0], [0.18, 0.02], [0.27, 0.22], [0.22, 0.45], [0.12, 0.55], [0.14, 0.62], [0.001, 0.62]].map(([r, y]) => new THREE.Vector2(r, y)); mesh(S, new THREE.LatheGeometry(pts, 8), 'stone', c || '#b5653a', g); break; }
    case 'well': { mesh(S, cyl(0.75, 0.8, 0.8, 20), 'stone', c || '#b8a07e', g, [0, 0.4, 0]); mesh(S, cyl(0.62, 0.62, 0.82, 20), 'prop', '#2a2520', g, [0, 0.42, 0], [0, 0, 0], [1, 1, 1], {}); for (const x of [-0.7, 0.7]) mesh(S, box(0.1, 1.5, 0.1), 'wood', '#6b4a2f', g, [x, 1.1, 0]); mesh(S, cyl(0.05, 0.05, 1.5, 8), 'wood', '#6b4a2f', g, [0, 1.75, 0], [0, 0, Math.PI / 2]); break; }
    case 'door': { mesh(S, rbox(1.0, 2.1, 0.08, 0.02), 'wood', c || '#2f6f8f', g, [0, 1.05, 0]); mesh(S, sph(0.04), 'gold', '#d4a537', g, [0.38, 1.0, 0.06]); break; }
    case 'fence': for (let i = -3; i <= 3; i++) { mesh(S, box(0.08, 1, 0.06), 'wood', c || '#b08a5f', g, [i * 0.4, 0.5, 0]); } mesh(S, box(2.6, 0.06, 0.05), 'wood', c || '#b08a5f', g, [0, 0.75, 0.04]); mesh(S, box(2.6, 0.06, 0.05), 'wood', c || '#b08a5f', g, [0, 0.35, 0.04]); break;
    case 'bed': mesh(S, rbox(1.5, 0.35, 2.1, 0.06), 'wood', '#8a5f3d', g, [0, 0.2, 0]); mesh(S, rbox(1.45, 0.18, 2.0, 0.08), 'cloth', c || '#f0ebe1', g, [0, 0.45, 0]); mesh(S, rbox(0.6, 0.12, 0.35, 0.05), 'cloth', '#ffffff', g, [0, 0.58, -0.75]); mesh(S, rbox(1.5, 0.9, 0.08, 0.03), 'wood', '#8a5f3d', g, [0, 0.55, -1.05]); break;
    case 'tv': mesh(S, rbox(1.3, 0.76, 0.06, 0.02), 'prop', '#151515', g, [0, 1.2, 0]); mesh(S, box(1.2, 0.66, 0.01), 'emissive', o.screen || '#3a6ea5', g, [0, 1.2, 0.035], [0, 0, 0], [1, 1, 1], {}); break;
    case 'laptop': mesh(S, rbox(0.34, 0.02, 0.24, 0.006), 'metal', c || '#9aa0a8', g, [0, 0.01, 0]); { const s = new THREE.Group(); s.position.set(0, 0.02, -0.12); s.rotation.x = -1.85; g.add(s); mesh(S, rbox(0.34, 0.24, 0.012, 0.006), 'metal', c || '#9aa0a8', s, [0, 0.12, 0]); mesh(S, box(0.31, 0.2, 0.002), 'emissive', '#9fd0ff', s, [0, 0.12, 0.007], [0, 0, 0], [1, 1, 1], {}); } break;
    case 'plant': mesh(S, cyl(0.16, 0.12, 0.3, 14), 'stone', '#c26a3d', g, [0, 0.15, 0]); for (let i = 0; i < 6; i++) mesh(S, lpCone(0.06, 0.6, 6), 'leaf', c || '#3f8a46', g, [Math.cos(i) * 0.06, 0.55, Math.sin(i) * 0.06], [Math.cos(i * 2.1) * 0.4, 0, Math.sin(i * 2.1) * 0.4]); break;
    case 'rug': mesh(S, rbox(o.w || 2.6, 0.012, o.d || 1.8, 0.005), 'cloth', c || '#a8322d', g, [0, 0.006, 0], [0, 0, 0], [1, 1, 1], { cast: false }); mesh(S, rbox((o.w || 2.6) - 0.3, 0.014, (o.d || 1.8) - 0.3, 0.005), 'cloth', '#e0b25a', g, [0, 0.007, 0], [0, 0, 0], [1, 1, 1], { cast: false }); mesh(S, rbox((o.w || 2.6) - 0.5, 0.016, (o.d || 1.8) - 0.5, 0.005), 'cloth', c || '#a8322d', g, [0, 0.008, 0], [0, 0, 0], [1, 1, 1], { cast: false }); break;
    case 'stall': { const w = c || '#c0392b'; mesh(S, rbox(2.2, 0.9, 0.9, 0.03), 'wood', '#8a5f3d', g, [0, 0.45, 0]); for (const x of [-1.05, 1.05]) mesh(S, cyl(0.04, 0.04, 2.3, 8), 'wood', '#6b4a2f', g, [x, 1.15, 0.4]); for (let i = 0; i < 6; i++) mesh(S, box(0.37, 0.04, 1.3), 'cloth', i % 2 ? w : '#f3ead7', g, [-0.92 + i * 0.37, 2.25, 0.0], [0.25, 0, 0]); const R = rng(9); for (let i = 0; i < 10; i++) mesh(S, sph(0.08), 'prop', ['#e67e22', '#f1c40f', '#27ae60', '#c0392b'][i % 4], g, [-0.8 + (i % 5) * 0.4, 0.95, -0.15 + Math.floor(i / 5) * 0.3]); break; }
    case 'coin': mesh(S, cyl(0.05, 0.05, 0.01, 18), 'gold', '#f2c94c', g, [0, 0.005, 0], [Math.PI / 2, 0, 0]); break;
    case 'key': mesh(S, lpTorus(0.025, 0.007, 8, 16), 'gold', '#d4a537', g, [0, 0.08, 0]); mesh(S, box(0.01, 0.09, 0.006), 'gold', '#d4a537', g, [0, 0.02, 0]); mesh(S, box(0.025, 0.01, 0.006), 'gold', '#d4a537', g, [0.012, -0.015, 0]); break;
    case 'camel': {
      const m = c || '#c79a5b';
      mesh(S, sph(0.6, 18, 12), 'cloth', m, g, [0, 1.45, 0], [0, 0, 0], [0.75, 0.6, 1.3]);
      mesh(S, sph(0.4, 14, 10), 'cloth', m, g, [0, 1.85, -0.1]);
      mesh(S, cyl(0.12, 0.16, 0.9, 10), 'cloth', m, g, [0, 1.85, 0.95], [-0.7, 0, 0]);
      mesh(S, sph(0.18, 12, 10), 'cloth', m, g, [0, 2.2, 1.25], [0, 0, 0], [0.8, 0.8, 1.4]);
      for (const [x, z] of [[0.25, 0.5], [-0.25, 0.5], [0.25, -0.5], [-0.25, -0.5]]) mesh(S, cyl(0.07, 0.06, 1.2, 8), 'cloth', m, g, [x, 0.6, z]);
      break;
    }
    case 'moon': mesh(S, sph(o.size || 2.5, 24, 18), 'emissive', '#f4f1dc', g, [0, 0, 0], [0, 0, 0], [1, 1, 1], { cast: false, receive: false }); break;
    case 'deadTree': {
      const h = o.height || 3.4, R = rng((o.seed || 4) * 29), bark = c || '#3d3128';
      mesh(S, lpCyl(0.09, 0.2, h * 0.62, 7), 'wood', bark, g, [0, h * 0.31, 0], [0, 0, (R() - 0.5) * 0.12]);
      const branch = (par, len, r, depth, y, rz, ry) => {
        const b = new THREE.Group(); b.position.set(0, y, 0); b.rotation.set(0, ry, rz); par.add(b);
        mesh(S, lpCyl(r * 0.45, r, len, 6), 'wood', bark, b, [0, len / 2, 0]);
        if (depth > 0) for (let k = 0; k < 2; k++) branch(b, len * 0.62, r * 0.6, depth - 1, len * (0.75 + R() * 0.2), (k ? 1 : -1) * (0.45 + R() * 0.35), R() * 6.28);
      };
      for (let k = 0; k < 4; k++) branch(g, h * 0.38, 0.07, 2, h * (0.45 + k * 0.08), (k % 2 ? 1 : -1) * (0.5 + R() * 0.4), k * 1.7 + R());
      break;
    }
    case 'grave': {
      const st = c || '#8f8a83';
      mesh(S, rbox(0.55, 0.75, 0.12, 0.05), 'stone', st, g, [0, 0.36, 0], [(o.tilt ?? 0.06), 0, (o.lean ?? 0.04)]);
      mesh(S, lpCyl(0.275, 0.275, 0.12, 10, 1, false, 0, Math.PI), 'stone', st, g, [0, 0.73, 0], [Math.PI / 2, 0, Math.PI / 2], [1, 1, 1]);
      mesh(S, rbox(0.7, 0.16, 1.5, 0.06), 'ground', o.soil || '#4d4034', g, [0, 0.06, 0.85]);
      break;
    }
    case 'candle': {
      mesh(S, lpCyl(0.03, 0.032, o.h || 0.18, 8), 'prop', c || '#efe6cf', g, [0, (o.h || 0.18) / 2, 0]);
      mesh(S, lpCone(0.018, 0.06, 5), 'emissive', '#ffc35a', g, [0, (o.h || 0.18) + 0.035, 0], [0, 0, 0], [1, 1, 1], { cast: false });
      if (o.light !== false) { const pl = new THREE.PointLight('#ffb347', o.intensity ?? 0.9, 3.5, 2); pl.position.set(0, (o.h || 0.18) + 0.1, 0); g.add(pl); }
      break;
    }
    case 'torch': {
      mesh(S, lpCyl(0.035, 0.045, 0.9, 6), 'wood', '#4a3423', g, [0, 0.45, 0]);
      mesh(S, lpCone(0.09, 0.28, 5), 'emissive', '#ff9a3c', g, [0, 1.02, 0], [0, 0, 0], [1, 1, 1], { cast: false });
      mesh(S, lpCone(0.05, 0.2, 5), 'emissive', '#ffe08a', g, [0, 1.0, 0], [0, 0.6, 0], [1, 1, 1], { cast: false });
      if (o.light !== false) { const pl = new THREE.PointLight('#ff9a3c', o.intensity ?? 2.2, 7, 1.8); pl.position.set(0, 1.15, 0); g.add(pl); }
      break;
    }
    case 'campfire': {
      for (let k = 0; k < 5; k++) mesh(S, lpCyl(0.05, 0.06, 0.7, 6), 'wood', '#4a3423', g, [0, 0.08, 0], [Math.PI / 2, k * 1.26, 0.25]);
      for (let k = 0; k < 6; k++) mesh(S, ico(0.11, 0), 'stone', '#6d665e', g, [Math.cos(k) * 0.42, 0.05, Math.sin(k) * 0.42]);
      mesh(S, lpCone(0.22, 0.55, 6), 'emissive', '#ff7a1a', g, [0, 0.32, 0], [0, 0, 0], [1, 1, 1], { cast: false });
      mesh(S, lpCone(0.12, 0.4, 5), 'emissive', '#ffd36b', g, [0, 0.3, 0], [0, 0.5, 0], [1, 1, 1], { cast: false });
      if (o.light !== false) { const pl = new THREE.PointLight('#ff8a2a', o.intensity ?? 3, 9, 1.6); pl.position.set(0, 0.7, 0); g.add(pl); }
      break;
    }
    case 'ghost': {
      const col = c || '#eef3f8';
      const pts = [[0.001, 1.9], [0.16, 1.86], [0.2, 1.7], [0.18, 1.5], [0.27, 1.3], [0.33, 0.8], [0.4, 0.25], [0.46, 0.05]].map(([r, y]) => new THREE.Vector2(r, y)).reverse();
      const body = mesh(S, new THREE.LatheGeometry(pts, 9), 'cloth', col, g, [0, 0, 0], [0, 0, 0], [1, 1, 1], { extra: { glow: o.glow || '#9fb7d6', glowIntensity: 0.35, side: 'double' } });
      body.material.transparent = true; body.material.opacity = o.opacity ?? 0.85;
      for (const sx of [-1, 1]) mesh(S, lpSphere(0.035, 8, 6), 'emissive', o.eyes || '#101418', g, [sx * 0.07, 1.68, 0.16], [0, 0, 0], [1, 1.4, 0.6], { cast: false });
      if (o.hair !== false) mesh(S, lpCyl(0.2, 0.26, 0.9, 8), 'hair', o.hairColor || '#0e0d10', g, [0, 1.4, -0.06], [0.08, 0, 0]);
      g.userData.float = o.float ?? 0.12;
      break;
    }
    case 'shadowFigure': {
      const col = c || '#0c0b10';
      const pts = [[0.001, 2.15], [0.17, 2.1], [0.22, 1.9], [0.2, 1.7], [0.3, 1.5], [0.34, 0.9], [0.4, 0.1], [0.42, 0.0]].map(([r, y]) => new THREE.Vector2(r, y)).reverse();
      mesh(S, new THREE.LatheGeometry(pts, 8), 'cloth', col, g, [0, 0, 0], [0, 0, 0], [1, (o.height || 2.15) / 2.15, 0.85], { extra: { side: 'double' } });
      mesh(S, lpSphere(0.26, 10, 8, 0, Math.PI * 2, 0, Math.PI * 0.6), 'cloth', col, g, [0, 1.92, -0.03], [-0.2, 0, 0], [1, 1.1, 1], { extra: { side: 'double' } });
      for (const sx of [-1, 1]) mesh(S, lpSphere(0.03, 8, 6), 'emissive', o.eyes || '#ff2a1a', g, [sx * 0.075, 1.86, 0.17], [0, 0, 0], [1.4, 0.8, 0.6], { cast: false });
      if (o.light !== false) { const pl = new THREE.PointLight(o.eyes || '#ff2a1a', 0.6, 2.2, 2); pl.position.set(0, 1.86, 0.3); g.add(pl); }
      break;
    }
    case 'crow': {
      const k = c || '#121214';
      mesh(S, ico(0.09, 0), 'cloth', k, g, [0, 0.12, 0], [0, 0, 0], [0.8, 0.8, 1.4]);
      mesh(S, ico(0.055, 0), 'cloth', k, g, [0, 0.2, 0.1]);
      mesh(S, lpCone(0.02, 0.08, 4), 'prop', '#2a2a2a', g, [0, 0.2, 0.17], [Math.PI / 2, 0, 0]);
      for (const sx of [-1, 1]) mesh(S, lpCone(0.06, 0.2, 3), 'cloth', k, g, [sx * 0.07, 0.13, -0.04], [-1.2, 0, sx * 0.3]);
      mesh(S, lpCone(0.05, 0.16, 3), 'cloth', k, g, [0, 0.1, -0.17], [-1.9, 0, 0]);
      for (const sx of [-1, 1]) mesh(S, lpSphere(0.012, 6, 4), 'emissive', '#ffd34d', g, [sx * 0.03, 0.22, 0.14], [0, 0, 0], [1, 1, 1], { cast: false });
      break;
    }
    case 'oldHouse': {
      const w = o.w || 5, h = o.h || 3.4, d = o.d || 4.5, col = c || '#8b7d6b';
      mesh(S, box(w, h, d), 'wall', col, g, [0, h / 2, 0], [0, 0, 0.012]).userData.block = true;
      mesh(S, lpCone(Math.hypot(w, d) * 0.55, 1.6, 4), 'wood', '#4a3a2e', g, [0, h + 0.75, 0], [0, Math.PI / 4, 0], [1, 1, d / w]);
      mesh(S, box(0.95, 1.9, 0.08), 'wood', '#2e2219', g, [-w * 0.15, 0.95, d / 2 + 0.03], [0, 0.35, 0]);
      for (const x of [w * 0.22, -w * 0.38]) { mesh(S, box(0.8, 0.7, 0.06), o.lit ? 'emissive' : 'prop', o.lit ? '#ffb85c' : '#101012', g, [x, h * 0.62, d / 2 + 0.02]); mesh(S, box(0.95, 0.08, 0.1), 'wood', '#3a2c22', g, [x, h * 0.62 - 0.4, d / 2 + 0.05], [0, 0, 0.2]); }
      break;
    }
    case 'coffin': {
      const col = c || '#3b2a1f';
      const sh = new THREE.Shape(); sh.moveTo(-0.22, -0.95); sh.lineTo(0.22, -0.95); sh.lineTo(0.32, 0.45); sh.lineTo(0.2, 0.95); sh.lineTo(-0.2, 0.95); sh.lineTo(-0.32, 0.45); sh.closePath();
      const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.4, bevelEnabled: false }); geo.rotateX(-Math.PI / 2);
      mesh(S, geo, 'wood', col, g, [0, 0, 0]);
      break;
    }
    case 'grass': {
      const R = rng((o.seed || 6) * 11);
      for (let k = 0; k < (o.n || 7); k++) mesh(S, lpCone(0.05, 0.35 + R() * 0.3, 3), 'leaf', c || '#5d7a3a', g, [(R() - 0.5) * 0.5, 0.15, (R() - 0.5) * 0.5], [(R() - 0.5) * 0.5, R() * 3, (R() - 0.5) * 0.5]);
      break;
    }
    default: mesh(S, rbox(0.4, 0.4, 0.4, 0.05), 'prop', c || '#cccccc', g, [0, 0.2, 0]);
  }
  if (o.at) g.position.set(o.at[0], o.y ?? 0, o.at[1]);
  if (o.rot) g.rotation.y = o.rot * Math.PI / 180;
  if (o.scale) g.scale.setScalar(o.scale);
  return g;
}

// ---------------- sets ----------------
const TIME = {
  day: {},
  sunset: { sky: ['#f39c5a', '#fbd7a5'], key: '#ffb36b', keyI: 0.85, hemi: 0.75, dir: [-0.9, 0.35, 0.3] },
  night: { sky: ['#060914', '#1c2a4a'], key: '#9db6ff', keyI: 0.8, hemi: 0.6, dir: [0.4, 0.8, 0.5], fog: { density: 0.028 }, fogColor: '#17223b' },
  dusk: { sky: ['#2b2340', '#b0624a'], key: '#ff9a6a', keyI: 0.7, hemi: 0.55, dir: [-0.9, 0.3, 0.3], fog: { density: 0.022 }, fogColor: '#6b4a4a' },
};

export function buildSet(S, scene, spec = {}) {
  if (typeof spec === 'string') spec = { type: spec };
  let type = spec.type || 'studio';
  let time = spec.time || 'day';
  if (type === 'night-street') { type = 'street'; time = 'night'; }
  const T = TIME[time] || TIME.day;
  const root = new THREE.Group(); root.name = 'set'; scene.add(root);
  const blockers = [];
  const R = rng(spec.seed || 11);
  const skyDefault = { studio: null, street: null, room: null, village: ['#86b7e8', '#f4e2c4'], desert: ['#7fb6e6', '#f6dcb0'], forest: ['#9cc9e8', '#e6f0e2'], souk: ['#8cbce8', '#f3e1c2'] }[type];
  const bgSpec = { fogColor: spec.fogColor || T.fogColor, sky: spec.sky || T.sky || (type === 'studio' ? [spec.color || '#efe8dc', spec.color || '#efe8dc'] : type === 'room' ? ['#d9cbb5', '#e9dfcf'] : skyDefault || undefined), fog: spec.fog ?? T.fog ?? (type === 'room' || type === 'studio' ? false : [30, 140]) };
  S.background(scene, bgSpec);
  const L = S.lights(scene, { keyDir: spec.keyDir || T.dir, ambient: (spec.ambient ?? 1) * (T.hemi ?? 1), keyLight: (spec.light ?? 1) * (T.keyI ?? 1) });
  if (T.key) L.key.color.set(T.key);
  if (time === 'night') { L.fill.intensity *= 0.5; L.rim.color.set('#9fbcff'); L.rim.intensity *= 1.4; L.hemi.color.set('#9fb3e0'); L.hemi.groundColor.set('#2a2a35'); }
  // ground: flat in the acting area, faceted rolling terrain further out (low-poly look)
  const ground = (hex, role = 'ground', size = 200, rough = 1) => {
    const geo = new THREE.PlaneGeometry(size, size, rough ? 56 : 1, rough ? 56 : 1);
    if (rough) {
      const p = geo.attributes.position; const RR = rng(spec.seed || 5);
      for (let i = 0; i < p.count; i++) {
        const x = p.getX(i), y = p.getY(i), r = Math.hypot(x, y);
        const k = Math.min(1, Math.max(0, (r - 9) / 22));
        const h = (Math.sin(x * 0.11 + 1.7) * Math.cos(y * 0.09) * 1.6 + Math.sin(x * 0.05 - y * 0.07) * 2.2 + (RR() - 0.5) * 0.5) * k * rough;
        p.setZ(i, Math.max(-0.2, h) + (r < 9 ? (RR() - 0.5) * 0.0 : 0));
      }
      geo.computeVertexNormals();
    }
    return mesh(S, geo, role, hex, root, [0, 0, 0], [-Math.PI / 2, 0, 0], [1, 1, 1], { cast: false });
  };

  if (type === 'studio') {
    const col = spec.color || '#efe8dc';
    ground(col, 'ground', 200, 0);
    const curve = lpCyl(4, 4, 60, 24, 1, true, Math.PI, Math.PI / 2);
    mesh(S, curve, 'wall', col, root, [0, 4, -8], [0, 0, Math.PI / 2], [1, 1, 1], { cast: false, extra: { side: 'double' } });
    mesh(S, new THREE.PlaneGeometry(60, 30), 'wall', col, root, [0, 19, -12], [0, 0, 0], [1, 1, 1], { cast: false });
  }
  if (type === 'street') {
    ground(spec.ground || '#b9b3aa', 'ground', 200, 0);
    mesh(S, new THREE.PlaneGeometry(200, 7), 'ground', '#3e3f44', root, [0, 0.005, 6.5], [-Math.PI / 2, 0, 0], [1, 1, 1], { cast: false });
    for (let x = -40; x < 40; x += 4) mesh(S, new THREE.PlaneGeometry(1.8, 0.16), 'emissive', '#d8d2c0', root, [x, 0.01, 6.5], [-Math.PI / 2, 0, 0], [1, 1, 1], { cast: false });
    mesh(S, box(200, 0.14, 0.3), 'stone', '#9b958c', root, [0, 0.07, 2.95], [0, 0, 0], [1, 1, 1], {});
    const cols = ['#e8dcc6', '#d9b48f', '#c98d6b', '#efe7d6', '#b7c4cf', '#e3c99b'];
    for (const zRow of [-6, 16.5]) {
      let x = -26;
      while (x < 26) {
        const w = 4 + R() * 3, h = 6 + R() * 9, col = cols[Math.floor(R() * cols.length)];
        const front = zRow < 0 ? 1 : -1;
        mesh(S, box(w - 0.15, h, 6), 'wall', col, root, [x + w / 2, h / 2, zRow - front * 3], [0, 0, 0], [1, 1, 1], {}).userData.block = true;
        for (let fy = 1.4; fy < h - 1; fy += 2.6) for (let fx = x + 0.9; fx < x + w - 0.8; fx += 1.5) {
          const lit = time === 'night' && R() < 0.45;
          mesh(S, box(0.8, 1.15, 0.1), lit ? 'emissive' : 'glass', lit ? '#ffcf7a' : '#4b6378', root, [fx + 0.4, fy + 0.6, zRow + front * 0.03], [0, 0, 0], [1, 1, 1], { cast: false });
        }
        mesh(S, box(1.2, 2.2, 0.12), 'wood', '#5c3d26', root, [x + w / 2, 1.1, zRow + front * 0.04], [0, 0, 0], [1, 1, 1], {});
        x += w;
      }
    }
    for (let x = -18; x <= 18; x += 9) root.add(makeProp(S, 'lamp', { at: [x, -4.6], on: time === 'night' }));
    for (let x = -13.5; x <= 13.5; x += 9) root.add(makeProp(S, 'tree', { at: [x, -4.4], height: 3, seed: x + 40 }));
  }
  if (type === 'room') {
    const wall = spec.wall || '#efe3cf', floor = spec.floor || '#b98d61';
    ground(floor, 'wood', 200, 0);
    mesh(S, box(12, 3.2, 0.2), 'wall', wall, root, [0, 1.6, -3.1], [0, 0, 0], [1, 1, 1], {});
    for (const sx of [-1, 1]) mesh(S, box(0.2, 3.2, 12), 'wall', wall, root, [sx * 5, 1.6, 2.9], [0, 0, 0], [1, 1, 1], {});
    mesh(S, box(12, 0.12, 0.06), 'wood', '#8a6a48', root, [0, 0.06, -2.98], [0, 0, 0], [1, 1, 1], {});
    // window
    mesh(S, box(1.8, 1.3, 0.06), time === 'night' ? 'glass' : 'emissive', time === 'night' ? '#1e2f55' : '#cfe7fa', root, [1.6, 1.75, -2.98], [0, 0, 0], [1, 1, 1], {});
    for (const [w, h, x, y] of [[1.95, 0.08, 1.6, 2.43], [1.95, 0.08, 1.6, 1.07], [0.08, 1.4, 0.65, 1.75], [0.08, 1.4, 2.55, 1.75], [0.06, 1.3, 1.6, 1.75]]) mesh(S, box(w, h, 0.1), 'wood', '#f6f2ea', root, [x, y, -2.95]);
    // frame on the wall
    mesh(S, box(0.9, 0.65, 0.05), 'wood', '#5a3c22', root, [-1.8, 1.9, -2.97]);
    mesh(S, box(0.78, 0.53, 0.02), 'prop', '#7ea7c4', root, [-1.8, 1.9, -2.94], [0, 0, 0], [1, 1, 1], {});
    if (spec.furnish !== false) {
      root.add(makeProp(S, 'sofa', { at: [-1.7, -2.4] }));
      root.add(makeProp(S, 'rug', { at: [0, -0.6] }));
      root.add(makeProp(S, 'plant', { at: [3.9, -2.5] }));
      root.add(makeProp(S, 'lamp', { at: [-3.9, -2.6], scale: 0.48, on: time === 'night' }));
    }
    const pl = new THREE.PointLight('#ffe2b8', time === 'night' ? 3 : 1.2, 10, 1.6); pl.position.set(0, 2.9, 0.5); root.add(pl);
  }
  if (type === 'village' || type === 'souk') {
    ground(spec.ground || '#d2a679');
    const cols = ['#c98a5a', '#d8a06c', '#b9774b', '#e2b585', '#cf9567'];
    const place = (x, z, rot) => {
      const w = 3 + R() * 2.5, h = 3 + R() * 2.6, d = 3 + R() * 2, col = cols[Math.floor(R() * cols.length)];
      const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rot; root.add(g); g.userData.block = true;
      mesh(S, rbox(w, h, d, 0.12), 'wall', col, g, [0, h / 2, 0], [0, 0, 0], [1, 1, 1], {});
      for (let i = -w / 2 + 0.2; i < w / 2; i += 0.45) mesh(S, box(0.22, 0.28, 0.22), 'wall', col, g, [i, h + 0.12, d / 2 - 0.12]);
      const door = new THREE.Group(); door.position.set((R() - 0.5) * (w - 1.5), 0, d / 2 + 0.01); g.add(door);
      mesh(S, box(0.95, 1.6, 0.04), 'wood', R() < 0.5 ? '#2f6f8f' : '#6d3f22', door, [0, 0.8, 0]);
      mesh(S, lpCyl(0.475, 0.475, 0.04, 16, 1, false, -Math.PI / 2, Math.PI), 'wood', R() < 0.5 ? '#2f6f8f' : '#6d3f22', door, [0, 1.6, 0], [Math.PI / 2, 0, 0]);
      for (let k = 0; k < 2; k++) mesh(S, box(0.5, 0.55, 0.05), 'wood', '#3a2a1e', g, [(k ? 1 : -1) * (w / 2 - 0.7), h * 0.62, d / 2 + 0.02]);
    };
    for (let x = -18; x < 18; x += 5.2 + R()) place(x, -7.5 - R() * 1.2, (R() - 0.5) * 0.1);
    for (let x = -18; x < 18; x += 5.5 + R()) place(x, 18 + R(), Math.PI + (R() - 0.5) * 0.1);
    for (const [x, z] of [[-6.5, -3.5], [7, -4.2], [-9, 6], [10, 5]]) root.add(makeProp(S, 'palm', { at: [x, z], height: 4.2 + R() * 1.5 }));
    if (type === 'village') { root.add(makeProp(S, 'well', { at: [4.5, -2.6] })); root.add(makeProp(S, 'pot', { at: [-3.2, -3.4] })); root.add(makeProp(S, 'pot', { at: [-2.6, -3.7], scale: 0.7 })); }
    if (type === 'souk') { for (const [x, rot] of [[-3.5, 0], [0, 0], [3.5, 0]]) root.add(makeProp(S, 'stall', { at: [x, -3.6], rot, color: ['#c0392b', '#2e86c1', '#d68910'][Math.floor(R() * 3)] })); }
    // distant mountains
    for (let i = 0; i < 7; i++) mesh(S, lpCone(14 + R() * 10, 10 + R() * 8, 7), 'stone', '#9c8a7a', root, [-60 + i * 20 + R() * 6, 4, -70 - R() * 15], [0, R() * 3, 0], [1, 1, 1], { cast: false });
  }
  if (type === 'desert') {
    const geo = new THREE.PlaneGeometry(240, 240, 54, 54); const p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i); const r = Math.hypot(x, y);
      const h = (Math.sin(x * 0.09 + 1.3) * Math.cos(y * 0.07) * 2.2 + Math.sin(x * 0.031 - y * 0.05) * 3.5 + Math.sin(x * 0.2 + y * 0.13) * 0.4) * clamp((r - 9) / 14, 0, 1);
      p.setZ(i, h);
    }
    geo.computeVertexNormals();
    mesh(S, geo, 'ground', spec.ground || '#e2b878', root, [0, 0, 0], [-Math.PI / 2, 0, 0], [1, 1, 1], { cast: false });
    for (const [x, z, s] of [[-7, -6, 1], [8, -9, 1.3], [-12, 4, 0.8]]) root.add(makeProp(S, 'rock', { at: [x, z], size: s, seed: x * 3 }));
    for (const [x, z] of [[-5.5, -9], [-4, -10.5], [6, -12]]) root.add(makeProp(S, 'palm', { at: [x, z], height: 4.5 }));
    if (spec.camel !== false) root.add(makeProp(S, 'camel', { at: [9, -7], rot: -60 }));
  }
  if (type === 'forest') {
    ground(spec.ground || '#7aa357');
    for (let i = 0; i < 70; i++) {
      const a = R() * Math.PI * 2, r = 6 + R() * 34;
      const x = Math.cos(a) * r, z = Math.sin(a) * r - 4;
      if (z > 4 && Math.abs(x) < 8) continue;
      root.add(makeProp(S, 'tree', { at: [x, z], height: 3 + R() * 3, seed: i, color: ['#4f8a3c', '#3f7a34', '#5d9445'][i % 3] }));
    }
    for (let i = 0; i < 18; i++) { const x = (R() - 0.5) * 30, z = -3 - R() * 12; root.add(makeProp(S, R() < 0.6 ? 'bush' : 'rock', { at: [x, z], seed: i, size: 0.4 + R() * 0.4 })); }
  }
  if (type === 'cemetery') {
    ground(spec.ground || '#4f5a3c');
    const pos = [];
    for (let row = 0; row < 4; row++) for (let k = -4; k <= 4; k++) { if (Math.abs(k) < 1 && row < 1) continue; pos.push([k * 1.5 + (R() - 0.5) * 0.4, -2.2 - row * 2.2 + (R() - 0.5) * 0.3]); }
    for (const [x, z] of pos) root.add(makeProp(S, 'grave', { at: [x, z], rot: (R() - 0.5) * 16, tilt: (R() - 0.5) * 0.2, lean: (R() - 0.5) * 0.25, color: ['#8f8a83', '#7d786f', '#9a958d'][Math.floor(R() * 3)] }));
    for (const [x, z] of [[-7, -6], [6.5, -8], [-9, 3], [9.5, 1.5]]) root.add(makeProp(S, 'deadTree', { at: [x, z], height: 3.5 + R() * 1.5, seed: x }));
    for (let x = -12; x <= 12; x += 2.6) root.add(makeProp(S, 'fence', { at: [x, -11.5], color: '#2e2a26', scale: 1 }));
    root.add(makeProp(S, 'crow', { at: [-6.6, -5.6], y: 2.9, rot: 40 }));
    for (let i = 0; i < 26; i++) root.add(makeProp(S, 'grass', { at: [(R() - 0.5) * 22, -1 - R() * 12], seed: i, color: '#4a5a32' }));
  }
  if (type === 'oldhouse') {
    const wall = spec.wall || '#5d5246', floor = spec.floor || '#4a3a2c';
    ground(floor, 'wood', 200, 0);
    mesh(S, box(12, 3.2, 0.2), 'wall', wall, root, [0, 1.6, -3.1]);
    for (const sx of [-1, 1]) mesh(S, box(0.2, 3.2, 12), 'wall', wall, root, [sx * 5, 1.6, 2.9]);
    mesh(S, box(1.6, 1.2, 0.06), 'glass', '#1a2440', root, [1.6, 1.75, -2.98]);
    for (const [w, h, x, y, r] of [[1.75, 0.08, 1.6, 2.38, 0], [1.75, 0.08, 1.6, 1.12, 0.1], [0.08, 1.3, 0.75, 1.75, 0], [0.08, 1.3, 2.45, 1.75, -0.05], [1.9, 0.1, 1.6, 1.75, 0.6]]) mesh(S, box(w, h, 0.1), 'wood', '#3b2f25', root, [x, y, -2.94], [0, 0, r]);
    root.add(makeProp(S, 'chair', { at: [-1.6, -1.8], rot: 25, color: '#3e3026' }));
    const tbl = makeProp(S, 'table', { at: [-2.4, -2.2], color: '#3e3026' }); tbl.rotation.z = 0.12; root.add(tbl);
    root.add(makeProp(S, 'candle', { at: [-2.3, -2.1], y: 0.77 }));
    root.add(makeProp(S, 'bed', { at: [3.2, -1.9], rot: -90, color: '#6e665c' }));
    for (let k = 0; k < 6; k++) mesh(S, box(0.9 + R() * 0.6, 0.05, 0.14), 'wood', '#3b2f25', root, [(R() - 0.5) * 6, 0.03, (R() - 0.5) * 4], [0, R() * 3, 0]);
  }
  if (type === 'field') {
    ground(spec.ground || '#8a8a4a');
    mesh(S, new THREE.PlaneGeometry(2.2, 120), 'ground', '#9b8564', root, [0, 0.01, 0], [-Math.PI / 2, 0, 0.25], [1, 1, 1], { cast: false });
    for (let i = 0; i < 60; i++) { const x = (R() - 0.5) * 40, z = (R() - 0.5) * 40; if (Math.abs(x - z * 0.25) < 1.6) continue; root.add(makeProp(S, 'grass', { at: [x, z], seed: i, color: '#7a7a3e', n: 9 })); }
    for (const [x, z] of [[-10, -12], [12, -16], [-16, 6]]) root.add(makeProp(S, R() < 0.5 ? 'deadTree' : 'tree', { at: [x, z], height: 4, seed: x }));
    root.add(makeProp(S, 'oldHouse', { at: [7, -13], rot: -20, lit: time === 'night' }));
  }
  if (type === 'road') {
    ground(spec.ground || '#5d5a48');
    mesh(S, new THREE.PlaneGeometry(6, 220), 'ground', '#2e2f33', root, [0, 0.01, 0], [-Math.PI / 2, 0, 0], [1, 1, 1], { cast: false });
    for (let z = -100; z < 100; z += 5) mesh(S, new THREE.PlaneGeometry(0.15, 2.2), 'emissive', '#cfc7a8', root, [0, 0.02, z], [-Math.PI / 2, 0, 0], [1, 1, 1], { cast: false });
    for (let z = -60; z < 60; z += 14) { root.add(makeProp(S, 'lamp', { at: [4.4, z], rot: 180, on: time === 'night' && (z / 14) % 2 === 0 })); }
    for (let i = 0; i < 24; i++) root.add(makeProp(S, R() < 0.6 ? 'deadTree' : 'tree', { at: [(R() < 0.5 ? -1 : 1) * (7 + R() * 14), (R() - 0.5) * 120], height: 3 + R() * 2, seed: i }));
  }
  if (type === 'cave') {
    ground(spec.ground || '#4b443d', 'stone', 200, 0);
    for (let i = 0; i < 40; i++) { const a = (i / 40) * Math.PI * 1.6 - Math.PI * 1.3, r = 6 + R() * 1.5; root.add(makeProp(S, 'rock', { at: [Math.cos(a) * r, Math.sin(a) * r - 1], size: 1.6 + R() * 1.6, seed: i, color: '#57504a' })); }
    for (let i = 0; i < 14; i++) mesh(S, lpCone(0.25 + R() * 0.3, 1.2 + R() * 1.6, 5), 'stone', '#5d564f', root, [(R() - 0.5) * 10, 5.2, -2 - R() * 6], [Math.PI, 0, 0]);
    mesh(S, new THREE.PlaneGeometry(40, 40), 'stone', '#3e3833', root, [0, 6.2, 0], [Math.PI / 2, 0, 0], [1, 1, 1], { cast: false });
    for (const [x, z] of [[-2.6, -3.2], [2.8, -2.9]]) root.add(makeProp(S, 'torch', { at: [x, z] }));
  }
  if (time === 'night' && !['room', 'oldhouse', 'cave'].includes(type)) {
    root.add(makeProp(S, 'moon', { at: [-25, -90], y: 38, size: 4 }));
    const n = 900, pos = new Float32Array(n * 3), RS = rng(77);
    for (let i = 0; i < n; i++) { const th = RS() * Math.PI * 2, ph = 0.08 + RS() * 1.3, r = 150; pos[i * 3] = Math.cos(th) * Math.cos(ph) * r; pos[i * 3 + 1] = Math.sin(ph) * r; pos[i * 3 + 2] = Math.sin(th) * Math.cos(ph) * r; }
    const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const stars = new THREE.Points(pg, new THREE.PointsMaterial({ color: '#dfe6ff', size: 1.4, sizeAttenuation: false, fog: false, transparent: true, opacity: 0.85 }));
    root.add(stars);
  }
  if (['oldhouse', 'cave'].includes(type) && time !== 'day') { L.hemi.intensity *= 0.45; L.key.intensity *= 0.35; }

  for (const pr of spec.props || []) if (!pr.id) root.add(makeProp(S, pr.type, pr));
  root.updateMatrixWorld(true);
  for (const o of root.children) if (o.userData.block) blockers.push(new THREE.Box3().setFromObject(o).expandByScalar(0.25));
  return { root, L, type, time, blockers };
}

// Low-Poly Stories - core helpers (math, easing, springs, noise, keyframes).
export const D2R = Math.PI / 180;
export const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
export const lerp = (a, b, u) => a + (b - a) * u;
export function sstep(e0, e1, x) {
  if (x <= e0) return 0;
  if (x >= e1) return 1;
  const u = (x - e0) / (e1 - e0);
  return u * u * (3 - 2 * u);
}
// rises from a to b, stays up, falls from c to d
export const bump = (a, b, c, d, t) => sstep(a, b, t) - sstep(c, d, t);
// a fade window: in over fi seconds starting at t0, out over fo seconds ending at t1
export function windowW(t, t0, t1, fi = 0.25, fo = 0.25) {
  if (t1 - t0 < fi + fo) { const m = (t0 + t1) / 2; return bump(t0, m, m, t1, t); }
  return bump(t0, t0 + fi, t1 - fo, t1, t);
}
export const ease = {
  linear: (u) => u,
  in: (u) => u * u * u,
  out: (u) => 1 - Math.pow(1 - u, 3),
  inOut: (u) => (u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2),
  smooth: (u) => u * u * (3 - 2 * u),
  back: (u) => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); },
  elastic: (u) => (u === 0 || u === 1 ? u : Math.pow(2, -10 * u) * Math.sin((u * 10 - 0.75) * (2 * Math.PI) / 3) + 1),
};
export function getEase(name) { return ease[name] || ease.inOut; }

// deterministic pseudo random (mulberry32)
export function rng(seed) {
  let a = (seed >>> 0) || 1;
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export function hashStr(s) { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }

// smooth 1D noise: sum of incommensurate sines (cheap, deterministic, smooth)
export function noise1(t, seed = 0, amp = 1) {
  return amp * (0.6 * Math.sin(0.73 * t + seed) + 0.3 * Math.sin(1.91 * t + 2.1 * seed) + 0.1 * Math.sin(4.3 * t + 3.7 * seed));
}

// critically/under-damped spring follower applied to a sampled signal (array per frame)
export function springArray(vals, fps, omega = 10, zeta = 0.7, sub = 4) {
  if (!vals.length) return vals;
  let x = vals[0], v = 0; const out = new Array(vals.length);
  const h = 1 / fps / sub;
  for (let i = 0; i < vals.length; i++) {
    const w = typeof omega === 'function' ? omega(i) : omega;
    const z = typeof zeta === 'function' ? zeta(i) : zeta;
    const tg = vals[i];
    for (let k = 0; k < sub; k++) { const a = w * w * (tg - x) - 2 * z * w * v; v += a * h; x += v * h; }
    out[i] = x;
  }
  return out;
}

// Hermite interpolation through keys [{t, v:[...], hold:bool}]
export function hermiteKeys(keys, t) {
  const n = keys.length;
  if (!n) return [];
  if (t <= keys[0].t) return keys[0].v.slice();
  if (t >= keys[n - 1].t) return keys[n - 1].v.slice();
  let i = 0;
  while (keys[i + 1].t < t) i++;
  const tang = (j) => {
    const k = keys[j];
    if (k.hold || j === 0 || j === n - 1) return k.v.map(() => 0);
    const a = keys[j - 1], b = keys[j + 1];
    return k.v.map((_, c) => (b.v[c] - a.v[c]) / (b.t - a.t));
  };
  const k0 = keys[i], k1 = keys[i + 1];
  const m0 = tang(i), m1 = tang(i + 1);
  const h = k1.t - k0.t, s = (t - k0.t) / h;
  const h00 = 2 * s ** 3 - 3 * s ** 2 + 1, h10 = s ** 3 - 2 * s ** 2 + s, h01 = -2 * s ** 3 + 3 * s ** 2, h11 = s ** 3 - s ** 2;
  return k0.v.map((a, c) => h00 * a + h10 * h * m0[c] + h01 * k1.v[c] + h11 * h * m1[c]);
}

// trapezoidal speed profile: normalized distance travelled at normalized time u
export function trapezoid(u, a = 0.15, b = 0.2) {
  u = clamp(u, 0, 1);
  const vmax = 1 / (1 - a / 2 - b / 2);
  if (a > 0 && u < a) return vmax * u * u / (2 * a);
  if (u < 1 - b) return vmax * (a / 2 + (u - a));
  return 1 - vmax * (1 - u) * (1 - u) / (2 * b);
}
export function invTrapezoid(s, a = 0.15, b = 0.2) {
  let lo = 0, hi = 1;
  for (let k = 0; k < 40; k++) { const m = (lo + hi) / 2; if (trapezoid(m, a, b) < s) lo = m; else hi = m; }
  return (lo + hi) / 2;
}
export const wrapDeg = (a) => { while (a > 180) a -= 360; while (a < -180) a += 360; return a; };
export const nearDeg = (a, ref) => ref + wrapDeg(a - ref);

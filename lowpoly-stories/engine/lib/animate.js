// Low-Poly Stories - turns a film script into baked per-frame character poses.
// Locomotion uses an explicit footstep planner (planted feet, heel/toe roll, hip bob and sway driven by the steps);
// upper body = idle + gait + gestures + emotions + look-at, then spring-filtered for natural follow-through.
import * as THREE from 'three';
import { D2R, clamp, lerp, sstep, rng, hashStr, noise1, springArray, ease } from './core.js';
import { FK_JOINTS } from './rig.js';
import { GESTURES, EMOTIONS, mirrorResult } from './gestures.js';

const TAU = Math.PI * 2;
const wrapR = (a) => { while (a > Math.PI) a -= TAU; while (a < -Math.PI) a += TAU; return a; };
const yawOf = (dx, dz) => Math.atan2(dx, dz);
const LOCO = new Set(['walk', 'run', 'turn', 'place', 'face']);
// set by the film runtime after a first camera pass so characters can look into the real camera
export const probes = { camAt: null };

// ---------- footstep geometry ----------
function placeFoot(C, x, z, yaw, side, lat) {
  const sg = side === 'L' ? 1 : -1;
  return [x + Math.cos(yaw) * lat * sg, z - Math.sin(yaw) * lat * sg, yaw + sg * 6 * D2R];
}
function standingFeet(C, x, z, yaw) {
  return { L: placeFoot(C, x, z, yaw, 'L', C.dim.thX), R: placeFoot(C, x, z, yaw, 'R', C.dim.thX) };
}

// ---------- locomotion segments ----------
function idleEval(st) {
  return { x: st.x, z: st.z, yaw: st.yaw, feet: { L: [...st.feet.L, 0, 0], R: [...st.feet.R, 0, 0] }, bob: 0, sway: 0, lean: 0, g: 0, run: false, stride: 1 };
}

function segTurn(C, st, t0, toYaw, durOpt, steps) {
  const dy = wrapR(toYaw - st.yaw);
  if (Math.abs(dy) < 0.04) return null;
  const dur = durOpt ?? (0.32 + 0.5 * Math.abs(dy) / (Math.PI / 2));
  const n = Math.max(2, Math.ceil(Math.abs(dy) / (65 * D2R)));
  const first = dy > 0 ? 'L' : 'R', other = first === 'L' ? 'R' : 'L';
  const S = [];
  const last = { L: st.feet.L, R: st.feet.R };
  for (let i = 0; i < n; i++) {
    const side = i % 2 === 0 ? first : other;
    const yawLand = st.yaw + dy * Math.min(1, (i + 1) / (n - 1));
    const to = placeFoot(C, st.x, st.z, yawLand, side, C.dim.thX);
    S.push({ side, from: last[side], to, u0: i / n + 0.02, u1: (i + 1) / n - 0.02 });
    last[side] = to;
  }
  const end = { x: st.x, z: st.z, yaw: st.yaw + dy, feet: { L: last.L, R: last.R } };
  const seg = {
    t0, t1: t0 + dur, end,
    eval(t) {
      const u = clamp((t - t0) / dur, 0, 1);
      const yaw = st.yaw + dy * ease.inOut(u);
      const feet = {};
      for (const side of ['L', 'R']) {
        let cur = st.feet[side], lift = 0, toes = 0;
        for (const s of S) {
          if (s.side !== side) continue;
          if (u >= s.u1) { cur = s.to; continue; }
          if (u > s.u0) {
            const v = (u - s.u0) / (s.u1 - s.u0), ve = ease.smooth(v);
            cur = [lerp(s.from[0], s.to[0], ve), lerp(s.from[1], s.to[1], ve), s.from[2] + wrapR(s.to[2] - s.from[2]) * ve];
            lift = 0.045 * C.k * Math.sin(Math.PI * v); toes = -10 * D2R * Math.sin(Math.PI * v);
          }
          break;
        }
        feet[side] = [cur[0], cur[1], cur[2], lift, toes];
      }
      return { x: st.x, z: st.z, yaw, feet, bob: -0.012 * C.k * Math.sin(Math.PI * u), sway: 0, lean: 0, g: 0.2, run: false, stride: 1 };
    },
  };
  if (steps) for (const s of S) steps.push({ t: t0 + s.u1 * dur, side: s.side, run: false, soft: true });
  return seg;
}

function segWalk(C, st, t0, a, steps) {
  const run = a.do === 'run' || !!a.run;
  const pts = [[st.x, st.z]];
  for (const p of (a.path || [a.to])) { const q = [p[0], p[1]]; const l = pts[pts.length - 1]; if (Math.hypot(q[0] - l[0], q[1] - l[1]) > 0.02) pts.push(q); }
  if (pts.length < 2) return null;
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const D = cum[cum.length - 1];
  const posAt = (d) => {
    d = clamp(d, 0, D);
    let i = 1; while (i < cum.length - 1 && cum[i] < d) i++;
    const u = (d - cum[i - 1]) / Math.max(1e-6, cum[i] - cum[i - 1]);
    return [lerp(pts[i - 1][0], pts[i][0], u), lerp(pts[i - 1][1], pts[i][1], u)];
  };
  const yawAt = (d) => {
    const h = 0.3;
    const a1 = posAt(Math.max(0, Math.min(d, D - 0.01) - h)), b1 = posAt(Math.min(D, Math.max(d, 0.01) + h));
    return yawOf(b1[0] - a1[0], b1[1] - a1[1]);
  };
  const legScale = (C.dim.thigh + C.dim.shin) / 0.8;
  const vmax = a.speed ?? ((run ? 3.0 : 1.25) * Math.min(1, 0.55 + 0.45 * legScale));
  const stepNom = run ? legScale * (0.5 + 0.28 * vmax) : legScale * (0.36 + 0.26 * vmax);
  const n = Math.max(1, Math.round(D / stepNom));
  const s = D / n;
  const ta = Math.min(run ? 0.4 : 0.5, D / vmax);
  const v = D < vmax * ta ? D / ta : vmax;
  const T = D / v + ta;
  const F = (u) => u * u * u - 0.5 * u * u * u * u; // integral of smoothstep
  const dist = (tt) => {
    if (tt <= 0) return 0; if (tt >= T) return D;
    if (tt < ta) return v * ta * F(tt / ta);
    if (tt > T - ta) return D - v * ta * F((T - tt) / ta);
    return v * ta * 0.5 + v * (tt - ta);
  };
  const vel = (tt) => {
    if (tt <= 0 || tt >= T) return 0;
    if (tt < ta) return v * ease.smooth(tt / ta);
    if (tt > T - ta) return v * ease.smooth((T - tt) / ta);
    return v;
  };
  // pick the lead foot: the one on the inside of the first turn, else right
  const y0 = yawAt(0.01), turn0 = wrapR(y0 - st.yaw);
  const first = a.lead || (Math.abs(turn0) > 0.3 ? (turn0 > 0 ? 'L' : 'R') : 'R');
  const other = first === 'L' ? 'R' : 'L';
  const lat = C.dim.thX * (run ? 0.5 : 0.78);
  const win = run ? [1.62, 0.36] : [1.4, 0.5];
  const S = [];
  const last = { L: st.feet.L, R: st.feet.R };
  for (let i = 0; i < n; i++) {
    const side = i % 2 === 0 ? first : other;
    const b = (i + 1) * s;
    const p = posAt(b);
    const to = placeFoot(C, p[0], p[1], yawAt(b), side, i === n - 1 ? C.dim.thX : lat);
    S.push({ side, from: last[side], to, w0: Math.max(0, b - win[0] * s), w1: Math.max(0.02 * s, b - win[1] * s) });
    last[side] = to;
  }
  const sideC = n % 2 === 0 ? first : other;
  const pe = posAt(D), ye = yawAt(D);
  const toC = placeFoot(C, pe[0], pe[1], ye, sideC, C.dim.thX);
  S.push({ side: sideC, from: last[sideC], to: toC, w0: D - (run ? 0.55 : 0.42) * s, w1: D - 0.001 });
  last[sideC] = toC;
  // time of each landing (for footstep sounds)
  const tOfD = (d) => { let lo = 0, hi = T; for (let k = 0; k < 40; k++) { const m = (lo + hi) / 2; if (dist(m) < d) lo = m; else hi = m; } return (lo + hi) / 2; };
  if (steps) for (const st2 of S) steps.push({ t: t0 + tOfD(st2.w1), side: st2.side, run });
  const liftH = (run ? 0.17 : 0.08) * C.k;
  const toeL = 0.12 * C.k, heelL = 0.05 * C.k;
  const sg = first === 'R' ? -1 : 1;
  const end = { x: pe[0], z: pe[1], yaw: ye, feet: { L: last.L, R: last.R } };
  const blendYaw = Math.abs(turn0) > 0.02;
  return {
    t0, t1: t0 + T, end, run, D, s,
    eval(t) {
      const tt = clamp(t - t0, 0, T), d = dist(tt), g = vel(tt) / Math.max(0.01, vmax);
      const p = posAt(d);
      let yaw = yawAt(d);
      if (blendYaw) yaw = st.yaw + wrapR(yaw - st.yaw) * sstep(0, 0.5, tt);
      const feet = {};
      for (const side of ['L', 'R']) {
        let cur = st.feet[side], lift = 0, toes = 0, landed = null;
        let swinging = false;
        for (const q of S) {
          if (q.side !== side) continue;
          if (d >= q.w1) { cur = q.to; landed = q; continue; }
          if (d > q.w0) {
            swinging = true;
            const u = (d - q.w0) / (q.w1 - q.w0), ue = run ? ease.inOut(u) : ease.smooth(u);
            cur = [lerp(q.from[0], q.to[0], ue), lerp(q.from[1], q.to[1], ue), q.from[2] + wrapR(q.to[2] - q.from[2]) * ue];
            lift = liftH * Math.sin(Math.PI * Math.pow(u, 0.8));
            toes = (-32 * (1 - sstep(0, 0.35, u)) + 14 * sstep(0.55, 0.85, u) - 14 * sstep(0.97, 1, u)) * D2R;
          } else {
            const pre = q.w0 - 0.24 * s;
            if (d > pre && q.w0 > 0) toes = -32 * D2R * sstep(pre, q.w0, d);
          }
          break;
        }
        if (!swinging && landed && d < landed.w1 + 0.16 * s && d < D - 1e-3) toes = 14 * D2R * (1 - sstep(landed.w1, landed.w1 + 0.16 * s, d));
        const raise = toes < 0 ? toeL * Math.sin(-toes) : heelL * Math.sin(toes);
        feet[side] = [cur[0], cur[1], cur[2], lift + raise, toes];
      }
      const ph = d / s;
      const bob = run ? (-0.03 * Math.cos(TAU * ph) + 0.01) * C.k * g : 0.012 * C.k * g * Math.cos(TAU * ph);
      const sway = sg * (run ? 0.01 : 0.022) * C.k * g * Math.cos(Math.PI * (d - s) / s);
      return { x: p[0], z: p[1], yaw, feet, bob, sway, lean: (run ? 0.16 : 0.035) * g, g, run, stride: 2 * s };
    },
  };
}

// ---------- arm IK (chest space) ----------
const _m4 = new THREE.Matrix4(), _eu = new THREE.Euler(), _X = new THREE.Vector3(), _Y = new THREE.Vector3(), _Z = new THREE.Vector3(), _T = new THREE.Vector3(), _P = new THREE.Vector3();
// target/pole are in chest-joint space, in meters for an adult (scaled by the character size). Returns {arm:[x,y,z], fore:[x,y,z]} degrees.
export function solveArm(C, side, target, pole, twist = 0) {
  const sg = side === 'L' ? 1 : -1, k = C.k;
  const sh = [sg * C.dim.shX, C.dim.shY, -0.01 * k];
  const L1 = C.dim.upper, L2 = C.dim.fore * 1.02;
  _T.set(target[0] * k * sg * -1 * -1, target[1] * k, target[2] * k);
  if (side === 'L') _T.x = -target[0] * k; else _T.x = target[0] * k;
  _T.x -= sh[0]; _T.y -= sh[1]; _T.z -= sh[2];
  const t = _T.length() || 1e-6;
  const tc = clamp(t, Math.abs(L1 - L2) + 1e-3, (L1 + L2) * 0.999);
  const Tn = _T.clone().divideScalar(t);
  _P.set(side === 'L' ? -pole[0] : pole[0], pole[1], pole[2]);
  _P.addScaledVector(Tn, -_P.dot(Tn)); if (_P.lengthSq() < 1e-8) _P.set(0, -1, 0); _P.normalize();
  const A = Math.acos(clamp((L1 * L1 + tc * tc - L2 * L2) / (2 * L1 * tc), -1, 1));
  const flex = Math.PI - Math.acos(clamp((L1 * L1 + L2 * L2 - tc * tc) / (2 * L1 * L2), -1, 1));
  const d1 = Tn.clone().multiplyScalar(Math.cos(A)).addScaledVector(_P, Math.sin(A));
  _Y.copy(d1).negate();
  _Z.copy(_P).addScaledVector(d1, -_P.dot(d1)).negate().normalize();
  _X.crossVectors(_Y, _Z).normalize();
  _m4.makeBasis(_X, _Y, _Z);
  _eu.setFromRotationMatrix(_m4, 'XZY');
  return { arm: [_eu.x / D2R, _eu.y / D2R, _eu.z / D2R], fore: [-flex / D2R, twist, 0] };
}

// ---------- helpers ----------
const add3 = (a, b, w = 1) => [a[0] + b[0] * w, a[1] + b[1] * w, a[2] + b[2] * w];
const lerp3 = (a, b, w) => [lerp(a[0], b[0], w), lerp(a[1], b[1], w), lerp(a[2], b[2], w)];

function splitWords(text) { return String(text || '').trim().split(/\s+/).filter(Boolean); }
function syllables(w) { const n = w.replace(/[^\p{L}\p{N}]/gu, '').length; return Math.max(1, Math.round(n / 2.3)); }

// word timing for a line: returns [{w, t0, t1}] relative to the line start
export function wordTimes(text, dur) {
  const words = splitWords(text);
  if (!words.length) return [];
  const syl = words.map(syllables);
  const total = syl.reduce((a, b) => a + b, 0);
  const gap = 0.07;
  const speak = Math.max(0.2, dur - gap * (words.length - 1));
  let t = 0;
  return words.map((w, i) => { const d = speak * syl[i] / total; const o = { w, t0: t, t1: t + d, syl: syl[i] }; t += d + gap; return o; });
}
export function lineDuration(text, rate = 4.6) {
  const words = splitWords(text);
  const syl = words.reduce((a, w) => a + syllables(w), 0);
  return Math.max(0.8, syl / rate + 0.07 * words.length + 0.25);
}

// ---------- main bake ----------
// film: normalized { fps, frames, script:[{t, who, do, ...}], cast:{name:{at:[x,z], face}} }, chars: {name: C}
export function bakeFilm(film, chars) {
  const fps = film.fps, N = film.frames, names = Object.keys(chars);
  const out = { frames: {}, steps: [], lines: [], gestures: [], tracks: {} };
  // 1) say lines (durations + word timings) - needed by several layers
  for (const a of film.script) {
    if (a.do !== 'say') continue;
    if (a.audioDur && !a.dur) a.dur = a.audioDur;
    a.dur = a.dur ?? lineDuration(a.text, a.rate);
    a.words = wordTimes(a.text, a.dur);
    out.lines.push({ who: a.who, t0: a.t, t1: a.t + a.dur, text: a.text, words: a.words.map((w) => ({ w: w.w, t0: a.t + w.t0, t1: a.t + w.t1 })), caption: a.caption !== false, style: a.captionStyle, env: a.env || null });
  }
  // 2) locomotion tracks (two passes so turn targets can use other characters' paths)
  const buildTracks = (prev) => {
    const tracks = {};
    for (const nm of names) {
      const C = chars[nm], cs = film.cast[nm] || {};
      const x0 = cs.at ? cs.at[0] : 0, z0 = cs.at ? cs.at[1] : 0, yaw0 = (cs.face ?? 0) * D2R;
      let st = { x: x0, z: z0, yaw: yaw0, feet: standingFeet(C, x0, z0, yaw0) };
      const segs = [], steps = [];
      const acts = film.script.filter((a) => a.who === nm && LOCO.has(a.do)).sort((p, q) => p.t - q.t);
      let tFree = 0;
      for (const a of acts) {
        let t0 = Math.max(a.t, tFree);
        if (a.do === 'place') {
          const yaw = a.face !== undefined ? a.face * D2R : st.yaw;
          const x = a.at ? a.at[0] : st.x, z = a.at ? a.at[1] : st.z;
          st = { x, z, yaw, feet: standingFeet(C, x, z, yaw) };
          segs.push({ t0, t1: t0, end: st, eval: () => idleEval(st), place: true });
          continue;
        }
        if (a.do === 'turn' || a.do === 'face') {
          const target = resolveYaw(a.to ?? a.target ?? a.face, st, t0, prev, names, chars);
          const sg = segTurn(C, st, t0, target, a.dur, steps);
          if (sg) { segs.push(sg); st = sg.end; tFree = sg.t1; }
          continue;
        }
        // walk / run
        const to0 = a.path ? a.path[0] : a.to;
        if (!to0) continue;
        const dir = yawOf(to0[0] - st.x, to0[1] - st.z);
        if (Math.abs(wrapR(dir - st.yaw)) > 100 * D2R) {
          const sg = segTurn(C, st, t0, dir, undefined, steps);
          if (sg) { segs.push(sg); st = sg.end; t0 = sg.t1; }
        }
        const sw = segWalk(C, st, t0, a, steps);
        if (sw) { segs.push(sw); st = sw.end; tFree = sw.t1; a.tEnd = sw.t1; }
        if (a.face !== undefined || a.faceTo !== undefined) {
          const target = resolveYaw(a.faceTo ?? a.face, st, tFree, prev, names, chars);
          const sg = segTurn(C, st, tFree, target, undefined, steps);
          if (sg) { segs.push(sg); st = sg.end; tFree = sg.t1; }
        }
      }
      const init = { x: x0, z: z0, yaw: yaw0, feet: standingFeet(C, x0, z0, yaw0) };
      tracks[nm] = { segs, steps, init, at(t) { let s0 = null; for (const s of segs) { if (t >= s.t0) s0 = s; else break; } if (!s0) return idleEval(init); if (t <= s0.t1) return s0.eval(t); return idleEval(s0.end); } };
    }
    return tracks;
  };
  const tracks = buildTracks(buildTracks(null));
  out.tracks = tracks;
  for (const nm of names) for (const s of tracks[nm].steps) if (s.t >= 0 && s.t < N / fps) out.steps.push({ ...s, who: nm });

  // 3) per-frame body + face
  for (const nm of names) {
    const C = chars[nm];
    const R = rng(hashStr(nm) + 7);
    const seed = R() * 10;
    const acts = film.script.filter((a) => a.who === nm);
    const gests = [];
    for (const a of acts) {
      if (GESTURES[a.do]) gests.push({ ...a, g: GESTURES[a.do], dur: a.dur ?? GESTURES[a.do].dur, side: a.hand || a.side || 'R' });
      if (a.do === 'say' && a.gesture !== false && a.dur > 1.0) {
        const gname = typeof a.gesture === 'string' ? a.gesture : 'talk';
        if (GESTURES[gname]) gests.push({ t: a.t + 0.1, do: gname, g: GESTURES[gname], dur: Math.max(1, a.dur - 0.1), side: a.hand || 'R', auto: typeof a.gesture !== 'string', seed: R() * 6, at: a.at, target: a.target });
      }
    }
    gests.sort((p, q) => (!!p.auto === !!q.auto ? p.t - q.t : (p.auto ? -1 : 1)));
    out.gestures.push(...gests.map((g) => ({ who: nm, do: g.do, t0: g.t, t1: g.t + g.dur })));
    const emos = acts.filter((a) => a.do === 'emotion' || (a.do === 'say' && a.emotion)).map((a) => ({ t: a.t, is: a.is || a.emotion, dur: a.do === 'say' ? (a.holdEmotion ? undefined : a.dur + 0.6) : a.dur, amount: a.amount ?? 1 })).sort((p, q) => p.t - q.t);
    const looks = acts.filter((a) => a.do === 'lookAt' || a.do === 'look').sort((p, q) => p.t - q.t);
    const stances = acts.filter((a) => ['sit', 'stand', 'crouch'].includes(a.do)).sort((p, q) => p.t - q.t);
    const jumps = acts.filter((a) => a.do === 'jump');
    const lines = film.script.filter((a) => a.do === 'say');
    const myLines = lines.filter((a) => a.who === nm);
    // blink schedule
    const blinks = []; { let t = 0.4 + R() * 2; while (t < N / fps + 1) { blinks.push(t); t += 2.2 + R() * 3.2; if (R() < 0.15) { blinks.push(t - 0.32); } } }
    const glances = []; { let t = 1 + R() * 2; while (t < N / fps + 2) { glances.push({ t, yaw: (R() - 0.5) * 24, pitch: (R() - 0.5) * 8 }); t += 2.5 + R() * 3.5; } }
    const frames = [];
    const ch = { j: {}, face: [] };
    for (const jn of FK_JOINTS) ch.j[jn] = [[], [], []];
    const stanceAt = (t) => {
      let cur = 'stand', prev = 'stand', tc = -10, dur = 0.8;
      for (const s of stances) { if (s.t <= t) { prev = cur; cur = s.do; tc = s.t; dur = s.dur ?? (s.do === 'stand' ? 0.9 : 0.8); } }
      const u = ease.inOut(clamp((t - tc) / dur, 0, 1));
      const val = (k) => (k === 'sit' ? [1, 0] : k === 'crouch' ? [0, 1] : [0, 0]);
      const a = val(prev), b = val(cur);
      return { sit: lerp(a[0], b[0], u), crouch: lerp(a[1], b[1], u), moving: u > 0 && u < 1, u, rising: cur === 'stand' && prev !== 'stand' };
    };
    for (let i = 0; i < N; i++) {
      const t = i / fps;
      const L = tracks[nm].at(t);
      const P = {};
      // --- idle base ---
      const br = Math.sin(TAU * t / 3.8 + seed);
      const ws = noise1(t * 0.35, seed, 1);
      P.hips = [0, 0, 1.2 * ws];
      P.spine = [2 + 0.4 * br, 0, -0.6 * ws];
      P.chest = [1.2 * br, 0, -0.5 * ws];
      P.neck = [noise1(t * 0.5, seed + 3, 1.5), noise1(t * 0.4, seed + 5, 2.5), 0];
      P.head = [0, 0, 0];
      P.shoulderL = [0, 0, 0]; P.shoulderR = [0, 0, 0];
      P.armL = [3 + 1.5 * br, 0, 5 + 1.5 * ws]; P.armR = [3 + 1.5 * br, 0, -5 + 1.5 * ws];
      P.foreL = [-12, 0, 0]; P.foreR = [-12, 0, 0];
      P.handL = [0, 0, -3]; P.handR = [0, 0, 3];
      let sh = [0, 0];
      let hand = { L: 'open', R: 'open' };
      // --- gait ---
      const fw = [Math.sin(L.yaw), Math.cos(L.yaw)];
      const fL = (L.feet.L[0] - L.x) * fw[0] + (L.feet.L[1] - L.z) * fw[1];
      const fR = (L.feet.R[0] - L.x) * fw[0] + (L.feet.R[1] - L.z) * fw[1];
      const diff = clamp((fR - fL) / Math.max(0.3, L.stride * 0.5), -1.3, 1.3);
      const g = L.g;
      const swingA = L.run ? 48 : 20;
      P.hips = add3(P.hips, [0, 7 * diff * Math.min(1, g * 1.5), 0]);
      P.chest = add3(P.chest, [0, -5 * diff * Math.min(1, g * 1.5), 0]);
      P.spine = add3(P.spine, [L.lean / D2R * 0.6, 0, 0]);
      P.chest = add3(P.chest, [L.lean / D2R * 0.4, 0, 0]);
      P.neck = add3(P.neck, [-L.lean / D2R * 0.5, 0, 0]);
      if (g > 0.01 || Math.abs(diff) > 0.05) {
        P.armL = add3(P.armL, [-swingA * diff, 0, 0]);
        P.armR = add3(P.armR, [swingA * diff, 0, 0]);
        const bendL = L.run ? -95 : -12 - 14 * Math.max(0, diff), bendR = L.run ? -95 : -12 - 14 * Math.max(0, -diff);
        P.foreL = lerp3(P.foreL, [bendL, 0, 0], Math.min(1, g * 2));
        P.foreR = lerp3(P.foreR, [bendR, 0, 0], Math.min(1, g * 2));
        if (L.run && g > 0.3) hand = { L: 'fist', R: 'fist' };
      }
      // --- stance (sit / crouch) & jump ---
      const sc = stanceAt(t);
      let hipX = L.sway * Math.cos(0), hipY = C.hipBase + L.bob, hipZ = 0, rootY = 0;
      if (sc.sit > 0 || sc.crouch > 0) {
        const sitY = C.ankleH + C.dim.thDrop + C.dim.shin * 0.97 + 0.02 * C.k, sitZ = -0.37 * C.k * (C.dim.thigh / 0.41 / C.k);
        const crY = C.hipBase - 0.34 * C.k, crZ = -0.1 * C.k;
        hipY = lerp(hipY, sitY, sc.sit); hipZ = lerp(0, sitZ, sc.sit);
        hipY = lerp(hipY, crY, sc.crouch); hipZ += crZ * sc.crouch;
        const tr = sc.moving ? Math.sin(Math.PI * sc.u) : 0;
        P.spine = add3(P.spine, [22 * tr + 6 * sc.sit + 26 * sc.crouch, 0, 0]);
        P.chest = add3(P.chest, [6 * tr + 8 * sc.crouch, 0, 0]);
        P.neck = add3(P.neck, [-10 * tr - 18 * sc.crouch, 0, 0]);
        P.armL = lerp3(P.armL, [-26, 0, 10], sc.sit); P.armR = lerp3(P.armR, [-26, 0, -10], sc.sit);
        P.foreL = lerp3(P.foreL, [-48, 20, 0], sc.sit); P.foreR = lerp3(P.foreR, [-48, -20, 0], sc.sit);
        P.armL = lerp3(P.armL, [-30, 0, 14], sc.crouch); P.armR = lerp3(P.armR, [-30, 0, -14], sc.crouch);
        P.foreL = lerp3(P.foreL, [-50, 0, 0], sc.crouch); P.foreR = lerp3(P.foreR, [-50, 0, 0], sc.crouch);
      }
      let footLift = 0, airTuck = 0;
      for (const jp of jumps) {
        const h = jp.height ?? 0.45, dur = jp.dur ?? 1.0, u = t - jp.t;
        if (u < 0 || u > dur + 0.3) continue;
        const ant = 0.22, air = Math.max(0.3, dur - 0.42), land = 0.2;
        if (u < ant) { const k = ease.smooth(u / ant); hipY -= 0.13 * C.k * k; P.spine = add3(P.spine, [14 * k, 0, 0]); P.armL = add3(P.armL, [30 * k, 0, 0]); P.armR = add3(P.armR, [30 * k, 0, 0]); }
        else if (u < ant + air) {
          const v = (u - ant) / air; const y = 4 * h * v * (1 - v);
          rootY += y; footLift += y; airTuck = Math.sin(Math.PI * v);
          hipY -= 0.13 * C.k * (1 - sstep(0, 0.25, v)) + 0.05 * C.k * airTuck;
          P.armL = add3(P.armL, [-40 * Math.sin(Math.PI * Math.min(1, v * 1.6)), 0, 30 * airTuck]); P.armR = add3(P.armR, [-40 * Math.sin(Math.PI * Math.min(1, v * 1.6)), 0, -30 * airTuck]);
        } else if (u < ant + air + land) { const k = Math.sin(Math.PI * (u - ant - air) / land); hipY -= 0.12 * C.k * k; P.spine = add3(P.spine, [12 * k, 0, 0]); }
      }
      // reach limit: keep planted feet reachable
      const reach = (C.dim.thigh + C.dim.shin) * 0.995;
      for (const sd of ['L', 'R']) {
        const f = L.feet[sd];
        const sgn = sd === 'L' ? 1 : -1;
        const hx = L.x + Math.cos(L.yaw) * (C.dim.thX * sgn + hipX) + Math.sin(L.yaw) * hipZ, hz = L.z - Math.sin(L.yaw) * (C.dim.thX * sgn + hipX) + Math.cos(L.yaw) * hipZ;
        const dh = Math.hypot(f[0] - hx, f[1] - hz);
        const fy = C.ankleH + f[3] + footLift;
        if (dh < reach) hipY = Math.min(hipY, fy - rootY + Math.sqrt(reach * reach - dh * dh) + C.dim.thDrop);
      }
      // --- emotions (cross-faded) ---
      let face = {}; let emoAdd = {}; let emoSh = [0, 0];
      {
        let cur = { is: 'neutral', t: -10, amount: 1 }, prevE = { is: 'neutral', amount: 1 };
        for (const e of emos) {
          if (e.t <= t) { prevE = cur; cur = e; }
          if (e.dur !== undefined && e.t + e.dur <= t && cur === e) { prevE = e; cur = { is: 'neutral', t: e.t + e.dur, amount: 1 }; }
        }
        const u = ease.smooth(clamp((t - cur.t) / 0.35, 0, 1));
        const A = EMOTIONS[prevE.is] || EMOTIONS.neutral, B = EMOTIONS[cur.is] || EMOTIONS.neutral;
        const keys = new Set([...Object.keys(A.face), ...Object.keys(B.face)]);
        for (const k of keys) face[k] = lerp((A.face[k] || 0) * (prevE.amount ?? 1), (B.face[k] || 0) * (cur.amount ?? 1), u);
        for (const [jn, v] of Object.entries(A.add || {})) emoAdd[jn] = add3(emoAdd[jn] || [0, 0, 0], v, 1 - u);
        for (const [jn, v] of Object.entries(B.add || {})) emoAdd[jn] = add3(emoAdd[jn] || [0, 0, 0], v, u);
        emoSh = [lerp((A.sh || [0, 0])[0], (B.sh || [0, 0])[0], u), lerp((A.sh || [0, 0])[1], (B.sh || [0, 0])[1], u)];
      }
      for (const [jn, v] of Object.entries(emoAdd)) P[jn] = add3(P[jn], v);
      sh = add3([...sh, 0], [...emoSh, 0]).slice(0, 2);
      // --- gestures ---
      for (const ga of gests) {
        const u = t - ga.t;
        if (u < 0 || u > ga.dur) continue;
        const fade = ga.g.fade ?? 0.3;
        const w = ease.smooth(clamp(u / fade, 0, 1)) * ease.smooth(clamp((ga.dur - u) / (fade + 0.05), 0, 1)) * (ga.amount ?? 1);
        let r = ga.g.f(u, { seed: ga.seed ?? seed, ...ga }, ga.dur);
        if (ga.g.aim) r = aimGesture(r, ga, C, L, hipY, t, tracks, chars, P);
        if (!ga.g.both && ga.side === 'L') r = mirrorResult(r);
        if (r.ik) for (const [sd, q] of Object.entries(r.ik)) {
          const realSide = !ga.g.both && ga.side === 'L' ? (sd === 'R' ? 'L' : 'R') : sd;
          const sol = solveArm(C, realSide, q.at, q.pole || [-0.4, -1, -0.2], (q.twist || 0) * (realSide === 'L' ? -1 : 1));
          P['arm' + realSide] = lerp3(P['arm' + realSide], sol.arm, w);
          P['fore' + realSide] = lerp3(P['fore' + realSide], sol.fore, w);
          if (q.hand) P['hand' + realSide] = lerp3(P['hand' + realSide], realSide === 'L' ? [q.hand[0], -q.hand[1], -q.hand[2]] : q.hand, w);
        }
        if (r.pose) for (const [jn, v] of Object.entries(r.pose)) P[jn] = lerp3(P[jn], v, w);
        if (r.add) for (const [jn, v] of Object.entries(r.add)) P[jn] = add3(P[jn], v, w);
        if (r.sh) sh = [sh[0] + r.sh[0] * w, sh[1] + r.sh[1] * w];
        if (r.face) for (const [k, v] of Object.entries(r.face)) face[k] = lerp(face[k] || 0, v, w);
        if (r.hand && w > 0.5) hand = { ...hand, ...r.hand };
      }
      // --- speech: mouth + head beats ---
      for (const ln of myLines) {
        const u = t - ln.t;
        if (u < -0.05 || u > ln.dur + 0.1) continue;
        let open = 0;
        if (ln.env) {
          const k = Math.floor(u * ln.envRate);
          open = k >= 0 && k < ln.env.length ? clamp(ln.env[k] * 1.25, 0, 1) * 0.75 : 0;
        } else {
          for (const wd of ln.words) {
            if (u < wd.t0 || u > wd.t1) continue;
            const x = (u - wd.t0) / (wd.t1 - wd.t0) * wd.syl;
            const k = Math.floor(x), fr = x - k;
            const amp = 0.28 + 0.4 * (0.5 + 0.5 * Math.sin(k * 2.3 + wd.t0 * 7 + seed));
            open = amp * Math.pow(Math.sin(Math.PI * fr), 1.4);
          }
        }
        face.open = Math.max(face.open || 0, open);
        face.mouthWide = (face.mouthWide || 0) + 0.15 * open;
        const beat = noise1(u * 3.1, seed + 9, 1);
        P.head = add3(P.head, [3.5 * beat + 2 * open, 2 * noise1(u * 1.7, seed + 4, 1), 1.5 * noise1(u * 1.1, seed + 8, 1)]);
        face.browUp = (face.browUp || 0) + 0.25 * Math.max(0, noise1(u * 1.3, seed + 2, 1));
      }
      // --- look-at ---
      const look = lookTargetAt(nm, t, looks, lines, tracks, chars, names);
      let eyeYaw = face.lookYaw || 0, eyePitch = face.lookPitch || 0;
      const headH = hipY + C.dim.spine + C.dim.chest + C.dim.neck + C.dim.headPivot + 0.11 * C.hs + rootY;
      if (look) {
        const tp = targetPoint(look, t, tracks, chars);
        if (tp) {
          const dx = tp[0] - L.x, dz = tp[2] - L.z, dy = tp[1] - headH;
          let yawRel = wrapR(yawOf(dx, dz) - L.yaw - (P.hips[1] + P.spine[1] + P.chest[1]) * D2R) / D2R;
          const pitch = -Math.atan2(dy, Math.max(0.2, Math.hypot(dx, dz))) / D2R;
          yawRel = clamp(yawRel, -150, 150);
          const chestY = clamp(yawRel * 0.25, -30, 30);
          const rest = yawRel - chestY;
          const neckY = clamp(rest * 0.45, -38, 38), headY = clamp(rest * 0.55, -45, 45);
          P.chest = add3(P.chest, [0, chestY, 0]);
          P.neck = add3(P.neck, [clamp(pitch * 0.4, -16, 18), neckY, 0]);
          P.head = add3(P.head, [clamp(pitch * 0.6, -25, 28), headY, 0]);
          eyeYaw += clamp(rest - neckY - headY, -28, 28) * 0.9;
          eyePitch += clamp(pitch - clamp(pitch * 0.4, -16, 18) - clamp(pitch * 0.6, -25, 28), -20, 20);
        }
      } else {
        // idle glances
        let gl = null; for (const q of glances) if (q.t <= t) gl = q;
        if (gl && t - gl.t < 1.6) { const k = Math.sin(Math.PI * clamp((t - gl.t) / 1.6, 0, 1)); P.head = add3(P.head, [gl.pitch * k * 0.5, gl.yaw * k * 0.6, 0]); eyeYaw += gl.yaw * k * 0.5; eyePitch += gl.pitch * k * 0.4; }
      }
      // blinks
      let blink = face.blink || 0;
      for (const b of blinks) { const u = t - b; if (u >= 0 && u < 0.17) blink = Math.max(blink, u < 0.06 ? u / 0.06 : u < 0.09 ? 1 : 1 - (u - 0.09) / 0.08); }
      face.blink = clamp(blink, 0, 1);
      face.lookYaw = eyeYaw; face.lookPitch = eyePitch;
      // store channels
      for (const jn of FK_JOINTS) { const v = P[jn] || [0, 0, 0]; ch.j[jn][0].push(v[0] * D2R); ch.j[jn][1].push(v[1] * D2R); ch.j[jn][2].push(v[2] * D2R); }
      frames.push({ root: [L.x, rootY, L.z, L.yaw], hip: [hipX, hipY, hipZ], sh, foot: { L: [L.feet.L[0], C.ankleH + L.feet.L[3] + footLift, L.feet.L[1], L.feet.L[2], L.feet.L[4] - airTuck * 0.3], R: [L.feet.R[0], C.ankleH + L.feet.R[3] + footLift, L.feet.R[1], L.feet.R[2], L.feet.R[4] - airTuck * 0.3] }, face, hand });
      ch.face.push(face);
    }
    // spring follow-through on FK channels
    const SPR = { hips: [26, 0.9], spine: [20, 0.85], chest: [17, 0.8], neck: [13, 0.75], head: [11, 0.7], shoulderL: [20, 0.8], shoulderR: [20, 0.8], armL: [15, 0.62], armR: [15, 0.62], foreL: [22, 0.6], foreR: [22, 0.6], handL: [26, 0.6], handR: [26, 0.6] };
    for (const jn of FK_JOINTS) {
      const [om, ze] = SPR[jn];
      const f = ch.j[jn].map((arr) => springArray(arr, fps, om, ze));
      for (let i = 0; i < N; i++) { frames[i].j = frames[i].j || {}; frames[i].j[jn] = [f[0][i], f[1][i], f[2][i]]; }
    }
    // eyes: quick saccade-like smoothing
    const ey = springArray(ch.face.map((f) => f.lookYaw || 0), fps, 34, 0.9), ep = springArray(ch.face.map((f) => f.lookPitch || 0), fps, 34, 0.9);
    for (let i = 0; i < N; i++) { frames[i].face.lookYaw = ey[i]; frames[i].face.lookPitch = ep[i]; }
    out.frames[nm] = frames;
  }
  return out;
}

function resolveYaw(to, st, t, tracks, names, chars) {
  if (to === undefined || to === null) return st.yaw;
  if (typeof to === 'number') return to * D2R;
  if (to === 'camera' || to === 'front') return 0;
  if (to === 'back') return Math.PI;
  if (Array.isArray(to)) return yawOf(to[0] - st.x, to[1] - st.z);
  if (typeof to === 'string' && names.includes(to)) {
    const p = tracks && tracks[to] ? tracks[to].at(t) : null;
    const tx = p ? p.x : 0, tz = p ? p.z : 0;
    return yawOf(tx - st.x, tz - st.z);
  }
  return st.yaw;
}

function lookTargetAt(nm, t, looks, lines, tracks, chars, names) {
  let cur = 'auto';
  for (const a of looks) if (a.t <= t) cur = a.target ?? a.at ?? a.to ?? null;
  if (cur && cur !== 'auto') return cur;
  if (cur === null) return null;
  // auto: look at whoever is speaking, else at the person you are talking to
  for (const ln of lines) if (ln.who !== nm && t >= ln.t - 0.2 && t <= ln.t + ln.dur + 0.4) return ln.who;
  for (const ln of lines) if (ln.who === nm && t >= ln.t - 0.2 && t <= ln.t + ln.dur + 0.2) {
    if (ln.to) return ln.to;
    let best = null, bd = 5;
    const me = tracks[nm].at(t);
    for (const o of names) { if (o === nm) continue; const p = tracks[o].at(t); const d = Math.hypot(p.x - me.x, p.z - me.z); if (d < bd) { bd = d; best = o; } }
    return best;
  }
  return null;
}

function targetPoint(target, t, tracks, chars) {
  if (Array.isArray(target)) return target.length === 3 ? target : [target[0], 1.5, target[1]];
  if (target === 'camera') return probes.camAt ? probes.camAt(t) : [0, 1.55, 6];
  if (typeof target === 'string') {
    const [nm, part] = target.split('.');
    const C = chars[nm]; if (!C) return null;
    const p = tracks[nm].at(t);
    const y = part === 'hand' ? C.hipBase * 0.95 : part === 'feet' ? 0.05 : C.hipBase + C.dim.spine + C.dim.chest + C.dim.neck + C.dim.headPivot + 0.1 * C.hs;
    return [p.x, y, p.z];
  }
  return null;
}

function aimGesture(r, ga, C, L, hipY, t, tracks, chars, P) {
  const tp = targetPoint(ga.at ?? ga.target ?? ga.to ?? [L.x + Math.sin(L.yaw) * 3, 1.3, L.z + Math.cos(L.yaw) * 3], t, tracks, chars);
  if (!tp) return r;
  const side = ga.side === 'L' ? 'L' : 'R';
  const sg = side === 'L' ? 1 : -1;
  const yawTot = L.yaw + ((P.hips[1] + P.spine[1] + P.chest[1]) * D2R);
  const shY = hipY + C.dim.spine + C.dim.chest + C.dim.shY;
  const sx = L.x + Math.cos(yawTot) * C.dim.shX * sg, sz = L.z - Math.sin(yawTot) * C.dim.shX * sg;
  let dx = tp[0] - sx, dy = tp[1] - shY, dz = tp[2] - sz;
  // into chest-local space (yaw only)
  const c = Math.cos(-yawTot), s = Math.sin(-yawTot);
  const lx = dx * c + dz * s, lz = -dx * s + dz * c;
  const len = Math.hypot(lx, dy, lz) || 1;
  const d = [lx / len, dy / len, lz / len];
  const b = Math.asin(clamp(d[0], -1, 1)) / D2R;
  const a = Math.atan2(-d[2], -d[1]) / D2R;
  const pose = { ...(r.pose || {}) };
  // computed for the actual side; mirrorResult will flip y/z for L, so pre-flip here
  if (side === 'R') pose.armR = [a, 90, b];
  else pose.armR = [a, 90, -b];
  return { ...r, pose };
}

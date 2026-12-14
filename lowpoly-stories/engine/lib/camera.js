// Low-Poly Stories - shot list -> per-frame camera (position, look target, fov, roll).
// Shot types: closeup, medium, cowboy, full, wide, establish, twoShot, ots, follow, top, static, extreme.
// Moves: pushIn, pullOut, orbit, dollyLeft, dollyRight, craneUp, craneDown, zoomIn, zoomOut, tiltUp, tiltDown.
import { D2R, clamp, lerp, ease, noise1, hashStr } from './core.js';

// how much the background melts away behind the subject, per shot type (0 = all sharp)
const DOF = { extreme: 1, closeup: 1, medium: 0.85, cowboy: 0.65, full: 0.5, follow: 0.5, ots: 0.8, twoShot: 0.45, static: 0.55, wide: 0.15, establish: 0, top: 0 };
const EXTENT = { extreme: 0.26, closeup: 0.58, medium: 1.05, cowboy: 1.4, full: 2.2, wide: 3.4, establish: 5.2 };
const v3 = (x = 0, y = 0, z = 0) => [x, y, z];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const addv = (a, b, s = 1) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s];
const len = (a) => Math.hypot(a[0], a[1], a[2]);
const lerpv = (a, b, u) => [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];

export function normalizeShots(list, duration) {
  const shots = (list || []).map((s) => (Array.isArray(s) ? { t: s[0], type: s[1], ...(s[2] || {}) } : { ...s }))
    .filter((s) => s.type !== 'shake' && s.type !== 'punch').sort((a, b) => a.t - b.t);
  if (!shots.length || shots[0].t > 0) shots.unshift({ t: 0, type: 'establish', on: 'all' });
  shots.forEach((s, i) => { s.t1 = i + 1 < shots.length ? shots[i + 1].t : duration; });
  const fx = (list || []).map((s) => (Array.isArray(s) ? { t: s[0], type: s[1], ...(s[2] || {}) } : { ...s })).filter((s) => s.type === 'shake' || s.type === 'punch');
  return { shots, fx };
}

// subj: { name: { head:[[x,y,z]...], chest, hips, feet, yaw:[...] } } per frame
export function buildCameraTrack(film, subj, opts) {
  const { fps, N, aspect } = opts;
  const { shots, fx } = normalizeShots(film.camera, N / fps);
  const baseFov = film.fov || (aspect < 1 ? 40 : 30);
  const names = Object.keys(subj);
  const track = new Array(N);
  const tanH = (fov) => Math.tan(fov * D2R / 2);
  const hTan = (fov) => tanH(fov) * aspect;
  const anchor = (spec, i, def = 'head') => {
    if (Array.isArray(spec)) return spec.length === 3 ? spec : [spec[0], 1.2, spec[1]];
    const [nm, part] = String(spec).split('.');
    const S = subj[nm]; if (!S) return [0, 1.2, 0];
    const p = part || def;
    const k = clamp(i, 0, N - 1);
    if (p === 'feet' || p === 'ground') return S.feet[k];
    if (p === 'chest' || p === 'body') return S.chest[k];
    if (p === 'hips') return S.hips[k];
    if (p === 'handR' || p === 'handL') return S[p][k];
    return S.head[k];
  };
  const subjectsOf = (s) => {
    if (!s.on || s.on === 'all') return names;
    return Array.isArray(s.on) && typeof s.on[0] === 'string' ? s.on : [s.on];
  };

  for (let si = 0; si < shots.length; si++) {
    const s = shots[si];
    const i0 = Math.round(s.t * fps), i1 = Math.min(N, Math.round(s.t1 * fps));
    if (i1 <= i0) continue;
    const dur = Math.max(1 / fps, s.t1 - s.t);
    const fov0 = s.fov || (s.type === 'ots' ? baseFov * 0.85 : baseFov);
    const who = subjectsOf(s);
    const az0 = (s.angle ?? s.az ?? (s.type === 'ots' ? 0 : 20)) * D2R;
    const elev = s.height ?? ({ low: -0.55, high: 1.2, eye: 0, top: 0 }[s.level] ?? 0);
    const track0 = s.lock ? i0 : null;
    // smoothing state per shot
    let sp = null, sl = null;
    const kPos = s.type === 'follow' ? 0.12 : 0.22, kLook = 0.25;
    for (let i = i0; i < i1; i++) {
      const ii = track0 ?? i;
      const u = (i - i0) / Math.max(1, i1 - i0 - 1);
      const mv = s.move ? ease[s.ease || 'inOut'](clamp(u, 0, 1)) : 0;
      let pos, look, fov = fov0, roll = (s.dutch || 0) * D2R;
      const amt = s.amount;
      if (s.type === 'static') {
        pos = s.pos || [0, 1.6, 6];
        look = s.look ? anchor(s.look, ii) : [0, 1.2, 0];
      } else if (s.type === 'twoShot' || s.type === 'wide' || s.type === 'establish' || (who.length > 1 && s.type !== 'ots')) {
        const pts = who.map((n) => anchor(n + '.head', ii));
        const feet = who.map((n) => anchor(n + '.feet', ii));
        let c = [0, 0, 0]; pts.forEach((p) => { c = addv(c, p, 1 / pts.length); });
        // group shots look from the audience side (+Z) unless told otherwise; twoShot looks across the line between two people
        let baseYaw = 0;
        if (s.facing) { let fx2 = 0, fz2 = 0; who.forEach((n) => { const y = subj[n].yaw[clamp(ii, 0, N - 1)]; fx2 += Math.sin(y); fz2 += Math.cos(y); }); if (Math.hypot(fx2, fz2) > 0.3) baseYaw = Math.atan2(fx2, fz2); }
        if (who.length === 2 && s.type === 'twoShot') {
          const d = sub(pts[1], pts[0]); const perp = Math.atan2(-d[2], d[0]);
          baseYaw = Math.cos(perp) >= Math.cos(perp + Math.PI) ? perp : perp + Math.PI;
          if (s.side === 'other') baseYaw += Math.PI;
        }
        if (s.world !== undefined) baseYaw = s.world * D2R;
        const az = baseYaw + az0 + (s.move === 'orbit' || s.move === 'arc' ? (amt ?? 35) * D2R * mv : 0);
        const dir = [Math.sin(az), 0, Math.cos(az)];
        const right = [Math.cos(az), 0, -Math.sin(az)];
        let halfW = 0.45, top = -1e9, bottom = 1e9;
        pts.forEach((p) => { const r = (p[0] - c[0]) * right[0] + (p[2] - c[2]) * right[2]; halfW = Math.max(halfW, Math.abs(r) + 0.62); top = Math.max(top, p[1] + 0.25); });
        feet.forEach((p) => { bottom = Math.min(bottom, p[1]); });
        const ext = s.type === 'establish' ? EXTENT.establish : s.type === 'wide' ? EXTENT.wide : Math.max(EXTENT[s.frame || 'full'] || 2.2, top - bottom + 0.4);
        let dist = Math.max(halfW / hTan(fov), (ext / 2) / tanH(fov));
        dist *= s.move === 'pushIn' ? lerp(1.18, 0.86, mv) : s.move === 'pullOut' ? lerp(0.86, 1.22, mv) : 1;
        dist *= s.zoom ? 1 / s.zoom : 1;
        const lookY = s.type === 'establish' || s.type === 'wide' ? lerp(bottom, top, 0.42) : lerp(bottom, top, 0.55);
        const camY = lookY + (s.type === 'establish' ? 1.6 : s.type === 'wide' ? 0.7 : 0.15) + elev;
        look = [c[0], lookY, c[2]];
        pos = addv([c[0], camY, c[2]], dir, dist);
      } else if (s.type === 'ots') {
        const A = s.from || who[0], B = s.on && s.on !== A ? (Array.isArray(s.on) ? s.on[1] : s.on) : names.find((n) => n !== A);
        const a = anchor(A + '.head', ii), b = anchor((B || A) + '.head', ii);
        const d = sub(b, a); const hd = Math.hypot(d[0], d[2]) || 1;
        const f = [d[0] / hd, 0, d[2] / hd], r = [f[2], 0, -f[0]];
        const side = s.side === 'left' ? 1 : -1;
        pos = addv(addv(addv(a, f, -0.62), r, 0.34 * side), [0, 1, 0], 0.06 + elev * 0.3);
        look = addv(b, [0, -0.06, 0]);
        fov = fov0;
      } else {
        // single-subject framing
        const n = who[0];
        const face = anchor(n + '.head', ii), body = anchor(n + '.chest', ii), feet = anchor(n + '.feet', ii);
        const typ = s.type === 'follow' ? (s.frame || 'full') : s.type;
        const ext = (EXTENT[typ] || EXTENT.medium) * (s.extent || 1);
        let tgt;
        if (typ === 'extreme') tgt = face;
        else if (typ === 'closeup') tgt = addv(face, [0, -0.035, 0]);
        else if (typ === 'medium') tgt = lerpv(face, body, 0.75);
        else if (typ === 'cowboy') tgt = lerpv(body, feet, 0.2);
        else tgt = lerpv(face, feet, 0.47);
        const iy = s.lockAngle === false ? ii : Math.min(i1 - 1, i0 + Math.round(Math.min(1.0 * fps, 0.4 * (i1 - i0))));
        const yaw = s.world !== undefined ? s.world * D2R : (s.rel === 'body' || !subj[n].faceYaw ? subj[n].yaw : subj[n].faceYaw)[clamp(iy, 0, N - 1)];
        const az = yaw + az0 + (s.move === 'orbit' || s.move === 'arc' ? (amt ?? 40) * D2R * mv : 0);
        const dir = [Math.sin(az), 0, Math.cos(az)], right = [Math.cos(az), 0, -Math.sin(az)];
        let dist = (ext / 2) / tanH(fov);
        dist *= s.move === 'pushIn' ? lerp(1.22, 0.82, mv) : s.move === 'pullOut' ? lerp(0.82, 1.25, mv) : 1;
        if (s.move === 'zoomIn') fov = fov0 * lerp(1.08, 0.78, mv);
        if (s.move === 'zoomOut') fov = fov0 * lerp(0.78, 1.08, mv);
        const camY = (typ === 'full' || typ === 'cowboy' ? lerp(tgt[1], face[1], 0.45) : tgt[1] + 0.02) + elev;
        pos = addv([tgt[0], camY, tgt[2]], dir, dist);
        look = tgt;
        if (s.type === 'top') { pos = addv(tgt, [0, dist, 0.001]); }
        if (s.move === 'dollyLeft' || s.move === 'dollyRight') pos = addv(pos, right, (s.move === 'dollyLeft' ? 1 : -1) * (amt ?? 0.6) * (mv - 0.5));
        if (s.move === 'craneUp' || s.move === 'craneDown') pos = addv(pos, [0, 1, 0], (s.move === 'craneUp' ? 1 : -1) * (amt ?? 0.8) * (mv - 0.5));
        if (s.move === 'tiltUp' || s.move === 'tiltDown') look = addv(look, [0, 1, 0], (s.move === 'tiltUp' ? 1 : -1) * (amt ?? 0.5) * (mv - 0.5));
        if (s.offset) { pos = addv(pos, right, s.offset); look = addv(look, right, s.offset * 0.6); }
      }
      // smoothing (reset at each cut)
      if (!sp || s.snap) { sp = pos.slice(); sl = look.slice(); }
      else { sp = lerpv(sp, pos, s.type === 'static' ? 1 : kPos); sl = lerpv(sl, look, s.type === 'static' ? 1 : kLook); }
      const dofK = film.dof === false ? 0 : (typeof film.dof === 'number' ? film.dof : 1);
      track[i] = { pos: sp.slice(), look: sl.slice(), fov, roll, shot: si, shake: s.shake ?? film.shake ?? 0, dof: (s.dof ?? DOF[s.type] ?? 0.4) * dofK };
    }
    // smooth blend from the previous shot instead of a cut
    if (s.blend && si > 0) {
      const nb = Math.round(s.blend * fps);
      const prev = track[i0 - 1];
      if (prev) for (let k = 0; k < nb && i0 + k < i1; k++) {
        const u = ease.inOut((k + 1) / (nb + 1)), T = track[i0 + k];
        T.pos = lerpv(prev.pos, T.pos, u); T.look = lerpv(prev.look, T.look, u); T.fov = lerp(prev.fov, T.fov, u); T.dof = lerp(prev.dof, T.dof, u);
      }
    }
  }
  for (let i = 0; i < N; i++) if (!track[i]) track[i] = track[i - 1] || { pos: [0, 1.6, 6], look: [0, 1.2, 0], fov: baseFov, roll: 0, shake: 0, dof: 0 };
  // handheld shake + impact shakes + punch-in zooms
  const seed = hashStr(film.title || 'film') % 100;
  for (let i = 0; i < N; i++) {
    const t = i / fps, T = track[i];
    let amp = T.shake, punch = 1;
    for (const e of fx) {
      const u = t - e.t, d = e.dur ?? (e.type === 'punch' ? 0.35 : 0.5);
      if (u < 0 || u > d + 0.6) continue;
      if (e.type === 'shake') amp += (e.amount ?? 1) * Math.exp(-u * 6 / Math.max(0.2, d)) * 3;
      if (e.type === 'punch') punch *= u < d ? 1 / lerp(1, e.amount ?? 1.18, ease.out(clamp(u / 0.08, 0, 1))) : 1 / lerp(e.amount ?? 1.18, 1, ease.inOut(clamp((u - d) / 0.4, 0, 1)));
    }
    if (amp > 0) {
      const a = 0.012 * amp;
      T.pos = addv(T.pos, [noise1(t * 5.1, seed, a), noise1(t * 4.7, seed + 3, a), noise1(t * 5.3, seed + 7, a * 0.5)]);
      T.look = addv(T.look, [noise1(t * 3.9, seed + 11, a * 0.8), noise1(t * 4.3, seed + 13, a * 0.8), 0]);
      T.roll += noise1(t * 2.9, seed + 17, 0.4 * D2R * amp);
    }
    T.fov *= punch;
  }
  return { track, shots };
}

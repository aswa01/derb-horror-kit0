// Low-Poly Stories - film/scene runtime: builds the set, cast, bake, camera and overlay, then renders frames on demand.
import * as THREE from 'three';
import { makeStyle } from './styles.js';
import { createPost } from './post.js';
import { buildCharacter } from './character.js';
import { applyFrame, anchorWorld } from './rig.js';
import { bakeFilm, lineDuration, probes } from './animate.js';
import { buildCameraTrack, normalizeShots } from './camera.js';
import { buildSet, makeProp } from './sets.js';
import { createOverlay, normalizeGraphics, loadFonts } from './mograph.js';
import { clamp, lerp, ease, D2R } from './core.js';

export const FORMATS = { shorts: [1080, 1920], reel: [1080, 1920], tiktok: [1080, 1920], vertical: [1080, 1920], youtube: [1920, 1080], landscape: [1920, 1080], square: [1080, 1080] };

export function normalizeFilm(raw, over = {}) {
  const f = { ...raw };
  f.style = 'lowpoly';
  f.fps = +(over.fps || raw.fps || 30);
  const fmt = FORMATS[over.format || raw.format] || FORMATS.shorts;
  f.size = over.size || raw.size || fmt;
  f.cast = {};
  for (const [nm, c] of Object.entries(raw.cast || {})) f.cast[nm] = { ...c };
  const props = {};
  for (const p of (raw.set && raw.set.props) || []) if (p.id) props[p.id] = p;
  f.script = (raw.script || []).map((s) => {
    if (!Array.isArray(s)) return { ...s, do: s.do || s.action };
    const [t, who, act, a, b] = s;
    if (typeof a === 'string') return { t, who, do: act, text: a, ...(b || {}) };
    return { t, who, do: act, ...(a || {}) };
  }).sort((a, b) => a.t - b.t);
  const env = (typeof window !== 'undefined' && window.__voiceEnv) || {};
  for (const a of f.script) if (a.do === 'say' && a.audio && env[a.audio]) { a.env = env[a.audio].env; a.envRate = env[a.audio].rate; a.audioDur = env[a.audio].dur; }
  f.graphics = normalizeGraphics(raw.graphics);
  // duration: explicit or the end of the last event + 1s
  let end = 0;
  for (const a of f.script) end = Math.max(end, a.t + (a.dur ?? (a.do === 'say' ? (a.audioDur || lineDuration(a.text)) : a.do === 'walk' || a.do === 'run' ? 4 : 1.5)));
  for (const g of f.graphics) end = Math.max(end, g.t + g.dur);
  for (const c of raw.camera || []) end = Math.max(end, (Array.isArray(c) ? c[0] : c.t) + 1);
  f.duration = +(over.duration || raw.duration || Math.ceil((end + 1) * 2) / 2);
  f.frames = Math.round(f.duration * f.fps);
  f.propIds = props;
  return f;
}

export async function createFilm(raw, params = {}) {
  const film = normalizeFilm(raw, params);
  if (params.noDof) film.dof = false;
  const [W, H] = film.size;
  const scale = params.scale || 1;
  const w = Math.round(W * scale), h = Math.round(H * scale);
  if (!params.shared) await loadFonts();
  const S = makeStyle('lowpoly', film.styleOptions || {});
  // a renderer can be shared by the scenes of an episode (params.shared)
  const shared = params.shared || {};
  const renderer = shared.renderer || new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  if (!shared.renderer) { renderer.setPixelRatio(1); renderer.setSize(w, h, false); }
  S.setupRenderer(renderer);
  const post = shared.post || createPost(renderer, w, h);
  const scene = new THREE.Scene();
  const set = buildSet(S, scene, film.set || 'studio');
  // cast
  const chars = {};
  for (const [nm, spec] of Object.entries(film.cast)) { const C = buildCharacter(S, spec, nm); scene.add(C.root); chars[nm] = C; }
  // props with an id can be animated from the script: [t, 'chest1', 'open'], 'move', 'spin', 'hide', 'show'
  const propObjs = {};
  for (const [id, p] of Object.entries(film.propIds)) {
    const g = makeProp(S, p.type, p); g.name = 'propid:' + id; scene.add(g); propObjs[id] = { obj: g, base: g.position.clone(), rot0: g.rotation.y };
  }
  // held props: attach to hands, visible within hold intervals
  const held = [];
  for (const a of film.script.filter((q) => q.do === 'hold')) {
    const C = chars[a.who]; if (!C) continue;
    const side = a.hand || 'R';
    const g = makeProp(S, a.prop || 'phone', { ...a, at: undefined, rot: undefined });
    g.position.set(0, -0.11 * C.k, 0.03 * C.k); g.rotation.set(-Math.PI / 2 + (a.tilt || 0) * D2R, 0, 0);
    if (a.prop === 'sword') g.rotation.set(-Math.PI / 2, 0, 0);
    if (a.prop === 'cup' || a.prop === 'teaGlass' || a.prop === 'lantern' || a.prop === 'teapot') { g.rotation.set(0, 0, 0); g.position.set(side === 'R' ? 0.03 * C.k : -0.03 * C.k, -0.16 * C.k, 0.04 * C.k); }
    if (a.prop === 'phone') { g.rotation.set(-0.3, side === 'R' ? 0.4 : -0.4, 0); g.position.set(0, -0.14 * C.k, 0.04 * C.k); }
    if (a.scale) g.scale.setScalar(a.scale);
    C.J['hand' + side].add(g);
    const rel = film.script.find((q) => q.who === a.who && (q.do === 'drop' || q.do === 'release') && q.t > a.t && (!q.prop || q.prop === a.prop));
    held.push({ g, t0: a.t, t1: rel ? rel.t : 1e9 });
  }
  const vis = {};
  for (const nm of Object.keys(chars)) {
    const ev = film.script.filter((q) => q.who === nm && (q.do === 'hide' || q.do === 'show')).map((q) => ({ t: q.t, on: q.do === 'show' }));
    const start = film.cast[nm].hidden ? false : true;
    vis[nm] = (t) => { let v = start; for (const e of ev) if (e.t <= t) v = e.on; return v; };
  }
  // bake -> subject anchors -> camera track (twice when characters look into the camera)
  const t0 = performance.now();
  const N = film.frames, fps = film.fps;
  const tmp = new THREE.Vector3();
  const pass = () => {
    const bake = bakeFilm(film, chars);
    const subj = {};
    for (const nm of Object.keys(chars)) subj[nm] = { head: [], chest: [], hips: [], feet: [], handL: [], handR: [], yaw: [], faceYaw: [] };
    for (let i = 0; i < N; i++) {
      for (const [nm, C] of Object.entries(chars)) {
        const F = bake.frames[nm][i];
        applyFrame(C, F);
        const s = subj[nm];
        s.head.push(anchorWorld(C, 'face', tmp).toArray());
        s.chest.push(anchorWorld(C, 'chest', tmp).toArray());
        s.hips.push(anchorWorld(C, 'hips', tmp).toArray());
        s.feet.push([F.root[0], 0, F.root[2]]);
        s.handL.push(anchorWorld(C, 'handL', tmp).toArray());
        s.handR.push(anchorWorld(C, 'handR', tmp).toArray());
        s.yaw.push(F.root[3]);
        C.J.head.getWorldDirection(tmp); s.faceYaw.push(Math.atan2(tmp.x, tmp.z));
      }
    }
    const cam = buildCameraTrack(film, subj, { fps, N, aspect: W / H });
    return { bake, subj, cam };
  };
  probes.camAt = null;
  let P1 = pass();
  if (film.script.some((a) => (a.do === 'lookAt' || a.do === 'look') && (a.target === 'camera' || a.at === 'camera'))) {
    const tr = P1.cam.track;
    probes.camAt = (t) => tr[clamp(Math.round(t * fps), 0, N - 1)].pos;
    P1 = pass();
    probes.camAt = null;
  }
  const { bake, cam } = P1;
  const tBake = performance.now() - t0;
  // keep the camera out of buildings: slide it toward its target until it is outside every blocker
  if (set.blockers && set.blockers.length) {
    const ray = new THREE.Ray(), pv = new THREE.Vector3(), lv = new THREE.Vector3(), hit = new THREE.Vector3();
    for (const T of cam.track) {
      pv.set(...T.pos); lv.set(...T.look);
      if (!set.blockers.some((b) => b.containsPoint(pv))) continue;
      const dist = pv.distanceTo(lv);
      ray.set(lv, pv.clone().sub(lv).normalize());
      let best = dist;
      for (const b of set.blockers) { if (b.containsPoint(lv)) continue; if (ray.intersectBox(b, hit)) best = Math.min(best, hit.distanceTo(lv)); }
      const p2 = lv.clone().addScaledVector(ray.direction, Math.max(0.4, best - 0.15));
      T.pos = p2.toArray();
    }
  }
  const camera = new THREE.PerspectiveCamera(40, W / H, 0.05, 500);
  // overlay
  const images = {};
  for (const g of film.graphics) if (g.type === 'image' && g.src && !images[g.src]) {
    const img = new Image(); img.src = (params.filmBase || '/film/') + g.src;
    try { await img.decode(); images[g.src] = img; } catch (e) { console.log('LOG image failed', g.src); }
  }
  const overlay = createOverlay({ W: w, H: h, style: film.style, fps, duration: film.duration, graphics: film.graphics, lines: bake.lines, film, images });
  const out = shared.canvas || document.createElement('canvas'); if (!shared.canvas) { out.width = w; out.height = h; }
  const ctx = shared.ctx || out.getContext('2d');

  const project = (spec) => {
    if (Array.isArray(spec) && spec.length === 2) return { x: spec[0] * w, y: spec[1] * h, on: true, scale: 1 };
    let p;
    if (Array.isArray(spec)) p = new THREE.Vector3(...spec);
    else {
      const [nm, part] = String(spec || '').split('.');
      const pid = propObjs[nm];
      if (pid) { p = pid.obj.getWorldPosition(new THREE.Vector3()); p.y += (part === 'top' ? 0.6 : 0.3); }
      else { const C = chars[nm]; if (!C) return null; p = anchorWorld(C, part || 'head', new THREE.Vector3()); }
    }
    const dist = p.distanceTo(camera.position);
    const v = p.clone().project(camera);
    const on = v.z < 1 && v.x > -1.3 && v.x < 1.3 && v.y > -1.3 && v.y < 1.3;
    return { x: (v.x * 0.5 + 0.5) * w, y: (-v.y * 0.5 + 0.5) * h, on, scale: clamp(2.2 / Math.max(0.3, dist), 0.4, 2.5) };
  };

  const lookV = new THREE.Vector3();
  let dofNow = { focus: 2, strength: 0 };
  function pose(i) {
    const ia = i, t = i / fps, ta = t;
    for (const [nm, C] of Object.entries(chars)) {
      const F = bake.frames[nm][ia];
      applyFrame(C, F);
      C.root.visible = vis[nm](ta);
    }
    for (const hp of held) hp.g.visible = ta >= hp.t0 && ta < hp.t1;
    // prop actions
    for (const [id, P] of Object.entries(propObjs)) {
      const acts = film.script.filter((q) => q.who === id);
      P.obj.position.copy(P.base); P.obj.rotation.y = P.rot0; let shown = film.propIds[id].hidden ? false : true;
      for (const a of acts) {
        const u = clamp((ta - a.t) / (a.dur || 1), 0, 1); if (ta < a.t) continue;
        if (a.do === 'move' && a.to) { const e = ease.inOut(u); P.obj.position.x = lerp(P.obj.position.x, a.to[0], e); P.obj.position.z = lerp(P.obj.position.z, a.to[1], e); if (a.y !== undefined) P.obj.position.y = lerp(P.obj.position.y, a.y, e); if (u >= 1) { /* stays */ } }
        if (a.do === 'open' && P.obj.userData.lid) P.obj.userData.lid.rotation.x = -1.7 * ease.back(u);
        if (a.do === 'close' && P.obj.userData.lid) P.obj.userData.lid.rotation.x = -1.7 * (1 - ease.inOut(u));
        if (a.do === 'spin') P.obj.rotation.y = P.rot0 + (ta - a.t) * (a.speed || 1.5);
        if (a.do === 'hide') shown = false; if (a.do === 'show') shown = true;
      }
      if (P.obj.userData.float) P.obj.position.y += Math.sin(ta * 1.7) * P.obj.userData.float + P.obj.userData.float;
      P.obj.visible = shown;
    }
    const T = cam.track[i];
    camera.position.set(...T.pos); camera.up.set(0, 1, 0); camera.lookAt(lookV.set(...T.look));
    if (T.roll) camera.rotateZ(T.roll);
    camera.fov = T.fov; camera.updateProjectionMatrix(); camera.updateMatrixWorld(true);
    const dist = camera.position.distanceTo(lookV);
    set.L.focus(lookV, clamp(dist * 0.9 + 2, 3.5, 18));
    dofNow = { focus: dist, strength: T.dof || 0, range: film.dofRange || 0.7 };
    return t;
  }
  // draw frame i (3D + this scene's graphics) into the canvas without encoding; returns the time
  function drawTo(i, overlayOn = true) {
    const t = pose(i);
    post.render(scene, camera, dofNow);
    ctx.drawImage(renderer.domElement, 0, 0);
    if (overlayOn) overlay.draw(ctx, t, project);
    return t;
  }
  function dispose() {
    scene.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      const ms = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
      for (const m of ms) { for (const k of ['map', 'bumpMap', 'gradientMap', 'emissiveMap']) if (m[k]) m[k].dispose(); m.dispose(); }
      if (o.isLight && o.shadow && o.shadow.map) o.shadow.map.dispose();
    });
    if (scene.background && scene.background.dispose) scene.background.dispose();
    renderer.renderLists.dispose();
  }
  function render(i, quality = 0.9) {
    const t = pose(i);
    post.render(scene, camera, dofNow);
    ctx.drawImage(renderer.domElement, 0, 0);
    overlay.draw(ctx, t, project);
    return out.toDataURL('image/jpeg', quality);
  }
  function sheet(indices, cols = 4, tileW = 270) {
    const rows = Math.ceil(indices.length / cols), tileH = Math.round(tileW * h / w);
    const c = document.createElement('canvas'); c.width = cols * tileW; c.height = rows * (tileH + 26);
    const x = c.getContext('2d'); x.fillStyle = '#111'; x.fillRect(0, 0, c.width, c.height);
    indices.forEach((fi, k) => {
      const t = pose(fi); post.render(scene, camera, dofNow); ctx.drawImage(renderer.domElement, 0, 0); overlay.draw(ctx, t, project);
      const cx = (k % cols) * tileW, cy = Math.floor(k / cols) * (tileH + 26);
      x.drawImage(out, cx, cy, tileW, tileH);
      x.fillStyle = '#fff'; x.font = '16px sans-serif'; x.fillText(`f${fi}  ${t.toFixed(2)}s`, cx + 6, cy + tileH + 18);
    });
    return c.toDataURL('image/jpeg', 0.85);
  }
  // sound events for the renderer: graphics, footsteps, camera impacts, user sfx
  const sfx = [...overlay.sfxEvents().map((e) => ({ t: e.t, name: e.name, dur: e.dur }))];
  if (film.footsteps !== false) for (const s of bake.steps) sfx.push({ t: s.t, name: s.run ? 'stepRun' : 'step', who: s.who, soft: s.soft });
  for (const c of normalizeShots(raw.camera || [], film.duration).fx) if (c.type === 'shake') sfx.push({ t: c.t, name: 'thud' });
  for (const s of raw.sfx || []) sfx.push(Array.isArray(s) ? { t: s[0], name: s[1], ...(s[2] || {}) } : s);
  for (const a of film.script) if (a.do === 'jump') { sfx.push({ t: a.t + 0.22, name: 'swish' }); sfx.push({ t: a.t + (a.dur ?? 1) - 0.2, name: 'thud' }); }
  const meta = {
    title: film.title || 'film', style: film.style, fps, frames: N, duration: film.duration, width: w, height: h,
    sfx: sfx.filter((e) => e.t >= 0 && e.t < film.duration).sort((a, b) => a.t - b.t),
    voices: film.script.filter((a) => a.do === 'say' && a.audio).map((a) => ({ t: a.t, src: a.audio, who: a.who, volume: a.volume })),
    music: raw.music || (raw.audio && raw.audio.music) || null, musicVolume: raw.musicVolume ?? (raw.audio && raw.audio.volume) ?? 0.25,
    sfxVolume: raw.sfxVolume ?? 0.8, bakeMs: Math.round(tBake),
    lines: bake.lines.map((l) => ({ who: l.who, t0: l.t0, t1: l.t1, text: l.text })), shots: cam.shots.map((s) => ({ t: s.t, type: s.type, on: s.on })),
  };
  return { render, drawTo, dispose, project, sheet, meta, film, chars, scene, camera, renderer, bake, cam, canvas: out, ctx };
}

// Low-Poly Stories - episode runtime: many scenes timed to one narration recording.
// Each scene is a small film (set + cast + script + camera + graphics, local times) built only when the render
// reaches it and disposed afterwards, so long episodes (15 min+) stay light. Captions come from the transcript.
import * as THREE from 'three';
import { createFilm, FORMATS } from './film.js';
import { createPost } from './post.js';
import { createOverlay, normalizeGraphics, loadFonts } from './mograph.js';
import { clamp } from './core.js';

const tup = (list) => (list || []).map((g) => (Array.isArray(g) ? { t: g[0], type: g[1], ...(g[2] || {}) } : { ...g }));

export function normalizeEpisode(raw, params = {}) {
  const fps = +(params.fps || raw.fps || 24);
  const size = FORMATS[params.format || raw.format] || FORMATS.youtube;
  const tr = params.transcript || null;
  const audioDur = tr ? tr.duration : 0;
  const scenes = (raw.scenes || []).map((s, i) => ({ ...s, idx: i })).sort((a, b) => a.t - b.t);
  const duration = +(params.duration || raw.duration || Math.max(audioDur + (raw.tail ?? 1.2), scenes.length ? scenes[scenes.length - 1].t + 3 : 5));
  scenes.forEach((s, i) => { s.t1 = i + 1 < scenes.length ? scenes[i + 1].t : duration; s.dur = Math.max(1 / fps, s.t1 - s.t); });
  // global graphics + automatic fades for scenes that ask for a fade transition
  const graphics = tup(raw.graphics);
  for (const s of scenes) if (s.transition === 'fade' && s.t > 0) {
    graphics.push({ t: Math.max(0, s.t - 0.35), type: 'fade', dir: 'out', dur: 0.35, sfx: false, color: s.fadeColor || '#000' });
    graphics.push({ t: s.t, type: 'fade', dir: 'in', dur: 0.45, sfx: false, color: s.fadeColor || '#000' });
  }
  // captions: one caption line per transcript segment
  const lines = [];
  if (tr && raw.captions !== false) {
    for (const seg of tr.segments || []) if (seg.words && seg.words.length) lines.push({ who: '', t0: seg.t0, t1: seg.t1, caption: true, words: seg.words.map((w) => ({ w: w.w, t0: w.t0, t1: w.t1 })) });
    for (let i = 0; i + 1 < lines.length; i++) lines[i].t1 = Math.min(lines[i].t1, lines[i + 1].t0 - 0.26); // never two captions at once
  }
  return { ...raw, fps, size, duration, frames: Math.round(duration * fps), scenes, graphics: normalizeGraphics(graphics), lines };
}

export async function createEpisode(raw, params = {}) {
  const ep = normalizeEpisode(raw, params);
  const [W, H] = ep.size;
  const scale = params.scale || 1;
  const w = Math.round(W * scale), h = Math.round(H * scale);
  await loadFonts();
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1); renderer.setSize(w, h, false);
  const post = createPost(renderer, w, h);
  const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext('2d');
  const shared = { renderer, post, canvas, ctx };
  const film = { captions: raw.captions, captionSize: raw.captionSize ?? (W > H ? 0.06 : 0.085), captionY: raw.captionY, captionWords: raw.captionWords ?? (W > H ? 5 : 3), theme: raw.theme, vignette: raw.vignette ?? 0.45, grain: raw.grain ?? 0.06, progress: raw.progress, letterbox: raw.letterbox };
  const overlay = createOverlay({ W: w, H: h, style: 'lowpoly', fps: ep.fps, duration: ep.duration, graphics: ep.graphics, lines: ep.lines, film, images: {} });
  let cur = null, curIdx = -1;
  const sceneSfx = [];
  const sceneAt = (t) => { let k = 0; for (let i = 0; i < ep.scenes.length; i++) if (ep.scenes[i].t <= t + 1e-6) k = i; return k; };
  async function enter(k) {
    if (cur) { cur.dispose(); cur = null; }
    const s = ep.scenes[k];
    const cast = {};
    for (const [nm, c] of Object.entries(s.cast || {})) cast[nm] = { ...(raw.cast && raw.cast[nm] ? raw.cast[nm] : {}), ...c };
    const sceneRaw = {
      title: (raw.title || 'episode') + ' #' + k, fps: ep.fps, size: [W, H], duration: s.dur,
      set: s.set || raw.set || 'studio', cast, script: s.script || [], camera: s.camera || [[0, 'wide', { on: 'all' }]],
      graphics: s.graphics || [], captions: false, vignette: false, dof: s.dof ?? raw.dof ?? 0.6, footsteps: s.footsteps ?? raw.footsteps, fov: s.fov ?? raw.fov,
      shake: s.shake ?? raw.shake, styleOptions: raw.styleOptions,
    };
    cur = await createFilm(sceneRaw, { shared, scale, fps: ep.fps, size: [W, H], filmBase: params.filmBase });
    curIdx = k;
    for (const e of cur.meta.sfx) sceneSfx.push({ ...e, t: e.t + s.t });
  }
  async function drawFrame(i) {
    const t = i / ep.fps;
    const k = sceneAt(t);
    if (k !== curIdx) await enter(k);
    const s = ep.scenes[k];
    const li = clamp(Math.round((t - s.t) * ep.fps), 0, cur.meta.frames - 1);
    cur.drawTo(li, true);
    overlay.draw(ctx, t, cur.project);
    return t;
  }
  async function render(i, quality = 0.9) { await drawFrame(i); return canvas.toDataURL('image/jpeg', quality); }
  async function sheet(indices, cols = 4, tileW = 320) {
    const rows = Math.ceil(indices.length / cols), tileH = Math.round(tileW * h / w);
    const c = document.createElement('canvas'); c.width = cols * tileW; c.height = rows * (tileH + 26);
    const x = c.getContext('2d'); x.fillStyle = '#111'; x.fillRect(0, 0, c.width, c.height);
    for (let k = 0; k < indices.length; k++) {
      const t = await drawFrame(indices[k]);
      const cx = (k % cols) * tileW, cy = Math.floor(k / cols) * (tileH + 26);
      x.drawImage(canvas, cx, cy, tileW, tileH);
      x.fillStyle = '#fff'; x.font = '16px sans-serif'; x.fillText(`f${indices[k]}  ${t.toFixed(2)}s  scene ${curIdx}`, cx + 6, cy + tileH + 18);
    }
    return c.toDataURL('image/jpeg', 0.85);
  }
  const meta = {
    title: raw.title || 'episode', episode: true, fps: ep.fps, frames: ep.frames, duration: ep.duration, width: w, height: h,
    scenes: ep.scenes.map((s) => ({ t: s.t, t1: s.t1, set: typeof s.set === 'string' ? s.set : s.set && s.set.type })),
    narration: raw.narration || null, narrationVolume: raw.narrationVolume ?? 1,
    music: raw.music || null, musicVolume: raw.musicVolume ?? 0.14, ambience: raw.ambience ?? 'auto', ambienceVolume: raw.ambienceVolume ?? 0.22,
    sfxVolume: raw.sfxVolume ?? 0.7,
    globalSfx: [...overlay.sfxEvents().map((e) => ({ t: e.t, name: e.name, dur: e.dur })), ...tup(raw.sfx).map((e) => ({ t: e.t, name: e.type, ...e }))],
    nightShare: ep.scenes.filter((s) => s.set && s.set.time === 'night').length / Math.max(1, ep.scenes.length),
  };
  // sound events known only after scenes were built (footsteps, scene graphics): ask after rendering
  const allSfx = () => [...meta.globalSfx, ...sceneSfx].filter((e) => e.t >= 0 && e.t < ep.duration).sort((a, b) => a.t - b.t);
  return { render, sheet, meta, allSfx, episode: ep };
}

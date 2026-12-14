#!/usr/bin/env node
// Low-Poly Stories renderer: film or episode spec (.js / .json) -> MP4 (H.264 + AAC) with sound.
//   node render.mjs examples/demo.film.js --out demo.mp4
//   node render.mjs my.film.js --sheet            (contact sheet JPEG for a quick look)
//   node render.mjs my.film.js --frame 120        (one frame as JPEG)
//   options: --format shorts|youtube|square  --fps 30  --scale 0.5  --from 2 --to 6  --no-dof
//            --out file.mp4  --no-sfx  --music file.mp3  --gpu / --no-gpu  --quality 0.92
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn, spawnSync } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { startServer } from './tools/server.mjs';
import { launch } from './tools/browser.mjs';
import { renderSfx, wavBuffer, ambienceLoop } from './tools/sfx.mjs';

const ENGINE = path.dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const flag = (k) => argv.includes('--' + k);
const opt = (k, d) => { const i = argv.indexOf('--' + k); return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : d; };
const filmPath = argv.find((a) => !a.startsWith('--') && /\.(film\.js|js|mjs|json)$/.test(a));
if (!filmPath) { console.log('usage: node render.mjs <film.film.js> [--out out.mp4] [--sheet] [--frame N] [--scale 0.5] [--from s --to s]'); process.exit(1); }
const filmAbs = path.resolve(filmPath);
const filmDir = path.dirname(filmAbs);

function ffmpegPath() {
  if (process.env.FFMPEG_PATH) return process.env.FFMPEG_PATH;
  const r = spawnSync('ffmpeg', ['-version'], { stdio: 'ignore' });
  if (r.status === 0) return 'ffmpeg';
  try { const p = path.join(ENGINE, 'node_modules', 'ffmpeg-static', process.platform === 'win32' ? 'ffmpeg.exe' : 'ffmpeg'); if (fs.existsSync(p)) return p; } catch (e) { /* none */ }
  throw new Error('ffmpeg not found: install it, or run `npm install` in the engine folder (ffmpeg-static).');
}

// loudness envelope of a voice file (for lip sync) via ffmpeg -> raw PCM
function voiceEnvelope(ff, file, rate = 30) {
  const r = spawnSync(ff, ['-v', 'error', '-i', file, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], { maxBuffer: 1 << 28 });
  if (r.status !== 0) return null;
  const pcm = new Int16Array(r.stdout.buffer, r.stdout.byteOffset, Math.floor(r.stdout.length / 2));
  const hop = Math.floor(16000 / rate), env = [];
  let peak = 1e-6;
  for (let i = 0; i < pcm.length; i += hop) { let s = 0; const e = Math.min(pcm.length, i + hop); for (let k = i; k < e; k++) s += (pcm[k] / 32768) ** 2; const v = Math.sqrt(s / Math.max(1, e - i)); env.push(v); peak = Math.max(peak, v); }
  return { env: env.map((v) => Math.min(1, Math.pow(v / peak, 0.7) * 1.1)), rate, dur: pcm.length / 16000 };
}

const t0 = Date.now();
const fmt = opt('format'), fps = opt('fps'), scale = +opt('scale', 1);
const raw = (await import(pathToFileURL(filmAbs).href + '?v=' + Date.now())).default ?? JSON.parse(fs.readFileSync(filmAbs, 'utf8'));
const ff = ffmpegPath();
// voices referenced by the script
const voiceEnv = {};
for (const s of raw.script || []) {
  const a = Array.isArray(s) ? (typeof s[3] === 'object' ? s[3] : s[4] || {}) : s;
  if (a && a.audio && !voiceEnv[a.audio]) { const e = voiceEnvelope(ff, path.resolve(filmDir, a.audio), +(fps || raw.fps || 30)); if (e) voiceEnv[a.audio] = e; else console.log('warning: could not read voice', a.audio); }
}

const { server, port } = await startServer({ '/engine/': ENGINE, '/film/': filmDir });
const gpu = flag('gpu') ? true : flag('no-gpu') ? false : undefined;
const browser = await launch({ gpu });
const page = await browser.newPage();
page.on('console', (m) => { const s = m.text(); if (m.type() === 'error' || s.startsWith('LOG')) console.log('[page]', s); });
page.on('pageerror', (e) => console.log('[page error]', e.message));
await page.goto(`http://127.0.0.1:${port}/engine/player.html?wait=1`);
await page.evaluate((env) => { window.__voiceEnv = env; }, voiceEnv);
await page.evaluate((p) => window.__start(p), { film: '/film/' + path.basename(filmAbs), format: fmt, fps, scale, duration: opt('duration'), noDof: flag('no-dof') });
await page.waitForFunction('window.__ready === true || !!window.__error', null, { timeout: 180000 });
const err = await page.evaluate(() => window.__error || null);
if (err) { console.error('Film error:\n' + err); await browser.close(); server.close(); process.exit(1); }
const meta = await page.evaluate(() => window.__meta);
const base = opt('out') ? path.resolve(opt('out')) : path.join(filmDir, `${(meta.title || 'film').replace(/[^\p{L}\p{N} _-]/gu, '').trim() || 'film'}`);
console.log(`film "${meta.title}" ${meta.width}x${meta.height} ${meta.fps}fps ${meta.duration}s (${meta.frames} frames), bake ${meta.bakeMs} ms`);

async function finish(code = 0) { await browser.close(); server.close(); process.exit(code); }

if (flag('sheet')) {
  const n = +opt('n', 12), cols = +opt('cols', meta.width < meta.height ? 6 : 4);
  const idx = Array.from({ length: n }, (_, k) => Math.min(meta.frames - 1, Math.round((k + 0.5) * meta.frames / n)));
  const url = await page.evaluate(([i, c, w]) => window.__sheet(i, c, w), [idx, cols, meta.width < meta.height ? 240 : 360]);
  const out = base.endsWith('.mp4') ? base.replace(/\.mp4$/, '-sheet.jpg') : base + ' sheet.jpg';
  fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64'));
  console.log('sheet ->', out); await finish();
}
if (opt('frame') !== undefined) {
  const fi = Math.round(+opt('frame'));
  const url = await page.evaluate((i) => window.__renderFrame(i, 0.92), fi);
  const out = base.endsWith('.mp4') ? base.replace(/\.mp4$/, `-f${fi}.jpg`) : `${base} f${fi}.jpg`;
  fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64'));
  console.log('frame ->', out); await finish();
}

// ---------- full render ----------
const from = Math.max(0, Math.round(+opt('from', 0) * meta.fps));
const to = Math.min(meta.frames, Math.round(+opt('to', meta.duration) * meta.fps));
const dur = (to - from) / meta.fps;
const outFile = base.endsWith('.mp4') ? base : base + '.mp4';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'lps-'));
const quality = +opt('quality', 0.9);

if (meta.episode) {
  // 1) video only
  const vid = path.join(tmp, 'video.mp4');
  const vproc = spawn(ff, ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(meta.fps), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', opt('preset', 'veryfast'), '-crf', opt('crf', '19'), '-pix_fmt', 'yuv420p', vid], { stdio: ['pipe', 'inherit', 'inherit'] });
  const vdone = new Promise((r) => vproc.on('close', r));
  let lastT = Date.now();
  for (let i = from; i < to; i++) {
    const url = await page.evaluate(([k, q]) => window.__renderFrame(k, q), [i, quality]);
    const buf = Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
    if (!vproc.stdin.write(buf)) await new Promise((r) => vproc.stdin.once('drain', r));
    if (Date.now() - lastT > 5000 || i === to - 1) { lastT = Date.now(); const k = i - from + 1, el = (Date.now() - t0) / 1000, sp = k / el; process.stdout.write(`\rframe ${k}/${to - from}  ${sp.toFixed(1)} fps  ~${Math.round((to - from - k) / Math.max(0.01, sp) / 60)} min left   `); }
  }
  vproc.stdin.end();
  if ((await vdone) !== 0) { console.log('\nffmpeg (video) failed'); await finish(1); }
  // 2) sound: narration + effects + ambience/music ducked under the voice
  const off = from / meta.fps;
  const ain = ['-y', '-v', 'error', '-i', vid]; const fl = []; let k = 1; const fg = []; let nar = null;
  if (meta.narration && !flag('no-narration')) {
    const np = path.resolve(filmDir, meta.narration);
    if (fs.existsSync(np)) { ain.push('-ss', String(off), '-i', np); fl.push(`[${k}:a]aresample=48000,volume=${meta.narrationVolume}[nar0]`); nar = 'nar0'; k++; } else console.log('warning: narration not found', np);
  }
  if (!flag('no-sfx')) {
    const ev = (await page.evaluate(() => window.__allSfx())).map((e) => ({ ...e, t: e.t - off })).filter((e) => e.t > -2 && e.t < dur);
    if (ev.length) { fs.writeFileSync(path.join(tmp, 'sfx.wav'), wavBuffer(renderSfx(ev, dur + 0.5, meta.sfxVolume))); ain.push('-i', path.join(tmp, 'sfx.wav')); fl.push(`[${k}:a]aresample=48000[sfx]`); fg.push('[sfx]'); k++; }
  }
  const beds = [];
  const kind = meta.ambience === 'auto' ? (meta.nightShare > 0.4 ? 'night' : 'wind') : meta.ambience;
  if (kind && kind !== 'none' && kind !== false && !flag('no-ambience')) {
    fs.writeFileSync(path.join(tmp, 'amb.wav'), wavBuffer(ambienceLoop(kind, 30)));
    ain.push('-stream_loop', '-1', '-i', path.join(tmp, 'amb.wav')); fl.push(`[${k}:a]aresample=48000,volume=${meta.ambienceVolume}[amb]`); beds.push('[amb]'); k++;
  }
  const music = opt('music') || meta.music;
  if (music && !flag('no-music')) {
    const mp = path.resolve(filmDir, music);
    if (fs.existsSync(mp)) { ain.push('-stream_loop', '-1', '-ss', String(off), '-i', mp); fl.push(`[${k}:a]aresample=48000,volume=${meta.musicVolume}[mus]`); beds.push('[mus]'); k++; } else console.log('warning: music not found', mp);
  }
  let bed = null;
  if (beds.length) { fl.push(`${beds.join('')}amix=inputs=${beds.length}:normalize=0[bed0]`); bed = 'bed0'; }
  if (bed && nar) { fl.push(`[${nar}]apad,asplit=2[nar1][narsc]`, `[${bed}][narsc]sidechaincompress=threshold=0.02:ratio=5:attack=20:release=400[bedd]`); nar = 'nar1'; bed = 'bedd'; }
  const parts = [nar && `[${nar}]`, bed && `[${bed}]`, ...fg].filter(Boolean);
  const outArgs = parts.length
    ? ['-filter_complex', [...fl, `${parts.join('')}amix=inputs=${parts.length}:normalize=0:dropout_transition=0,apad,atrim=0:${dur.toFixed(3)}[aout]`].join(';'), '-map', '0:v', '-map', '[aout]', '-c:a', 'aac', '-b:a', '192k']
    : ['-map', '0:v'];
  const r = spawnSync(ff, [...ain, ...outArgs, '-c:v', 'copy', '-movflags', '+faststart', outFile], { stdio: 'inherit' });
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`\n${r.status === 0 ? 'done' : 'ffmpeg (audio) failed'} -> ${outFile}  (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  await finish(r.status === 0 ? 0 : 1);
}
const args = ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(meta.fps), '-c:v', 'mjpeg', '-i', '-'];
const filters = []; const mixIn = [];
let inputs = 1;
if (!flag('no-sfx') && meta.sfx.length) {
  const ev = meta.sfx.map((e) => ({ ...e, t: e.t - from / meta.fps })).filter((e) => e.t > -2 && e.t < dur);
  fs.writeFileSync(path.join(tmp, 'sfx.wav'), wavBuffer(renderSfx(ev, dur + 0.5, meta.sfxVolume)));
  args.push('-i', path.join(tmp, 'sfx.wav')); mixIn.push(`[${inputs}:a]`); inputs++;
}
const music = opt('music') || meta.music;
if (music && !flag('no-music')) {
  const mp = path.resolve(filmDir, music);
  if (fs.existsSync(mp)) {
    args.push('-stream_loop', '-1', '-ss', String(from / meta.fps), '-i', mp);
    filters.push(`[${inputs}:a]volume=${meta.musicVolume},afade=t=in:st=0:d=0.6,afade=t=out:st=${Math.max(0, dur - 1.5)}:d=1.5[mu]`); mixIn.push('[mu]'); inputs++;
  } else console.log('warning: music not found', mp);
}
meta.voices.forEach((v, k) => {
  const vp = path.resolve(filmDir, v.src); if (!fs.existsSync(vp)) { console.log('warning: voice not found', vp); return; }
  const ms = Math.max(0, Math.round((v.t - from / meta.fps) * 1000));
  args.push('-i', vp); filters.push(`[${inputs}:a]adelay=${ms}|${ms},volume=${v.volume ?? 1}[v${k}]`); mixIn.push(`[v${k}]`); inputs++;
});
if (mixIn.length) {
  filters.push(`${mixIn.join('')}amix=inputs=${mixIn.length}:normalize=0:dropout_transition=0,apad,atrim=0:${dur.toFixed(3)}[aout]`);
  args.push('-filter_complex', filters.join(';'), '-map', '0:v', '-map', '[aout]', '-c:a', 'aac', '-b:a', '192k');
}
args.push('-c:v', 'libx264', '-preset', opt('preset', 'veryfast'), '-crf', opt('crf', '18'), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', outFile);
const proc = spawn(ff, args, { stdio: ['pipe', 'inherit', 'inherit'] });
const done = new Promise((res) => proc.on('close', res));
const q = quality;
let last = Date.now();
for (let i = from; i < to; i++) {
  const url = await page.evaluate(([k, qq]) => window.__renderFrame(k, qq), [i, q]);
  const buf = Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
  if (!proc.stdin.write(buf)) await new Promise((r) => proc.stdin.once('drain', r));
  if (Date.now() - last > 4000 || i === to - 1) { last = Date.now(); const k = i - from + 1; const el = (Date.now() - t0) / 1000; process.stdout.write(`\rframe ${k}/${to - from}  ${(k / el).toFixed(1)} fps   `); }
}
proc.stdin.end();
const code = await done;
fs.rmSync(tmp, { recursive: true, force: true });
console.log(`\n${code === 0 ? 'done' : 'ffmpeg failed'} -> ${outFile}  (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
await finish(code === 0 ? 0 : 1);

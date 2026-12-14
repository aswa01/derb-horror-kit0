// Low-Poly Stories - 2D motion-graphics layer drawn over the 3D frame: Arabic/RTL word-by-word captions, titles, arrows,
// circles, icons, counters, labels, lower thirds, slams, flashes, fades, images, progress bar and vignette.
import { clamp, lerp, ease, rng } from './core.js';

const AR = /[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]/;
export const FONT = '"Cairo", "Noto Color Emoji", "Segoe UI Emoji", "Apple Color Emoji", sans-serif';
export const GRAPHIC_TYPES = ['title', 'caption', 'arrow', 'circle', 'icon', 'counter', 'label', 'lowerThird', 'slam', 'flash', 'fade', 'image', 'progress', 'letterbox', 'box'];
const DEF_DUR = { title: 2.2, caption: 2, arrow: 2, circle: 2, icon: 1.6, counter: 2.5, label: 2.2, lowerThird: 3, slam: 1.2, flash: 0.3, fade: 0.6, image: 2.5, box: 2 };
export const AUTO_SFX = { title: 'whoosh', arrow: 'swish', circle: 'swish', icon: 'pop', counter: 'tick', label: 'pop', lowerThird: 'whoosh', slam: 'boom', flash: 'hit', image: 'pop', box: 'pop' };

const THEME = { cap: '#ffffff', capHi: '#ffd60a', capStroke: '#000000', accent: '#ff3b30', titleBg: '#ff3b30', titleFg: '#ffffff', ink: '#111111' };

export function normalizeGraphics(list) {
  return (list || []).map((g) => (Array.isArray(g) ? { t: g[0], type: g[1], ...(g[2] || {}) } : { ...g }))
    .map((g) => ({ ...g, dur: g.dur ?? DEF_DUR[g.type] ?? 2 })).sort((a, b) => a.t - b.t);
}

export async function loadFonts(base = '/engine/node_modules/@fontsource/cairo/files/') {
  const faces = [];
  for (const w of [700, 900]) for (const sub of ['arabic', 'latin']) {
    const f = new FontFace('Cairo', `url(${base}cairo-${sub}-${w}-normal.woff2)`, { weight: String(w), unicodeRange: sub === 'arabic' ? 'U+0600-06FF, U+0750-077F, U+FB50-FDFF, U+FE70-FEFF, U+200C-200E' : 'U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD' });
    faces.push(f.load().then((ff) => document.fonts.add(ff)).catch(() => null));
  }
  await Promise.all(faces);
  try { await document.fonts.load(`900 40px ${FONT}`, 'اختبار Test 😀'); } catch (e) { /* ignore */ }
}

function roundRect(x, X, Y, W, H, r) {
  r = Math.min(r, W / 2, H / 2);
  x.beginPath(); x.moveTo(X + r, Y); x.arcTo(X + W, Y, X + W, Y + H, r); x.arcTo(X + W, Y + H, X, Y + H, r); x.arcTo(X, Y + H, X, Y, r); x.arcTo(X, Y, X + W, Y, r); x.closePath();
}
function setFont(x, size, weight = 900) { x.font = `${weight} ${Math.round(size)}px ${FONT}`; }
function isAr(s) { return AR.test(s); }

// draw a sequence of words in reading order, centered at cx, with per-word colors and scales
function drawWords(x, words, cx, cy, size, o) {
  const rtl = words.some((w) => isAr(w.w));
  setFont(x, size, o.weight || 900);
  const sp = size * 0.28;
  const widths = words.map((w) => x.measureText(w.w).width * (w.scale || 1));
  const total = widths.reduce((a, b) => a + b, 0) + sp * (words.length - 1);
  let cur = rtl ? cx + total / 2 : cx - total / 2;
  x.textBaseline = 'middle';
  x.direction = rtl ? 'rtl' : 'ltr';
  words.forEach((w, i) => {
    const wd = widths[i], mid = rtl ? cur - wd / 2 : cur + wd / 2;
    x.save(); x.translate(mid, cy); x.scale(w.scale || 1, w.scale || 1); x.textAlign = 'center';
    if (o.stroke) { x.lineJoin = 'round'; x.lineWidth = o.strokeW; x.strokeStyle = o.stroke; x.strokeText(w.w, 0, 0); }
    if (o.shadow) { x.shadowColor = o.shadow; x.shadowBlur = size * 0.15; x.shadowOffsetY = size * 0.06; }
    x.fillStyle = w.color || o.fill; x.fillText(w.w, 0, 0);
    x.restore();
    cur += rtl ? -(wd + sp) : (wd + sp);
  });
  return total;
}
function measureWords(x, words, size, weight = 900) {
  setFont(x, size, weight); const sp = size * 0.28;
  return words.reduce((a, w) => a + x.measureText(w).width, 0) + sp * (words.length - 1);
}
function splitLines(x, words, size, maxW) {
  const lines = []; let cur = [];
  for (const w of words) { const test = [...cur, w]; if (cur.length && measureWords(x, test.map((q) => q.w), size) > maxW) { lines.push(cur); cur = [w]; } else cur = test; }
  if (cur.length) lines.push(cur);
  return lines;
}

// caption pages: group words of a line into pages of <= maxWords
function pagesOf(line, maxWords) {
  const pages = [];
  for (let i = 0; i < line.words.length; i += maxWords) {
    const ws = line.words.slice(i, i + maxWords);
    pages.push({ words: ws, t0: ws[0].t0, t1: i + maxWords < line.words.length ? line.words[Math.min(line.words.length - 1, i + maxWords)].t0 : line.t1 + 0.25 });
  }
  return pages;
}

export function createOverlay(opts) {
  const { W, H, style, fps, duration, graphics, lines, film, images = {} } = opts;
  const th = { ...THEME, ...(film.theme || {}) };
  const unit = Math.min(W, H);
  const capMode = film.captions === false ? 'none' : 'shorts';
  const maxWords = film.captionWords || 3;
  const linePages = lines.filter((l) => l.caption).map((l) => ({ ...l, pages: pagesOf(l, maxWords) }));
  let grainTex = null;

  function captionShorts(x, t, P) {
    for (const ln of linePages) for (const pg of ln.pages) {
      if (t < pg.t0 || t >= pg.t1) continue;
      const age = t - pg.t0, pop = ease.back(clamp(age / 0.18, 0, 1));
      const size = unit * (film.captionSize || 0.085);
      const ws = pg.words.map((w) => { const act = t >= w.t0 && t <= w.t1 + 0.05; const k = act ? ease.back(clamp((t - w.t0) / 0.12, 0, 1)) : 0; return { w: w.w, color: act ? th.capHi : th.cap, scale: 1 + 0.12 * k * (act ? 1 : 0) }; });
      const ls = splitLines(x, ws, size, W * 0.86);
      const cy0 = H * (film.captionY || (W < H ? 0.69 : 0.8));
      x.save(); x.translate(W / 2, cy0); x.scale(lerp(0.75, 1, pop), lerp(0.75, 1, pop)); x.translate(-W / 2, -cy0);
      ls.forEach((l, k) => drawWords(x, l, W / 2, cy0 + (k - (ls.length - 1) / 2) * size * 1.18, size, { fill: th.cap, stroke: th.capStroke, strokeW: size * 0.2, shadow: 'rgba(0,0,0,0.35)' }));
      x.restore();
    }
  }
  function title(x, g, u, d, t) {
    const inn = ease.back(clamp(u / 0.35, 0, 1)), out = clamp((d - u) / 0.3, 0, 1);
    const k = inn * ease.smooth(out);
    if (k <= 0) return;
    const size = unit * (g.size || 0.1);
    const pos = g.at || g.pos || 'top';
    const cy = Array.isArray(pos) ? pos[1] * H : { top: H * (W < H ? 0.16 : 0.18), center: H * 0.45, bottom: H * 0.82 }[pos] ?? H * 0.16;
    const cx = Array.isArray(pos) ? pos[0] * W : W / 2;
    const words = String(g.text).split(/\s+/).map((w) => ({ w }));
    const ls = splitLines(x, words, size, W * 0.85);
    const lw = Math.max(...ls.map((l) => measureWords(x, l.map((q) => q.w), size)));
    const bh = ls.length * size * 1.22 + size * 0.5;
    x.save(); x.translate(cx, cy); x.rotate((1 - inn) * -0.12 + (g.tilt ?? -2) * Math.PI / 180); x.scale(lerp(0.4, 1, k), lerp(0.4, 1, k)); x.globalAlpha = Math.min(1, k * 1.5);
    x.fillStyle = g.bg || th.titleBg; roundRect(x, -lw / 2 - size * 0.4, -bh / 2, lw + size * 0.8, bh, size * 0.18); x.fill();
    ls.forEach((l, i) => drawWords(x, l, 0, (i - (ls.length - 1) / 2) * size * 1.22, size, { fill: g.color || th.titleFg, stroke: '#000', strokeW: size * 0.12 }));
    if (g.sub) { const ss = size * 0.45; drawWords(x, String(g.sub).split(/\s+/).map((w) => ({ w })), 0, bh / 2 + ss * 1.1, ss, { fill: '#fff', stroke: '#000', strokeW: ss * 0.18, weight: 700 }); }
    x.restore();
  }

  function arrow(x, g, u, d, P) {
    const tgt = P(g.to || g.on);
    if (!tgt || !tgt.on) return;
    const out = clamp((d - u) / 0.25, 0, 1), draw = ease.out(clamp(u / 0.4, 0, 1));
    let from = g.from;
    if (!Array.isArray(from)) { const left = tgt.x > W / 2; from = [left ? tgt.x / W - 0.28 : tgt.x / W + 0.28, Math.max(0.08, tgt.y / H - 0.2)]; }
    const sx = from[0] * W, sy = from[1] * H;
    const dx = tgt.x - sx, dy = tgt.y - sy, L = Math.hypot(dx, dy) || 1;
    const stop = unit * 0.05;
    const ex = tgt.x - dx / L * stop, ey = tgt.y - dy / L * stop;
    const bend = (g.bend ?? 0.25) * L;
    const mx = (sx + ex) / 2 - dy / L * bend, my = (sy + ey) / 2 + dx / L * bend;
    const col = g.color || th.accent;
    const lw = unit * (g.width || 0.016);
    const pts = []; const n = 40;
    for (let i = 0; i <= n * draw; i++) { const s = i / n; pts.push([(1 - s) * (1 - s) * sx + 2 * (1 - s) * s * mx + s * s * ex, (1 - s) * (1 - s) * sy + 2 * (1 - s) * s * my + s * s * ey]); }
    if (pts.length < 2) return;
    x.save(); x.globalAlpha = out; x.lineCap = 'round'; x.lineJoin = 'round';
    const path = () => { x.beginPath(); x.moveTo(pts[0][0], pts[0][1]); for (const p of pts) x.lineTo(p[0], p[1]); };
    path(); x.strokeStyle = 'rgba(0,0,0,0.35)'; x.lineWidth = lw + 6; x.stroke();
    path(); x.strokeStyle = col; x.lineWidth = lw; x.stroke();
    const a = pts[pts.length - 1], b = pts[Math.max(0, pts.length - 4)];
    const ang = Math.atan2(a[1] - b[1], a[0] - b[0]), hs = lw * 3.2;
    x.beginPath(); x.moveTo(a[0] + Math.cos(ang) * hs * 0.6, a[1] + Math.sin(ang) * hs * 0.6);
    x.lineTo(a[0] + Math.cos(ang + 2.5) * hs, a[1] + Math.sin(ang + 2.5) * hs); x.lineTo(a[0] + Math.cos(ang - 2.5) * hs, a[1] + Math.sin(ang - 2.5) * hs); x.closePath();
    x.fillStyle = col; x.fill();
    if (g.label) {
      const size = unit * 0.055;
      const words = String(g.label).split(/\s+/).map((w) => ({ w }));
      const ty = sy + (sy < ey ? -size * 0.9 : size * 0.9);
      drawWords(x, words, clamp(sx, unit * 0.2, W - unit * 0.2), ty, size, { fill: '#ffffff', stroke: '#000', strokeW: size * 0.2 });
    }
    x.restore();
  }

  function circle(x, g, u, d, P) {
    const c = P(g.on || g.to); if (!c || !c.on) return;
    const out = clamp((d - u) / 0.25, 0, 1), draw = ease.out(clamp(u / 0.45, 0, 1));
    const r = (g.r || 0.09) * unit * (c.scale || 1);
    const col = g.color || th.accent;
    x.save(); x.globalAlpha = out; x.lineCap = 'round';
    x.beginPath();
    const n = 64, tot = Math.PI * 2 * 1.12 * draw;
    for (let i = 0; i <= n; i++) { const a = -Math.PI * 0.6 + tot * i / n; const rr = r * (1 + 0.06 * Math.sin(a * 3 + 1)); const px = c.x + Math.cos(a) * rr * 1.15, py = c.y + Math.sin(a) * rr * 0.92; if (i) x.lineTo(px, py); else x.moveTo(px, py); }
    x.strokeStyle = col; x.lineWidth = unit * 0.012; x.stroke();
    x.restore();
  }

  function icon(x, g, u, d, P, t) {
    let c = Array.isArray(g.at) ? { x: g.at[0] * W, y: g.at[1] * H, on: true } : P((g.on || g.to || '') + (String(g.on || g.to || '').includes('.') ? '' : '.top'));
    if (!c || !c.on) return;
    const inn = ease.back(clamp(u / 0.3, 0, 1)), out = clamp((d - u) / 0.25, 0, 1);
    const size = unit * (g.size || 0.12);
    const y = c.y - (g.dy ?? 0.06) * unit + Math.sin(t * 5) * unit * 0.008;
    x.save(); x.translate(c.x + (g.dx || 0) * unit, y); x.scale(inn * out, inn * out); x.rotate(Math.sin(t * 4) * 0.08);
    setFont(x, size, 400); x.textAlign = 'center'; x.textBaseline = 'middle'; x.direction = 'ltr';
    x.shadowColor = 'rgba(0,0,0,0.3)'; x.shadowBlur = size * 0.1; x.shadowOffsetY = size * 0.05;
    x.fillText(g.emoji || g.text || '❗', 0, 0);
    x.restore();
  }

  function counter(x, g, u, d) {
    const inn = ease.back(clamp(u / 0.3, 0, 1)), out = clamp((d - u) / 0.3, 0, 1);
    const cu = ease.out(clamp(u / (g.count ?? Math.min(1.4, d * 0.6)), 0, 1));
    const v = lerp(g.from ?? 0, g.to ?? 100, cu);
    let s = v.toFixed(g.decimals ?? 0).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    if (g.arabicDigits) s = s.replace(/\d/g, (q) => '٠١٢٣٤٥٦٧٨٩'[+q]);
    s = (g.prefix || '') + s + (g.suffix || '');
    const pos = g.at || [0.5, W < H ? 0.2 : 0.22];
    const size = unit * (g.size || 0.14);
    x.save(); x.translate(pos[0] * W, pos[1] * H); x.scale(inn * ease.smooth(out), inn * ease.smooth(out));
    setFont(x, size); x.textAlign = 'center'; x.textBaseline = 'middle'; x.direction = isAr(s) ? 'rtl' : 'ltr';
    const w = x.measureText(s).width;
    const bh = size * 1.35 + (g.label ? size * 0.55 : 0);
    x.fillStyle = 'rgba(0,0,0,0.55)'; roundRect(x, -w / 2 - size * 0.4, -size * 0.7, w + size * 0.8, bh, size * 0.2); x.fill();
    x.fillStyle = g.color || '#ffd60a'; x.fillText(s, 0, 0);
    if (g.label) drawWords(x, String(g.label).split(/\s+/).map((q) => ({ w: q })), 0, size * 0.78, size * 0.36, { fill: '#ffffff', weight: 700 });
    x.restore();
  }

  function label(x, g, u, d, P) {
    const c = P(g.on || g.to); if (!c || !c.on) return;
    const inn = ease.back(clamp(u / 0.3, 0, 1)), out = clamp((d - u) / 0.25, 0, 1);
    const size = unit * (g.size || 0.045);
    const side = g.side || (c.x > W / 2 ? 'left' : 'right');
    const lx = c.x + (side === 'left' ? -1 : 1) * unit * 0.2, ly = c.y - unit * 0.12;
    const words = String(g.text).split(/\s+/).map((w) => ({ w }));
    const tw = measureWords(x, words.map((q) => q.w), size, 900) + size * 1.2, thh = size * 1.7;
    x.save(); x.globalAlpha = out;
    x.strokeStyle = '#ffffff'; x.lineWidth = unit * 0.005;
    x.beginPath(); x.moveTo(c.x, c.y); x.lineTo(lerp(c.x, lx, inn), lerp(c.y, ly, inn)); x.stroke();
    x.fillStyle = x.strokeStyle; x.beginPath(); x.arc(c.x, c.y, unit * 0.009, 0, Math.PI * 2); x.fill();
    x.translate(lx, ly); x.scale(inn, inn);
    x.fillStyle = g.bg || th.accent;
    roundRect(x, -tw / 2, -thh / 2, tw, thh, thh * 0.3); x.fill();
    drawWords(x, words, 0, 0, size, { fill: g.color || '#ffffff' });
    x.restore();
  }

  function lowerThird(x, g, u, d) {
    const inn = ease.out(clamp(u / 0.4, 0, 1)), out = ease.inOut(clamp((d - u) / 0.35, 0, 1));
    const k = Math.min(inn, out);
    const size = unit * (g.size || 0.06);
    const y = H * (g.y || (W < H ? 0.84 : 0.86));
    const words = String(g.text).split(/\s+/).map((w) => ({ w }));
    const tw = Math.max(measureWords(x, words.map((q) => q.w), size), g.sub ? measureWords(x, String(g.sub).split(/\s+/), size * 0.55, 700) : 0) + size * 1.6;
    const bh = size * (g.sub ? 2.3 : 1.55);
    const rtl = isAr(g.text);
    const x0 = rtl ? W - tw - unit * 0.05 + (1 - k) * (tw + 80) : unit * 0.05 - (1 - k) * (tw + 80);
    x.save();
    x.fillStyle = g.bg || th.accent;
    roundRect(x, x0, y - bh / 2, tw, bh, size * 0.25); x.fill();
    drawWords(x, words, x0 + tw / 2, y - (g.sub ? size * 0.38 : 0), size, { fill: g.color || '#fff' });
    if (g.sub) drawWords(x, String(g.sub).split(/\s+/).map((w) => ({ w })), x0 + tw / 2, y + size * 0.62, size * 0.55, { fill: '#fff', weight: 700 });
    x.restore();
  }

  function slam(x, g, u, d) {
    const k = clamp(u / 0.16, 0, 1), out = clamp((d - u) / 0.2, 0, 1);
    const sc = lerp(2.8, 1, ease.out(k));
    const size = unit * (g.size || 0.16);
    const words = String(g.text).split(/\s+/).map((w) => ({ w }));
    x.save(); x.translate(W / 2, H * (g.y || 0.42)); x.scale(sc, sc); x.rotate((g.tilt ?? -4) * Math.PI / 180); x.globalAlpha = Math.min(1, k * 2) * out;
    drawWords(x, words, 0, 0, size, { fill: g.color || '#ffffff', stroke: '#000', strokeW: size * 0.2, shadow: 'rgba(0,0,0,0.4)' });
    x.restore();
  }

  function box(x, g, u, d) { // a text card / fact box
    const inn = ease.back(clamp(u / 0.3, 0, 1)), out = clamp((d - u) / 0.25, 0, 1);
    const size = unit * (g.size || 0.05);
    const pos = g.at || [0.5, 0.3];
    const words = String(g.text).split(/\s+/).map((w) => ({ w }));
    const ls = splitLines(x, words, size, W * 0.72);
    const tw = Math.max(...ls.map((l) => measureWords(x, l.map((q) => q.w), size))) + size * 1.4, thh = ls.length * size * 1.35 + size;
    x.save(); x.translate(pos[0] * W, pos[1] * H); x.scale(inn * out, inn * out);
    x.fillStyle = g.bg || 'rgba(255,255,255,0.95)'; roundRect(x, -tw / 2, -thh / 2, tw, thh, size * 0.4); x.fill();
    x.strokeStyle = g.border || th.accent; x.lineWidth = unit * 0.006; x.stroke();
    ls.forEach((l, i) => drawWords(x, l, 0, (i - (ls.length - 1) / 2) * size * 1.35, size, { fill: g.color || th.ink }));
    x.restore();
  }

  function image(x, g, u, d) {
    const img = images[g.src]; if (!img) return;
    const inn = ease.back(clamp(u / 0.3, 0, 1)), out = clamp((d - u) / 0.25, 0, 1);
    const pos = g.at || [0.5, 0.3], w = (g.w || 0.4) * W, h = w * img.height / img.width;
    x.save(); x.translate(pos[0] * W, pos[1] * H); x.scale(inn * out, inn * out); x.drawImage(img, -w / 2, -h / 2, w, h); x.restore();
  }

  function draw(x, t, P) {
    // persistent extras
    if (film.letterbox) { const a = (film.letterbox === true ? 0.1 : film.letterbox) * H; x.fillStyle = '#000'; x.fillRect(0, 0, W, a); x.fillRect(0, H - a, W, a); }
    if (film.vignette !== false) vignette(x, W, H, typeof film.vignette === 'number' ? film.vignette : 0.35);
    if (film.grain) { if (!grainTex) grainTex = makeGrain(256); x.save(); x.globalAlpha = film.grain; x.globalCompositeOperation = 'overlay'; const o = Math.floor(t * 24) * 53 % 256; x.translate(-o, -(o * 7) % 256); x.fillStyle = x.createPattern(grainTex, 'repeat'); x.fillRect(o, (o * 7) % 256, W, H); x.restore(); }
    for (const g of graphics) {
      const u = t - g.t; if (u < 0 || u > g.dur) continue;
      const ux = u;
      switch (g.type) {
        case 'title': title(x, g, ux, g.dur, t); break;
        case 'arrow': arrow(x, g, ux, g.dur, P); break;
        case 'circle': circle(x, g, ux, g.dur, P); break;
        case 'icon': icon(x, g, ux, g.dur, P, t); break;
        case 'counter': counter(x, g, ux, g.dur); break;
        case 'label': label(x, g, ux, g.dur, P); break;
        case 'lowerThird': lowerThird(x, g, ux, g.dur); break;
        case 'slam': slam(x, g, ux, g.dur); break;
        case 'box': box(x, g, ux, g.dur); break;
        case 'image': image(x, g, ux, g.dur); break;
        case 'caption': { const fake = { who: g.who || '', caption: true, t1: g.t + g.dur, words: String(g.text).split(/\s+/).map((w, i, a) => ({ w, t0: g.t + i * g.dur / a.length * 0.85, t1: g.t + (i + 1) * g.dur / a.length * 0.85 })) }; linePagesTmp(x, fake, t, P); break; }
        default: break;
      }
    }
    if (capMode === 'shorts') captionShorts(x, t, P);
    // full-frame effects last
    for (const g of graphics) {
      const u = t - g.t; if (u < 0 || u > g.dur + 0.01) continue;
      if (g.type === 'flash') { x.fillStyle = g.color || '#ffffff'; x.globalAlpha = (1 - u / g.dur) ** 2; x.fillRect(0, 0, W, H); x.globalAlpha = 1; }
      if (g.type === 'fade') { const a = g.dir === 'out' ? u / g.dur : 1 - u / g.dur; x.fillStyle = g.color || '#000'; x.globalAlpha = clamp(a, 0, 1); x.fillRect(0, 0, W, H); x.globalAlpha = 1; }
    }
    for (const g of graphics) if (g.type === 'fade' && g.dir === 'out' && t > g.t + g.dur) { x.fillStyle = g.color || '#000'; x.fillRect(0, 0, W, H); }
    if (film.progress) { x.fillStyle = 'rgba(255,255,255,0.25)'; x.fillRect(0, 0, W, unit * 0.008); x.fillStyle = film.progress === true ? th.accent : film.progress; x.fillRect(0, 0, W * clamp(t / duration, 0, 1), unit * 0.008); }
  }
  function linePagesTmp(x, ln, t, P) {
    const save = linePages.slice(); linePages.length = 0; linePages.push({ ...ln, pages: pagesOf(ln, maxWords) });
    captionShorts(x, t, P);
    linePages.length = 0; linePages.push(...save);
  }
  return { draw, sfxEvents: () => graphics.filter((g) => g.sfx !== false && (g.sfx || AUTO_SFX[g.type])).map((g) => ({ t: g.t, name: g.sfx || AUTO_SFX[g.type], dur: g.dur, g })) };
}

function vignette(x, W, H, a, rgb = '0,0,0') {
  const g = x.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.35, W / 2, H / 2, Math.max(W, H) * 0.75);
  g.addColorStop(0, `rgba(${rgb},0)`); g.addColorStop(1, `rgba(${rgb},${a})`);
  x.fillStyle = g; x.fillRect(0, 0, W, H);
}
function makeGrain(n) {
  const c = document.createElement('canvas'); c.width = c.height = n;
  const x = c.getContext('2d'); const d = x.createImageData(n, n); const R = rng(5);
  for (let i = 0; i < n * n; i++) { const v = 90 + R() * 165; d.data[i * 4] = d.data[i * 4 + 1] = d.data[i * 4 + 2] = v; d.data[i * 4 + 3] = 255; }
  x.putImageData(d, 0, 0); return c;
}

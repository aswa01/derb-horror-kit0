// Small procedural sound-effect synth (no samples needed): whoosh, swish, pop, tick, ding, boom, thud, hit, step, riser, magic, click.
const SR = 44100;
function mulberry(seed) { let a = seed >>> 0 || 1; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

// resonant band-pass (state variable filter) over a noise source with a moving cutoff
function sweptNoise(dur, f0, f1, q, env, seed = 1, curve = (u) => u) {
  const n = Math.floor(dur * SR), out = new Float32Array(n), R = mulberry(seed);
  let low = 0, band = 0;
  for (let i = 0; i < n; i++) {
    const u = i / n, f = f0 + (f1 - f0) * curve(u);
    const F = 2 * Math.sin(Math.PI * Math.min(0.45, f / SR));
    const x = R() * 2 - 1;
    low += F * band; const high = x - low - q * band; band += F * high;
    out[i] = band * env(u);
  }
  return out;
}
const tone = (dur, f0, f1, decay, harm = [1], phase = 0) => {
  const n = Math.floor(dur * SR), out = new Float32Array(n); let ph = phase;
  for (let i = 0; i < n; i++) {
    const u = i / n, f = f0 * Math.pow(f1 / f0, u);
    ph += 2 * Math.PI * f / SR;
    let s = 0; harm.forEach((a, k) => { s += a * Math.sin(ph * (k + 1)); });
    out[i] = s * Math.exp(-decay * i / SR) * Math.min(1, i / (0.002 * SR));
  }
  return out;
};
const mix = (...arrs) => { const n = Math.max(...arrs.map((a) => a[0].length)); const o = new Float32Array(n); for (const [a, g] of arrs) for (let i = 0; i < a.length; i++) o[i] += a[i] * g; return o; };
const bell = (u) => Math.sin(Math.PI * u) ** 1.6;

export function synth(name, opt = {}) {
  const seed = opt.seed || 1;
  switch (name) {
    case 'whoosh': return mix([sweptNoise(0.55, 300, 2600, 0.6, (u) => bell(Math.min(1, u * 1.15)), seed, (u) => Math.sin(Math.PI * u)), 0.55]);
    case 'swish': return mix([sweptNoise(0.28, 800, 4200, 0.5, (u) => bell(u), seed + 1, (u) => u), 0.5]);
    case 'pop': return mix([tone(0.12, 950, 320, 28, [1, 0.3]), 0.55], [sweptNoise(0.03, 3000, 3000, 1.2, (u) => 1 - u, seed), 0.25]);
    case 'click': return mix([sweptNoise(0.02, 4000, 4000, 0.8, (u) => 1 - u, seed), 0.5]);
    case 'tick': return mix([tone(0.035, 1700, 1500, 90, [1]), 0.32]);
    case 'ding': return mix([tone(1.1, 1320, 1320, 4.5, [1, 0.35, 0.18, 0.08]), 0.35]);
    case 'boom': return mix([tone(1.2, 95, 38, 3.2, [1, 0.25]), 0.9], [sweptNoise(0.5, 900, 120, 0.9, (u) => (1 - u) ** 3, seed), 0.6]);
    case 'thud': return mix([tone(0.35, 110, 55, 12, [1, 0.2]), 0.8], [sweptNoise(0.12, 500, 150, 1, (u) => (1 - u) ** 2, seed), 0.4]);
    case 'hit': return mix([sweptNoise(0.22, 2500, 600, 0.9, (u) => (1 - u) ** 2, seed), 0.6], [tone(0.2, 220, 120, 14), 0.4]);
    case 'step': case 'stepRun': {
      const R = mulberry(seed * 977 + 3); const k = name === 'stepRun' ? 1.5 : 1;
      return mix([sweptNoise(0.07, 600 + R() * 500, 250, 1.1, (u) => (1 - u) ** 3, seed), 0.22 * k], [tone(0.06, 120 + R() * 30, 70, 40), 0.18 * k]);
    }
    case 'riser': return mix([sweptNoise(1.6, 200, 5000, 0.5, (u) => u ** 2 * (u < 0.95 ? 1 : (1 - u) / 0.05), seed, (u) => u * u), 0.45], [tone(1.6, 200, 900, 0.3), 0.08]);
    case 'magic': { const o = new Float32Array(Math.floor(1.2 * SR)); [1046, 1318, 1568, 2093, 2637].forEach((f, i) => { const t = tone(0.7, f, f, 5, [1, 0.2]); const off = Math.floor(i * 0.07 * SR); for (let k = 0; k < t.length && off + k < o.length; k++) o[off + k] += t[k] * 0.16; }); return o; }
    case 'cash': return mix([tone(0.5, 2100, 2100, 8, [1, 0.5]), 0.25], [tone(0.5, 2650, 2650, 8, [1]), 0.2], [sweptNoise(0.08, 5000, 5000, 1, (u) => 1 - u, seed), 0.2]);
    case 'gasp': return mix([sweptNoise(0.4, 900, 1400, 0.8, (u) => bell(u), seed), 0.25]);
    case 'heartbeat': { const o = new Float32Array(Math.floor(0.9 * SR)); for (const [t0, g] of [[0, 1], [0.22, 0.7]]) { const b = tone(0.25, 70, 50, 18); const off = Math.floor(t0 * SR); for (let k = 0; k < b.length; k++) o[off + k] += b[k] * 0.9 * g; } return o; }
    default: return mix([tone(0.15, 660, 660, 20), 0.3]);
  }
}

// render a list of {t, name, gain?} events into a mono Float32 buffer of `duration` seconds
export function renderSfx(events, duration, master = 0.8) {
  const n = Math.ceil(duration * SR), buf = new Float32Array(n);
  let k = 0;
  for (const e of events) {
    k++;
    const list = [];
    if (e.name === 'tick' && e.dur) { // counters: accelerating ticks + a ding
      const cnt = Math.min(14, Math.max(4, Math.round(e.dur * 5)));
      const span = Math.min(1.4, e.dur * 0.6);
      for (let i = 0; i < cnt; i++) list.push({ t: e.t + span * Math.pow(i / cnt, 0.7), s: synth('tick', { seed: i }) });
      list.push({ t: e.t + span, s: synth('ding') });
    } else list.push({ t: e.t, s: synth(e.name, { seed: k }) });
    const g = (e.gain ?? 1) * (e.soft ? 0.5 : 1) * master;
    for (const it of list) {
      const off = Math.floor(it.t * SR);
      for (let i = 0; i < it.s.length && off + i < n; i++) if (off + i >= 0) buf[off + i] += it.s[i] * g;
    }
  }
  for (let i = 0; i < n; i++) buf[i] = Math.tanh(buf[i] * 1.1) * 0.95;
  return buf;
}

export function wavBuffer(samples, sr = SR) {
  const n = samples.length, b = Buffer.alloc(44 + n * 2);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVE', 8); b.write('fmt ', 12);
  b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(sr, 24); b.writeUInt32LE(sr * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34);
  b.write('data', 36); b.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++) b.writeInt16LE(Math.max(-32767, Math.min(32767, Math.round(samples[i] * 32767))), 44 + i * 2);
  return b;
}
// seamless ambience loops (seconds long) for night / horror / wind backgrounds
export function ambienceLoop(kind = 'night', seconds = 30) {
  const n = Math.floor(seconds * SR), xf = Math.floor(2 * SR), buf = new Float32Array(n + xf), R = mulberry(9);
  let low = 0, band = 0, low2 = 0, band2 = 0, ph1 = 0, ph2 = 0, ph3 = 0;
  for (let i = 0; i < n + xf; i++) {
    const t = i / SR;
    const gust = 0.55 + 0.45 * Math.sin(t * 0.37) * Math.sin(t * 0.13 + 1.1);
    const f = 380 + 260 * gust;
    const F = 2 * Math.sin(Math.PI * f / SR), x = R() * 2 - 1;
    low += F * band; const hi = x - low - 0.35 * band; band += F * hi;            // wind
    const F2 = 2 * Math.sin(Math.PI * 120 / SR); low2 += F2 * band2; const hi2 = x - low2 - 0.9 * band2; band2 += F2 * hi2; // rumble
    let v = 0;
    if (kind === 'wind' || kind === 'night' || kind === 'horror') v += band * 0.16 * gust;
    if (kind === 'night' || kind === 'horror' || kind === 'drone') v += band2 * 0.05;
    if (kind === 'horror' || kind === 'drone') {
      ph1 += 2 * Math.PI * 55 / SR; ph2 += 2 * Math.PI * 55.7 / SR; ph3 += 2 * Math.PI * 82.4 / SR;
      v += (Math.sin(ph1) + Math.sin(ph2) * 0.8 + Math.sin(ph3) * 0.35) * 0.07 * (0.6 + 0.4 * Math.sin(t * 0.21));
    }
    if (kind === 'night') { // distant crickets
      const c = (t * 2.3) % 1; if (c < 0.12 && Math.sin(t * 0.7) > -0.2) v += Math.sin(2 * Math.PI * 4400 * t) * 0.012 * Math.sin(Math.PI * c / 0.12) * (Math.sin(t * 180) > 0 ? 1 : 0.2);
    }
    buf[i] = v;
  }
  const out = buf.slice(0, n);
  for (let i = 0; i < xf; i++) { const a = i / xf; out[i] = out[i] * a + buf[n + i] * (1 - a); }
  let peak = 1e-6; for (const v of out) peak = Math.max(peak, Math.abs(v));
  for (let i = 0; i < n; i++) out[i] = out[i] / peak * 0.5;
  return out;
}
export const SFX_NAMES = ['whoosh', 'swish', 'pop', 'click', 'tick', 'ding', 'boom', 'thud', 'hit', 'step', 'stepRun', 'riser', 'magic', 'cash', 'gasp', 'heartbeat'];

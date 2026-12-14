// Low-Poly Stories - gesture, emotion and stance library.
// Angles are degrees. Arms/forearms/hands use Euler order XZY: x = flex (negative = forward/up), y = twist, z = abduction
// (right arm: negative z = away from the body). Elbow bend = negative x on the forearm. Defined for the RIGHT side;
// the left side is mirrored automatically (y and z flip sign).
const S = Math.sin, PI2 = Math.PI * 2;
const osc = (u, hz, ph = 0) => S(PI2 * hz * u + ph);

export const GESTURES = {
  wave: {
    dur: 2.2, f: (u) => {
      const w = osc(u, 2.3);
      return { pose: { armR: [-14, -90, -98], foreR: [-86 + 24 * w, 0, 0], handR: [8 * w, 0, 0] }, add: { head: [0, 0, -4], chest: [0, 5, -3] }, face: { smile: 0.75, browUp: 0.35 }, hand: { R: 'open' } };
    },
  },
  point: { dur: 2.0, aim: true, f: () => ({ pose: { foreR: [-6, 0, 0], handR: [0, 0, 0] }, add: { chest: [0, 4, 0] }, hand: { R: 'point' } }) },
  reach: { dur: 1.8, aim: true, f: () => ({ pose: { foreR: [-18, 0, 0], handR: [-10, 0, 0] }, add: { spine: [6, 0, 0] }, hand: { R: 'open' } }) },
  talk: {
    dur: 2.0, both: true, f: (u, p) => {
      const a = osc(u, 1.7, p.seed), b = osc(u, 1.3, p.seed + 2), c = osc(u, 0.45, p.seed + 1);
      return {
        pose: {
          armR: [-6 + 5 * c, 25, -16], foreR: [-72 + 12 * a, -55, 0], handR: [-8 + 6 * b, 0, 0],
          armL: [-4 - 4 * c, -25, 14], foreL: [-66 + 10 * b, 55, 0], handL: [-8 + 5 * a, 0, 0],
        }, add: { head: [2 * a, 3 * c, 0], chest: [0, 3 * c, 0] }, hand: { R: 'open', L: 'open' },
      };
    },
  },
  palmsUp: {
    dur: 1.6, both: true, f: (u) => {
      const b = Math.sin(Math.min(1, u * 3) * Math.PI) * 6;
      return { pose: { armR: [-8, 0, -22], foreR: [-78 - b, -95, 0], handR: [-18, 0, 0], armL: [-8, 0, 22], foreL: [-78 - b, 95, 0], handL: [-18, 0, 0] }, add: { head: [-4, 0, 5], chest: [-2, 0, 0] }, face: { browUp: 0.7 }, hand: { R: 'open', L: 'open' } };
    },
  },
  shrug: {
    dur: 1.4, both: true, f: (u, p, d) => {
      const k = Math.sin(Math.PI * Math.min(1, u / d)) ** 0.6;
      return { pose: { armR: [6, 0, -24], foreR: [-82, -95, 0], handR: [-20, 0, 0], armL: [6, 0, 24], foreL: [-82, 95, 0], handL: [-20, 0, 0] }, add: { head: [-3, 0, 9 * k], chest: [-2, 0, 0] }, sh: [0.04 * k, 0.04 * k], face: { browUp: 0.8, smile: -0.35, mouthWide: -0.2 }, hand: { R: 'open', L: 'open' } };
    },
  },
  handsHips: { dur: 2.5, both: true, f: () => ({ pose: { armR: [10, 90, -46], foreR: [-84, 0, 0], handR: [0, 0, 18], armL: [10, -90, 46], foreL: [-84, 0, 0], handL: [0, 0, -18] }, add: { chest: [-4, 0, 0], head: [-3, 0, 0] }, hand: { R: 'fist', L: 'fist' } }) },
  armsCross: { dur: 2.5, both: true, f: () => ({ ik: { R: { at: [0.13, 0.06, 0.15], pole: [-0.7, -0.6, -0.2] }, L: { at: [-0.13, 0.085, 0.13], pole: [0.7, -0.6, -0.2] } }, add: { chest: [-3, 0, 0], head: [-4, 0, 0] }, face: { smile: -0.15 }, hand: { R: 'fist', L: 'fist' } }) },
  think: {
    dur: 2.6, f: () => ({
      ik: { R: { at: [-0.03, 0.245, 0.16], pole: [-0.35, -1, 0.1], hand: [10, 0, 0] }, L: { at: [-0.06, 0.03, 0.17], pole: [0.4, -1, 0.1] } },
      add: { head: [-6, 10, 7], neck: [-3, 0, 0] }, face: { browIn: 0.4, smile: -0.15, squint: 0.2, lookYaw: 18, lookPitch: -14 }, hand: { R: 'fist', L: 'open' },
    }),
  },
  facepalm: {
    dur: 2.0, f: (u) => ({
      ik: { R: { at: [-0.01, 0.26, 0.2], pole: [-0.6, -0.8, 0.1], hand: [-30, 0, 0] } },
      add: { head: [18 + 2 * osc(u, 1.8), 4 * osc(u, 1.3), 0], neck: [6, 0, 0], chest: [4, 0, 0] }, face: { browIn: 0.7, smile: -0.5, blink: 0.85 }, hand: { R: 'open' },
    }),
  },
  celebrate: {
    dur: 2.0, both: true, f: (u) => {
      const p = osc(u, 2.6);
      return { pose: { armR: [-18, 0, -150 + 10 * p], foreR: [-28, 0, 0], armL: [-18, 0, 150 - 10 * p], foreL: [-28, 0, 0] }, add: { chest: [-8, 0, 0], head: [-10, 0, 0] }, sh: [0.03, 0.03], face: { smile: 1, open: 0.55, squint: 0.5, browUp: 0.5 }, hand: { R: 'fist', L: 'fist' } };
    },
  },
  fistPump: {
    dur: 1.4, f: (u) => {
      const p = Math.max(0, osc(u, 2.8));
      return { pose: { armR: [-30 - 18 * p, 60, -28], foreR: [-120 + 20 * p, 0, 0] }, add: { chest: [-4, -6, 0] }, face: { smile: 0.9, open: 0.3 * p, squint: 0.4 }, hand: { R: 'fist' } };
    },
  },
  scared: {
    dur: 2.0, both: true, f: (u) => {
      const sh = 0.008 * osc(u, 9);
      return { ik: { R: { at: [-0.13, 0.27 + sh, 0.3], pole: [-0.7, -1, -0.2], hand: [-45, 0, 0] }, L: { at: [0.13, 0.27 - sh, 0.3], pole: [0.7, -1, -0.2], hand: [-45, 0, 0] } }, add: { spine: [-7, 0, 0], chest: [-5, 0, 0], head: [-6, 0, 0] }, sh: [0.035, 0.035], face: { wide: 1, browUp: 0.7, browIn: 0.6, open: 0.35, mouthWide: 0.5, smile: -0.4 }, hand: { R: 'open', L: 'open' } };
    },
  },
  clap: {
    dur: 1.8, both: true, f: (u) => {
      const c = 0.5 + 0.5 * osc(u, 3.2);
      return { ik: { R: { at: [-0.025 - 0.09 * c, 0.06, 0.34], pole: [-0.6, -1, 0], twist: -40 }, L: { at: [0.025 + 0.09 * c, 0.06, 0.34], pole: [0.6, -1, 0], twist: -40 } }, add: { head: [3 * c, 0, 0] }, face: { smile: 0.85, squint: 0.3 }, hand: { R: 'open', L: 'open' } };
    },
  },
  angryFist: {
    dur: 1.8, f: (u) => {
      const s = osc(u, 5) * 8;
      return { pose: { armR: [-70 + s, 30, -22], foreR: [-58, 0, 0] }, add: { chest: [5, -5, 0], head: [6, 0, 0] }, face: { browIn: -0.9, browUp: -0.4, smile: -0.5, squint: 0.35, mouthWide: 0.4, open: 0.2 }, hand: { R: 'fist' } };
    },
  },
  headScratch: {
    dur: 2.0, f: (u) => {
      const s = osc(u, 4) * 0.015;
      return { ik: { R: { at: [-0.12, 0.43 + s, -0.04], pole: [-1, 0.2, 0.35], hand: [20, 0, 0] } }, add: { head: [8, -6, -8] }, face: { browIn: 0.5, smile: -0.25, squint: 0.2, lookYaw: -10, lookPitch: -10 }, hand: { R: 'open' } };
    },
  },
  holdOut: { dur: 2.0, both: true, f: () => ({ pose: { armR: [-55, 0, -10], foreR: [-30, -95, 0], handR: [-10, 0, 0], armL: [-55, 0, 10], foreL: [-30, 95, 0], handL: [-10, 0, 0] }, add: { spine: [5, 0, 0] }, hand: { R: 'open', L: 'open' } }) },
  cry: {
    dur: 2.6, both: true, f: (u) => {
      const s = 1.5 * osc(u, 6);
      return { ik: { R: { at: [-0.05, 0.27, 0.19], pole: [-0.5, -1, 0], hand: [-25, 0, 0] }, L: { at: [0.05, 0.27, 0.19], pole: [0.5, -1, 0], hand: [-25, 0, 0] } }, add: { head: [16 + s, 0, 0], chest: [8, 0, 0] }, sh: [0.02 + 0.01 * s, 0.02 + 0.01 * s], face: { browIn: 1, smile: -0.8, squint: 0.8, open: 0.25 }, hand: { R: 'open', L: 'open' } };
    },
  },
  nod: { dur: 1.2, fade: 0.12, f: (u) => ({ add: { head: [12 * Math.max(0, osc(u, 2.6)), 0, 0], neck: [4 * Math.max(0, osc(u, 2.6)), 0, 0] } }) },
  shake: { dur: 1.3, fade: 0.12, f: (u) => ({ add: { head: [0, 20 * osc(u, 2.4), 0], neck: [0, 6 * osc(u, 2.4), 0] }, face: { browIn: 0.3, smile: -0.25 } }) },
  bow: { dur: 1.8, f: () => ({ add: { spine: [22, 0, 0], chest: [12, 0, 0], head: [12, 0, 0] } }) },
  lookAround: { dur: 2.6, fade: 0.3, f: (u, p, d) => ({ add: { head: [-3, 38 * Math.sin(PI2 * u / Math.max(1.2, d)), 0], neck: [0, 14 * Math.sin(PI2 * u / Math.max(1.2, d)), 0] }, face: { browUp: 0.3 } }) },
  laugh: {
    dur: 1.8, f: (u) => {
      const s = Math.abs(osc(u, 4.5));
      return { add: { head: [-10 + 5 * s, 0, 3], chest: [-4 + 4 * s, 0, 0] }, face: { smile: 1, open: 0.25 + 0.4 * s, squint: 0.75, browUp: 0.3 } };
    },
  },
  phone: { dur: 3.0, f: () => ({ ik: { R: { at: [-0.05, 0.02, 0.33], pole: [-0.5, -1, -0.3], twist: -60, hand: [-25, 0, 0] } }, add: { head: [16, 0, 0], neck: [8, 0, 0] }, face: { lookPitch: 18 }, hand: { R: 'fist' } }) },
  call: { dur: 3.0, f: () => ({ ik: { R: { at: [-0.13, 0.34, 0.06], pole: [-0.6, -1, 0.1], hand: [10, 0, 0] } }, add: { head: [0, 0, -6] }, hand: { R: 'fist' } }) },
  heart: { dur: 1.8, f: () => ({ ik: { R: { at: [0.06, 0.1, 0.16], pole: [-0.5, -1, 0], hand: [0, 0, 0] } }, add: { head: [4, 0, 4] }, face: { smile: 0.5, squint: 0.2 }, hand: { R: 'open' } }) },
  victory: { dur: 1.8, f: () => ({ pose: { armR: [-20, 0, -160], foreR: [-10, 0, 0] }, add: { chest: [-6, 0, 4] }, face: { smile: 1, open: 0.4, squint: 0.4 }, hand: { R: 'fist' } }) },
  stop: { dur: 1.6, f: () => ({ ik: { R: { at: [-0.12, 0.27, 0.42], pole: [-0.5, -1, 0], hand: [-70, 0, 0] } }, add: { chest: [-3, 0, 0] }, face: { browIn: -0.4, smile: -0.2 }, hand: { R: 'open' } }) },
  hush: { dur: 1.8, f: () => ({ ik: { R: { at: [-0.005, 0.23, 0.19], pole: [-0.3, -1, 0], hand: [-5, 0, 0] } }, add: { head: [4, 0, 0] }, face: { browUp: 0.3, smile: -0.1 }, hand: { R: 'point' } }) },
};

export const GESTURE_NAMES = Object.keys(GESTURES);

// facial emotions (setFace parameters) + a small posture offset (degrees, additive)
export const EMOTIONS = {
  neutral: { face: {}, add: {} },
  happy: { face: { smile: 0.85, browUp: 0.25, squint: 0.2 }, add: { chest: [-3, 0, 0], head: [-2, 0, 0] } },
  laugh: { face: { smile: 1, open: 0.45, squint: 0.7, browUp: 0.3 }, add: { chest: [-4, 0, 0], head: [-6, 0, 0] } },
  sad: { face: { smile: -0.65, browIn: 0.85, browUp: 0.1, lookPitch: 8 }, add: { chest: [7, 0, 0], neck: [6, 0, 0], head: [8, 0, 0] }, sh: [-0.01, -0.01] },
  angry: { face: { smile: -0.45, browIn: -1, browUp: -0.45, squint: 0.35, mouthWide: 0.35 }, add: { chest: [3, 0, 0], head: [6, 0, 0] } },
  surprised: { face: { open: 0.6, wide: 1, browUp: 1, mouthWide: -0.3 }, add: { head: [-6, 0, 0], chest: [-3, 0, 0] } },
  scared: { face: { open: 0.35, wide: 0.9, browIn: 0.75, browUp: 0.6, mouthWide: 0.45, smile: -0.35 }, add: { chest: [-4, 0, 0], head: [-3, 0, 0] }, sh: [0.025, 0.025] },
  thinking: { face: { browIn: 0.35, smile: -0.1, squint: 0.2, lookYaw: 16, lookPitch: -12 }, add: { head: [-4, 8, 5] } },
  disgust: { face: { smile: -0.35, browIn: -0.5, squint: 0.5, mouthWide: 0.3 }, add: { head: [-4, -8, 0] } },
  smirk: { face: { smile: 0.45, browIn: -0.3, squint: 0.3, mouthWide: 0.3 }, add: { head: [-3, 0, 5] } },
  tired: { face: { blink: 0.45, smile: -0.2, browIn: 0.3 }, add: { chest: [6, 0, 0], head: [8, 0, 0] } },
  confident: { face: { smile: 0.4, browUp: 0.1, squint: 0.15 }, add: { chest: [-6, 0, 0], head: [-5, 0, 0] } },
  shocked: { face: { open: 0.85, wide: 1, browUp: 1, mouthWide: 0.1 }, add: { head: [-8, 0, 0], chest: [-6, 0, 0] }, sh: [0.03, 0.03] },
};
export const EMOTION_NAMES = Object.keys(EMOTIONS);

const MIRROR_JOINT = { armR: 'armL', foreR: 'foreL', handR: 'handL', armL: 'armR', foreL: 'foreR', handL: 'handR' };
// mirror a gesture result for the left side
export function mirrorResult(r) {
  const out = { ...r };
  if (r.pose) { out.pose = {}; for (const [k, v] of Object.entries(r.pose)) out.pose[MIRROR_JOINT[k] || k] = [v[0], -v[1], -v[2]]; }
  if (r.add) { out.add = {}; for (const [k, v] of Object.entries(r.add)) out.add[k] = [v[0], -v[1], -v[2]]; }
  if (r.hand) out.hand = { L: r.hand.R, R: r.hand.L };
  if (r.sh) out.sh = [r.sh[1], r.sh[0]];
  if (r.face && r.face.lookYaw) out.face = { ...r.face, lookYaw: -r.face.lookYaw };
  if (r.ik) out.ik = r.ik;
  return out;
}

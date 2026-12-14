// "البئر الملعونة" - sample low-poly horror episode built on a 33 s narration (story.wav).
// Timings come from story.transcript.txt. Render: node render.mjs examples/sample/story.episode.js
const WELL = [0.8, -2.6];
export default {
  title: 'البئر الملعونة',
  format: 'youtube',                 // 1920x1080 episode; render with --format shorts for the vertical Short
  fps: 24,
  narration: 'story.wav',
  transcript: 'story.transcript.json',
  ambience: 'night',
  tail: 3.4,                         // seconds of picture after the voice ends
  cast: {
    ahmed: { skin: '#b07a55', hair: 'short', beard: 'stubble', top: 'jacket', topColor: '#3b4252', top2Color: '#c9c2b5', pants: '#2b2f36' },
    woman: { sex: 'f', hair: 'long', hairColor: '#0b0b0d', top: 'dress', topColor: '#e9eef2', pants: '#e9eef2', skin: '#cfd6da', glow: '#cfe3ff' },
  },
  scenes: [
    { t: 0, set: { type: 'road', time: 'night' },              // في ليلة باردة، كان أحمد عائدا إلى قريته وحيدا
      cast: { ahmed: { at: [0.6, -7], face: 0 } },
      script: [[0.2, 'ahmed', 'walk', { to: [0.6, 1.5], speed: 1.1 }], [0.2, 'ahmed', 'emotion', { is: 'tired' }]],
      camera: [[0, 'follow', { on: 'ahmed', frame: 'full', angle: 10, shake: 0.25 }]] },
    { t: 4.5, set: { type: 'road', time: 'night' },            // الطريق كانت مظلمة، والريح تصفر بين الأشجار
      cast: { ahmed: { at: [0.5, 6], face: 180 } },
      script: [[0, 'ahmed', 'walk', { to: [0.5, -2], speed: 1.0 }]],
      camera: [[0, 'establish', { on: 'ahmed', world: 160, move: 'pullOut' }]] },
    { t: 9.2, set: { type: 'road', time: 'night' },            // فجأة، سمع صوت خطوات خلفه
      cast: { ahmed: { at: [0.5, 0], face: 180 } },
      script: [[0.1, 'ahmed', 'emotion', { is: 'scared' }], [0.4, 'ahmed', 'lookAround', { dur: 2.4 }]],
      camera: [[0, 'closeup', { on: 'ahmed', angle: 15, rel: 'body', move: 'pushIn' }]] },
    { t: 12.4, set: { type: 'road', time: 'night' },           // التفت، فلم يجد أحدا
      cast: { ahmed: { at: [0.5, 0], face: 180 } },
      script: [[0.1, 'ahmed', 'turn', { to: 0, dur: 0.8 }], [0.1, 'ahmed', 'emotion', { is: 'scared' }]],
      camera: [[0, 'cowboy', { on: 'ahmed', rel: 'body', world: 180, offset: 0.35 }]] },
    { t: 14.6, set: { type: 'field', time: 'night', props: [{ type: 'well', at: WELL }] },   // أسرع في مشيه حتى وصل إلى البئر القديمة
      cast: { ahmed: { at: [-4.5, 4.5], face: 140 } },
      script: [[0.1, 'ahmed', 'walk', { to: [-0.8, -1.1], speed: 1.9, faceTo: WELL }]],
      camera: [[0, 'follow', { on: 'ahmed', frame: 'full', angle: 35 }], [3.3, 'wide', { on: 'ahmed', world: 20 }]] },
    { t: 19.3, set: { type: 'field', time: 'night', props: [{ type: 'well', at: WELL }] },   // هناك رأى امرأة بثوب أبيض تنظر إليه دون أن تتحرك
      cast: { ahmed: { at: [-0.8, -1.1], face: 120 }, woman: { at: [2.0, -3.9], face: -60 } },
      script: [[0, 'woman', 'lookAt', { target: 'ahmed' }], [0, 'ahmed', 'lookAt', { target: 'woman' }], [2.6, 'ahmed', 'emotion', { is: 'shocked' }]],
      camera: [[0, 'medium', { on: 'woman', angle: 0, move: 'pushIn', dof: 0.9 }], [2.5, 'closeup', { on: 'ahmed', angle: 25 }]],
      graphics: [[0.6, 'circle', { on: 'woman.head', r: 0.12, dur: 1.6 }]] },
    { t: 25.0, set: { type: 'field', time: 'night', props: [{ type: 'well', at: WELL }] },   // اقترب منها وسألها: من أنت؟
      cast: { ahmed: { at: [-0.8, -1.1], face: 120 }, woman: { at: [2.0, -3.9], face: -60 } },
      script: [[0, 'woman', 'lookAt', { target: 'ahmed' }], [0.1, 'ahmed', 'walk', { to: [0.2, -1.6], speed: 0.6, faceTo: 'woman' }], [2.55, 'ahmed', 'say', 'من أنت؟', { dur: 0.75, caption: false, emotion: 'scared' }]],
      camera: [[0, 'twoShot', { on: ['ahmed', 'woman'], angle: 10, frame: 'full' }]] },
    { t: 28.3, set: { type: 'field', time: 'night', props: [{ type: 'well', at: WELL }] },   // لكنها اختفت فجأة، وبقي صدى ضحكتها في الظلام
      cast: { ahmed: { at: [0.2, -1.6], face: 135 }, woman: { at: [2.0, -3.9], face: -60 } },
      script: [[0.6, 'woman', 'hide'], [0.7, 'ahmed', 'scared', { dur: 2.4 }], [0.7, 'ahmed', 'emotion', { is: 'scared' }]],
      camera: [[0, 'twoShot', { on: ['ahmed', 'woman'], angle: 10, frame: 'full' }], [0.6, 'shake', { amount: 0.8 }], [1.6, 'closeup', { on: 'ahmed', angle: 20, move: 'pushIn' }]] },
  ],
  graphics: [
    [0.3, 'title', { text: 'البئر الملعونة', sub: 'حكاية من الدرب المظلم', dur: 2.6, bg: '#7a1010' }],
    [28.9, 'flash', { dur: 0.25 }],
    [33.3, 'lowerThird', { text: 'اشترك في القناة', sub: 'حكايات جديدة كل أسبوع', dur: 2.6, bg: '#7a1010' }],
    [35.6, 'fade', { dir: 'out', dur: 1.2 }],
  ],
  sfx: [[9.9, 'step', { gain: 1.4 }], [10.4, 'step', { gain: 1.5 }], [10.9, 'step', { gain: 1.6 }], [12.5, 'whoosh'], [19.4, 'riser'], [28.85, 'boom'], [29.0, 'gasp']],
  theme: { capHi: '#ff5a4a', accent: '#a11414', titleBg: '#7a1010' },
  vignette: 0.55, grain: 0.07,
};

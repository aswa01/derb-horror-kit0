// gesture gallery: one character performs every gesture in turn (used to check poses)
const G = ['wave', 'point', 'talk', 'palmsUp', 'shrug', 'handsHips', 'armsCross', 'think', 'facepalm', 'celebrate', 'fistPump', 'scared', 'clap', 'angryFist', 'headScratch', 'holdOut', 'cry', 'phone', 'call', 'heart', 'stop', 'hush', 'bow', 'victory'];
const script = G.map((g, i) => [0.5 + i * 2, 'anas', g, { dur: 1.8, at: [2, 1.4, 2] }]);
export default {
  title: 'gestures', format: 'square', duration: 0.5 + G.length * 2,
  set: { type: 'studio' },
  cast: { anas: { skin: '#c68e6a', hair: 'short', beard: 'stubble', top: 'tshirt', topColor: '#2f6fb2', pants: '#2b3a55', at: [0, 0], face: 0 } },
  script, captions: false,
  camera: [[0, 'full', { on: 'anas', angle: 20, world: 20 }]],
  G,
};

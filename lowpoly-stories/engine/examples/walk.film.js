export default {
  title: 'walk', format: 'square', duration: 6,
  set: { type: 'studio' },
  cast: { anas: { skin: '#c68e6a', hair: 'short', top: 'tshirt', topColor: '#2f6fb2', pants: '#2b3a55', at: [-2.5, 0], face: 90 } },
  script: [[0.3, 'anas', 'walk', { to: [2.5, 0] }], [4.4, 'anas', 'turn', { to: 0 }]], captions: false,
  camera: [[0, 'follow', { on: 'anas', frame: 'full', world: 0, extent: 0.75 }]],
};

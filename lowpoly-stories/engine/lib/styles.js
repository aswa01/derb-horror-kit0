// Low-Poly Stories - the visual style: faceted low-poly 3D (flat-shaded polygons, simple palette), soft shadows,
// moody fog and moonlight for night scenes. Geometry is already built with few segments in character.js and sets.js.
import * as THREE from 'three';

const ROUGH = { metal: 0.45, gold: 0.35, glass: 0.1, eyeWhite: 0.4, iris: 0.35, pupil: 0.3 };

function gradientTexture(stops, w = 4, h = 256) {
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  const g = cv.getContext('2d'); const gr = g.createLinearGradient(0, 0, 0, h);
  for (const [o, col] of stops) gr.addColorStop(o, col);
  g.fillStyle = gr; g.fillRect(0, 0, w, h);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}

export const STYLE_NAMES = ['lowpoly'];

export function makeStyle(name = 'lowpoly', opts = {}) {
  const cache = new Map();
  const S = { name: 'lowpoly', opts };
  S.headScale = opts.headScale ?? 1.16;
  S.eyeScale = opts.eyeScale ?? 1.1;
  S.handScale = 1.0;
  S.outline = null; S.stepFps = null; S.jitter = 0; S.lumpy = 0;
  S.lowpoly = true;
  S.toneMapping = THREE.ACESFilmicToneMapping;
  S.exposure = opts.exposure ?? 1.0;
  S.shadowRadius = 3;
  S.color = (hex) => new THREE.Color(hex);

  S.mat = (role, hex = '#cccccc', extra = {}) => {
    const key = role + '|' + hex + '|' + JSON.stringify(extra);
    if (cache.has(key)) return cache.get(key);
    const color = S.color(hex);
    let m;
    if (role === 'emissive') {
      m = new THREE.MeshBasicMaterial({ color, toneMapped: false });
    } else {
      const metal = extra.metalness ?? (role === 'metal' || role === 'gold' ? 0.6 : 0);
      m = new THREE.MeshStandardMaterial({ color, roughness: extra.roughness ?? ROUGH[role] ?? 0.88, metalness: metal, flatShading: true });
      if (role === 'glass') { m.transparent = true; m.opacity = 0.4; }
      if (extra.glow) { m.emissive = new THREE.Color(extra.glow); m.emissiveIntensity = extra.glowIntensity ?? 1.6; }
    }
    if (extra.side === 'double') m.side = THREE.DoubleSide;
    cache.set(key, m);
    return m;
  };
  S.outlineMat = () => null;
  S.addOutline = () => {};

  S.setupRenderer = (renderer) => {
    renderer.toneMapping = S.toneMapping; renderer.toneMappingExposure = S.exposure;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  };

  // background + fog; set: {sky:[top,bottom], fog:[near,far] | {density}, time}
  S.background = (scene, set = {}) => {
    const sky = set.sky || ['#8fb8de', '#f1e3c8'];
    scene.background = Array.isArray(sky) ? gradientTexture([[0, sky[0]], [0.65, sky[1]], [1, sky[1]]]) : new THREE.Color(sky);
    const fogCol = new THREE.Color(set.fogColor || (Array.isArray(sky) ? sky[1] : sky));
    if (set.fog === false) scene.fog = null;
    else if (set.fog && set.fog.density) scene.fog = new THREE.FogExp2(fogCol, set.fog.density);
    else { const f = set.fog || [30, 130]; scene.fog = new THREE.Fog(fogCol, f[0], f[1]); }
  };

  S.lights = (scene, set = {}) => {
    const L = {};
    L.hemi = new THREE.HemisphereLight(set.hemiSky || '#dfe9ff', set.hemiGround || '#6b5a48', 1.05 * (set.ambient ?? 1));
    scene.add(L.hemi);
    L.key = new THREE.DirectionalLight(set.keyColor || '#fff1dc', 2.5 * (set.keyLight ?? 1));
    L.keyDir = new THREE.Vector3(...(set.keyDir || [-0.55, 0.9, 0.62])).normalize();
    L.key.castShadow = true;
    L.key.shadow.mapSize.set(2048, 2048);
    L.key.shadow.bias = -0.0005; L.key.shadow.normalBias = 0.03; L.key.shadow.radius = S.shadowRadius;
    const sc = L.key.shadow.camera; sc.left = -12; sc.right = 12; sc.top = 12; sc.bottom = -12; sc.near = 0.5; sc.far = 80;
    scene.add(L.key); scene.add(L.key.target);
    L.fill = new THREE.DirectionalLight(set.fillColor || '#cfdcff', 0.5 * (set.fillLight ?? 1));
    L.fill.position.set(6, 3, 5); scene.add(L.fill);
    L.rim = new THREE.DirectionalLight(set.rimColor || '#ffffff', 1.0 * (set.rimLight ?? 1));
    L.rim.position.set(2, 4, -7); scene.add(L.rim);
    L.focus = (p, radius = 10) => {
      L.key.position.set(p.x + L.keyDir.x * 30, p.y + L.keyDir.y * 30, p.z + L.keyDir.z * 30);
      L.key.target.position.copy(p);
      const c = L.key.shadow.camera; c.left = -radius; c.right = radius; c.top = radius; c.bottom = -radius; c.updateProjectionMatrix();
    };
    L.focus(new THREE.Vector3(0, 0, 0), 12);
    return L;
  };

  S.lumpify = (geo) => geo;
  S.caption = 'shorts';
  return S;
}

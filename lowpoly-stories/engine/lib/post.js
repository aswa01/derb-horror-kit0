// Low-Poly Stories - post-processing: background depth of field (the soft blurred backdrop of close-ups) and a light grade.
// Cheap enough for software rendering: the blur runs at quarter resolution and only averages background pixels,
// so the in-focus character never bleeds into the blurred background.
import * as THREE from 'three';

const VERT = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const DEPTH = `
uniform sampler2D tDepth; uniform float uNear, uFar, uFocus, uRange, uStrength;
float linZ(vec2 uv){ float d = texture2D(tDepth, uv).x; float z = d * 2.0 - 1.0; return 2.0 * uNear * uFar / (uFar + uNear - z * (uFar - uNear)); }
float bgAmount(vec2 uv){ return clamp((linZ(uv) - uFocus * 1.08) / (uFocus * uRange), 0.0, 1.0); }
`;

export function createPost(renderer, w, h) {
  const depthTexture = new THREE.DepthTexture(w, h);
  depthTexture.type = THREE.UnsignedIntType;
  const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4, depthTexture });
  const qw = Math.max(2, Math.round(w / 4)), qh = Math.max(2, Math.round(h / 4));
  const opt = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false };
  const rtA = new THREE.WebGLRenderTarget(qw, qh, opt), rtB = new THREE.WebGLRenderTarget(qw, qh, opt);
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); quad.frustumCulled = false;
  const scene = new THREE.Scene(); scene.add(quad);
  const depthU = () => ({ tDepth: { value: depthTexture }, uNear: { value: 0.05 }, uFar: { value: 500 }, uFocus: { value: 2 }, uRange: { value: 0.7 }, uStrength: { value: 0 } });

  // full -> quarter resolution, background-weighted (rgb * w, w)
  const down = new THREE.ShaderMaterial({
    uniforms: { tColor: { value: rt.texture }, uTexel: { value: new THREE.Vector2(1 / w, 1 / h) }, ...depthU() },
    vertexShader: VERT, depthTest: false, depthWrite: false, toneMapped: false,
    fragmentShader: `varying vec2 vUv; uniform sampler2D tColor; uniform vec2 uTexel; ${DEPTH}
      void main(){ vec4 acc = vec4(0.0);
        for (int i = 0; i < 4; i++) { vec2 o = vec2(i == 0 || i == 2 ? -1.0 : 1.0, i < 2 ? -1.0 : 1.0) * uTexel * 1.0;
          vec2 uv = vUv + o; float wgt = bgAmount(uv); acc += vec4(texture2D(tColor, uv).rgb * wgt, wgt); }
        gl_FragColor = acc * 0.25; }`,
  });
  // separable gaussian on the quarter-res image (premultiplied by the background weight)
  const blur = new THREE.ShaderMaterial({
    uniforms: { tSrc: { value: null }, uDir: { value: new THREE.Vector2() } },
    vertexShader: VERT, depthTest: false, depthWrite: false, toneMapped: false,
    fragmentShader: `varying vec2 vUv; uniform sampler2D tSrc; uniform vec2 uDir;
      void main(){ float w[5]; w[0]=0.227027; w[1]=0.1945946; w[2]=0.1216216; w[3]=0.054054; w[4]=0.016216;
        vec4 s = texture2D(tSrc, vUv) * w[0];
        for (int i = 1; i < 5; i++) { s += texture2D(tSrc, vUv + uDir * float(i)) * w[i]; s += texture2D(tSrc, vUv - uDir * float(i)) * w[i]; }
        gl_FragColor = s; }`,
  });
  // composite: sharp where in focus, blurred background behind, then grade + tone map + sRGB
  const comp = new THREE.ShaderMaterial({
    uniforms: { tColor: { value: rt.texture }, tBlur: { value: rtA.texture }, uSat: { value: 1.1 }, uContrast: { value: 1.1 }, uTint: { value: new THREE.Vector3(1.02, 1.0, 0.97) }, ...depthU() },
    vertexShader: VERT, depthTest: false, depthWrite: false,
    fragmentShader: `varying vec2 vUv; uniform sampler2D tColor; uniform sampler2D tBlur; uniform float uSat; uniform float uContrast; uniform vec3 uTint; ${DEPTH}
      void main(){ vec3 sharp = texture2D(tColor, vUv).rgb; vec4 b = texture2D(tBlur, vUv);
        vec3 bl = b.a > 0.002 ? b.rgb / b.a : sharp;
        float m = smoothstep(0.0, 1.0, bgAmount(vUv)) * clamp(b.a * 3.0, 0.0, 1.0) * uStrength;
        vec3 col = mix(sharp, bl, m) * uTint;
        float l = dot(col, vec3(0.2126, 0.7152, 0.0722)); col = max(mix(vec3(l), col, uSat), 0.0);
        col = 0.18 * pow(col / 0.18, vec3(uContrast));
        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });

  function render(sceneMain, camera, { focus = 2, strength = 0, range = 0.7 } = {}) {
    for (const m of [down, comp]) { const u = m.uniforms; u.uNear.value = camera.near; u.uFar.value = camera.far; u.uFocus.value = focus; u.uRange.value = range; u.uStrength.value = strength; }
    renderer.setRenderTarget(rt); renderer.clear(); renderer.render(sceneMain, camera);
    if (strength > 0.001) {
      quad.material = down; renderer.setRenderTarget(rtA); renderer.render(scene, cam);
      const tx = 1 / qw, ty = 1 / qh;
      for (const k of [1.6, 2.6]) {
        quad.material = blur;
        blur.uniforms.tSrc.value = rtA.texture; blur.uniforms.uDir.value.set(tx * k, 0); renderer.setRenderTarget(rtB); renderer.render(scene, cam);
        blur.uniforms.tSrc.value = rtB.texture; blur.uniforms.uDir.value.set(0, ty * k); renderer.setRenderTarget(rtA); renderer.render(scene, cam);
      }
    }
    quad.material = comp; renderer.setRenderTarget(null); renderer.render(scene, cam);
  }
  return { render };
}

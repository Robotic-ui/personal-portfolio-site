/* ==========================================================================
   SHARED AURORA SKY — about.html / contact.html
   Same WebGL sky + scroll parallax as index.html (inline copy kept there
   because tests pin index.html's shader inline). Requires three.js r128
   loaded before this file. All DOM lookups are null-guarded.
   ========================================================================== */
(function(){
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var canvas = document.getElementById('aurora-canvas');
  if(!canvas) return;
  var renderer, scene, camera, material, plane;
  var mouse = new THREE.Vector2(0.5, 0.5);
  var mouseSmooth = new THREE.Vector2(0.5, 0.5);
  var startTime = performance.now();
  var raf = null;
  var running = true;

  function init(){
    if(typeof THREE === 'undefined'){ document.body.classList.add('aurora-failed'); return false; }
    try {
      renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(window.innerWidth, window.innerHeight);
    } catch (e) { document.body.classList.add('aurora-failed'); return false; }

    scene = new THREE.Scene();
    camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 10);
    camera.position.z = 5;

    var vertexShader = 'varying vec2 vUv;\nvoid main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';

    var fragmentShader = [
      'precision highp float;',
      'varying vec2 vUv;',
      'uniform float uTime;',
      'uniform vec2 uMouse;',
      'uniform float uBandY;',
      'uniform float uBandHeight;',
      'uniform float uIntensity;',
      'uniform float uAspect;',
      'uniform float uScroll;',
      '',
      '// hash / noise / fbm',
      'float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }',
      'float noise(vec2 p){',
      '  vec2 i = floor(p); vec2 f = fract(p);',
      '  vec2 u = f*f*f*(f*(f*6.0-15.0)+10.0);',
      '  return mix(mix(hash(i), hash(i+vec2(1,0)), u.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), u.x), u.y);',
      '}',
      'float fbm(vec2 p){',
      '  float v = 0.0; float a = 0.5;',
      '  for(int i = 0; i < 4; i++){ v += a * noise(p); p = p * 2.02 + vec2(11.3, 7.7); a *= 0.5; }',
      '  return v;',
      '}',
      '',
      'void main(){',
      '  vec2 uv = vUv;',
      '  // parallax with scroll: sky drifts slightly slower than content',
      '  uv.y += uScroll * 0.12;',
      '  float t = uTime * 0.12;',
      '',
      '  // sky gradient (deep indigo -> violet -> pink at horizon)',
      '  vec3 skyDeep = vec3(0.023, 0.043, 0.118);',
      '  vec3 skyIndigo = vec3(0.039, 0.070, 0.188);',
      '  vec3 skyViolet = vec3(0.227, 0.180, 0.369);',
      '  vec3 skyPink = vec3(0.412, 0.290, 0.478);',
      '  float gy = uv.y;',
      '  vec3 sky = mix(skyDeep, skyIndigo, smoothstep(0.0, 0.55, gy));',
      '  sky = mix(sky, skyViolet, smoothstep(0.35, 0.78, gy));',
      '  sky = mix(sky, skyPink, smoothstep(0.78, 1.0, gy));',
      '  // warm horizon glow (very low)',
      '  sky += vec3(0.91, 0.45, 0.16) * 0.12 * (1.0 - smoothstep(0.0, 0.42, gy));',
      '',
      '  // subtle mouse displacement (position only — never speed)',
      '  vec2 m = uMouse;',
      '  vec2 p = vec2(uv.x * uAspect, uv.y);',
      '  vec2 mp = vec2(m.x * uAspect, m.y);',
      '  float dist = distance(p, mp);',
      '  float ripple = sin(dist * 18.0 - uTime * 4.5) * exp(-dist * 4.0) * 0.5;',
      '',
      '  // ---- dynamic natural color cycle (~6 s per phase, ~1.5 s crossfade) ----',
      '  float phaseIdx = floor(uTime / 6.0);',
      '  float phaseF = fract(uTime / 6.0);',
      '  float crossfade = smoothstep(0.75, 1.0, phaseF);',
      '  float ph = mod(phaseIdx, 4.0);',
      '  float phNext = mod(phaseIdx + 1.0, 4.0);',
      '  // per-phase palettes: body / lower-edge / upper-fringe',
      '  vec3 body1 = vec3(0.184, 0.749, 0.443);  // GREEN #2FBF71',
      '  vec3 body2 = vec3(0.545, 0.361, 0.965);  // PURPLE #8B5CF6',
      '  vec3 body3 = vec3(0.957, 0.447, 0.714);  // PINK #F472B6',
      '  vec3 body4 = vec3(0.898, 0.282, 0.302);  // RED #E5484D',
      '  vec3 low1 = vec3(0.118, 0.561, 0.353);   // deep green edge',
      '  vec3 low2 = vec3(0.357, 0.204, 0.722);   // deep purple edge',
      '  vec3 low3 = vec3(0.761, 0.255, 0.498);   // deep pink edge',
      '  vec3 low4 = vec3(0.651, 0.118, 0.200);   // deep crimson edge',
      '  vec3 top1 = vec3(0.486, 0.910, 0.647);   // bright green fringe',
      '  vec3 top2 = vec3(0.769, 0.647, 1.000);   // bright lilac fringe',
      '  vec3 top3 = vec3(0.984, 0.761, 0.859);   // bright pink fringe',
      '  vec3 top4 = vec3(1.000, 0.608, 0.561);   // coral fringe',
      '  vec3 body, lower, top, bodyNext, lowerNext, topNext;',
      '  if(ph < 0.5){ body = body1; lower = low1; top = top1; }',
      '  else if(ph < 1.5){ body = body2; lower = low2; top = top2; }',
      '  else if(ph < 2.5){ body = body3; lower = low3; top = top3; }',
      '  else { body = body4; lower = low4; top = top4; }',
      '  if(phNext < 0.5){ bodyNext = body1; lowerNext = low1; topNext = top1; }',
      '  else if(phNext < 1.5){ bodyNext = body2; lowerNext = low2; topNext = top2; }',
      '  else if(phNext < 2.5){ bodyNext = body3; lowerNext = low3; topNext = top3; }',
      '  else { bodyNext = body4; lowerNext = low4; topNext = top4; }',
      '  body = mix(body, bodyNext, crossfade);',
      '  lower = mix(lower, lowerNext, crossfade);',
      '  top = mix(top, topNext, crossfade);',
      '',
      '  // ---- ONE broad aurora band/ribbon across the full width ----',
      '  // perspective: light nearer the horizon (bottom) is wider + brighter + slower; upper edge recedes',
      '  float persp = 0.45 + 0.55 * (1.0 - uv.y);',
      '  // gentle expansion/drift toward the camera',
      '  float expand = 1.0 + 0.10 * sin(uTime * 0.11);',
      '  float yCenter = uBandY - 0.015 * sin(uTime * 0.07);',
      '  float bandHeight = uBandHeight * expand;',
      '  // domain-warped coords: advect noise by lower-frequency noise so forms swirl/morph',
      '  vec2 warp = vec2(fbm(vec2(uv.x * 1.4 + t * 0.35, uv.y * 1.2)), fbm(vec2(uv.x * 1.4 + 5.2 - t * 0.28, uv.y * 1.2 + 2.0)));',
      '  vec2 wob = uv + warp * 0.22;',
      '  float waveTop = sin(wob.x * 3.4 + t * 0.9) * 0.05 + fbm(vec2(wob.x * 1.7, t * 0.45)) * 0.09;',
      '  float waveBot = sin(wob.x * 2.6 - t * 0.7 + 2.1) * 0.05 + fbm(vec2(wob.x * 1.4 + 5.0, t * 0.3)) * 0.08;',
      '  waveTop += ripple * 0.03;',
      '  float topEdge = yCenter + bandHeight * 0.5 + waveTop;',
      '  float botEdge = yCenter - bandHeight * 0.5 * persp + waveBot;',
      '  float band = smoothstep(botEdge, botEdge + 0.10, uv.y) * (1.0 - smoothstep(topEdge - 0.08, topEdge + 0.05, uv.y));',
      '  // large soft cloud-like density within the band (not ray columns)',
      '  float cloud = fbm(vec2(wob.x * 3.0 + t * 0.5, uv.y * 3.5 - t * 0.3));',
      '  float density = smoothstep(0.20, 0.75, cloud);',
      '  // slow evolving envelope (~4–8s): regions swell, drift and dissolve',
      '  float envelope = 0.45 + 0.55 * (0.5 + 0.5 * sin(t * 1.9 + fbm(vec2(uv.x * 1.1, t * 0.22)) * 6.283));',
      '  float envDrift = 0.65 + 0.35 * sin(uTime * 0.45 + uv.x * 2.2 + cloud * 2.0);',
      '  // gentle brightness shimmer',
      '  float shimmer = 0.84 + 0.16 * sin(t * 1.4 + uv.x * 5.0);',
      '  // fade down into the mountains: vertical falloff toward horizon',
      '  float fadeDown = smoothstep(0.04, 0.26, uv.y);',
      '  // brightness rises near the horizon (closer to camera)',
      '  float glow = band * density * envelope * envDrift * shimmer * fadeDown * persp;',
      '  // vertical color ramp within band: lower edge -> body -> top fringe',
      '  float height = clamp((uv.y - botEdge) / max(topEdge - botEdge, 0.001), 0.0, 1.0);',
      '  vec3 ramp = mix(lower, body, smoothstep(0.0, 0.45, height));',
      '  ramp = mix(ramp, top, smoothstep(0.55, 1.0, height));',
      '  vec3 auroraColor = ramp;  // linear glow — squared falloff was erasing the band',
      '  float aurora = glow;',
      '',
      '  // stars: soft specks with slow twinkle',
      '  vec2 sp = uv * vec2(90.0, 55.0);',
      '  vec2 si = floor(sp);',
      '  vec2 sc = vec2(hash(si + 3.1), hash(si + 7.7));',
      '  vec2 soff = fract(sp) - sc;',
      '  float star = step(0.992, hash(si)) * exp(-dot(soff, soff) * 320.0) * (0.6 + 0.4 * sin(uTime * 1.3 + hash(si + 11.0) * 6.283));',
      '  float starMask = smoothstep(0.2, 0.6, uv.y);',
      '',
      '  // combine',
      '  vec3 col = sky;',
      '  // soft blurred aurora edge via gentle falloff',
      '  vec3 ag = auroraColor * min(aurora, 2.0) * uIntensity;',
      '  float agMax = max(ag.r, max(ag.g, ag.b));',
      '  col += ag * min(1.0, 0.85 / max(agMax, 0.001)); // hue-safe clip: never blows to white',
      '  col += vec3(1.0, 1.0, 1.0) * star * starMask * 0.85;',
      '  // deep vignette',
      '  float vig = smoothstep(1.35, 0.25, distance(uv, vec2(0.5, 0.45)));',
      '  col *= mix(0.72, 1.0, vig);',
      '',
      '  // faint hash-noise dither (±1/255) to kill gradient banding',
      '  float dither = hash(gl_FragCoord.xy + fract(uTime) * 61.7) - 0.5;',
      '  col += dither / 255.0;',
      '',
      '  gl_FragColor = vec4(col, 1.0);',
      '}'
    ].join('\n');

    material = new THREE.ShaderMaterial({
      vertexShader: vertexShader,
      fragmentShader: fragmentShader,
      uniforms: {
        uTime: { value: 0 },
        uMouse: { value: new THREE.Vector2(0.5, 0.5) },
        uBandY: { value: 0.82 },   /* band rides just under the nav bar (same as index) */
        uBandHeight: { value: 0.28 },
        uIntensity: { value: 1.2 },
        uAspect: { value: window.innerWidth / window.innerHeight },
        uScroll: { value: 0 }
      }
    });

    plane = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
    scene.add(plane);
    return true;
  }

  function resize(){
    if(!renderer) return;
    renderer.setSize(window.innerWidth, window.innerHeight);
    if(material) material.uniforms.uAspect.value = window.innerWidth / window.innerHeight;
  }

  function animate(now){
    if(!running) return;
    var t = (now - startTime) / 1000; // fixed constant rate — the ONLY speed source
    material.uniforms.uTime.value = t;
    mouseSmooth.lerp(mouse, 0.06);
    material.uniforms.uMouse.value.copy(mouseSmooth);
    material.uniforms.uScroll.value = window.scrollY / 400;
    renderer.render(scene, camera);
    if(!reduce) raf = requestAnimationFrame(animate);
  }

  if(init()){
    // pointer move → subtle position-only displacement (never speed)
    window.addEventListener('pointermove', function(e){
      mouse.set(e.clientX / window.innerWidth, 1 - e.clientY / window.innerHeight);
    });
    // scroll parallax (sky slowest, terrain mid, city fastest — position-only)
    var layerUpper = document.getElementById('layerUpper');
    var layerMid = document.getElementById('layerMid');
    var cityBand = document.getElementById('cityBand');
    function applyParallax(){
      var s = window.scrollY;
      if(layerUpper) layerUpper.style.transform = 'translateY(' + (s * -0.18).toFixed(1) + 'px)';
      if(layerMid) layerMid.style.transform = 'translateY(' + (s * -0.32).toFixed(1) + 'px)';
      if(cityBand) cityBand.style.transform = 'translateY(' + (s * -0.50).toFixed(1) + 'px)';
    }
    applyParallax();
    window.addEventListener('scroll', function(){
      material.uniforms.uScroll.value = window.scrollY / 400;
      applyParallax();
    }, { passive: true });
    window.addEventListener('resize', resize);
    document.addEventListener('visibilitychange', function(){
      if(document.hidden){ running = false; if(raf) cancelAnimationFrame(raf); }
      else { running = true; raf = requestAnimationFrame(animate); }
    });
    if(reduce){
      // static beautiful frame
      var now = performance.now();
      material.uniforms.uTime.value = (now - startTime) / 1000;
      material.uniforms.uMouse.value.copy(mouseSmooth);
      material.uniforms.uScroll.value = window.scrollY / 400;
      renderer.render(scene, camera);
    } else {
      raf = requestAnimationFrame(animate);
    }
  }
})();
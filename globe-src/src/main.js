// OdinThor live globe. One bundle serves three surfaces:
//   full   - /globe/ on odinthor.echo-op.com
//   embed  - the homepage hero (?embed=1)
//   widget - inside ChatGPT / Claude through the OdinThor MCP app
// Public data only: the FORGE snapshot, the cached USGS feed, and USGS itself.
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { FXAAPass } from 'three/examples/jsm/postprocessing/FXAAPass.js';
import { CSS } from './style.js';
import * as S from './shaders.js';
import { DEG, geoToVec3, arcDeg, subsolarPoint, AXES, MODEL, GEOMAG_NORTH, geometricVerdict } from './geo.js';
import { normSnapshot, quakesFromFeed, quakesFromSnapshot, quakesFromObservations } from './data.js';

const SCRIPT_URL = (document.currentScript && document.currentScript.src) || location.href;
const ASSET_BASE = new URL('.', SCRIPT_URL).href;
export const VERSION = '1.0.1';
const USGS_DAY = 'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson';
const USGS_WEEK = 'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson';

const C = { odin: '#57d7ff', thor: '#b79aff', junction: '#efe6ff', amber: '#ffb454', red: '#ff4f4a', grey: '#7d8fa3', good: '#5fd68a' };

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n, d = 1) => (n === null || n === undefined || !Number.isFinite(n) ? '—' : n.toFixed(d));

function mixHex(a, b, t) {
  const ca = new THREE.Color(a), cb = new THREE.Color(b);
  return ca.lerp(cb, clamp(t, 0, 1));
}
function satColor(sat) {
  if (sat === null) return new THREE.Color(C.grey);
  const t = clamp(sat / MODEL.releaseSaturation, 0, 1);
  return t < 0.75 ? mixHex(C.odin, C.amber, t / 0.75) : mixHex(C.amber, C.red, (t - 0.75) / 0.25);
}
const MAG_STOPS = [[2.5, '#ffe27a'], [4, '#ffb454'], [5, '#ff7438'], [6, '#ff3b5c'], [7, '#ff2bd6']];
function magColor(m) {
  if (m <= MAG_STOPS[0][0]) return new THREE.Color(MAG_STOPS[0][1]);
  for (let i = 1; i < MAG_STOPS.length; i++) {
    if (m <= MAG_STOPS[i][0]) {
      const [m0, c0] = MAG_STOPS[i - 1], [m1, c1] = MAG_STOPS[i];
      return mixHex(c0, c1, (m - m0) / (m1 - m0));
    }
  }
  return new THREE.Color(MAG_STOPS[MAG_STOPS.length - 1][1]);
}
function flareTone(cls) {
  const k = (cls || '').trim().charAt(0).toUpperCase();
  return { X: '#ff4f8b', M: '#ff7a3c', C: '#ffd36b', B: '#9fd8ff', A: '#9fb3c8' }[k] || '#ffffff';
}
function ago(ms) {
  if (!Number.isFinite(ms)) return '—';
  const s = Math.max(0, Math.round(ms / 1000));
  if (s < 90) return `${s} s ago`;
  const m = Math.round(s / 60);
  if (m < 90) return `${m} min ago`;
  const h = Math.round(m / 60);
  return h < 48 ? `${h} h ago` : `${Math.round(h / 24)} d ago`;
}
const hhmm = (t) => (Number.isFinite(t) ? new Date(t).toISOString().slice(11, 16) + ' UTC' : '—');
const ymdhm = (t) => (Number.isFinite(t) ? new Date(t).toISOString().slice(0, 16).replace('T', ' ') + ' UTC' : '—');
function latlon(lat, lon) {
  return `${Math.abs(lat).toFixed(1)}°${lat < 0 ? 'S' : 'N'} ${Math.abs(lon).toFixed(1)}°${lon < 0 ? 'W' : 'E'}`;
}

function glowTexture(inner = 'rgba(255,255,255,1)', mid = 'rgba(255,255,255,0.25)') {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, inner);
  grd.addColorStop(0.25, mid);
  grd.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const TEMPLATE = `
<canvas class="og-canvas" tabindex="0" aria-label="Interactive 3D Earth showing the Odin and Thor corridors, the five Odin watch zones and live USGS earthquakes. Drag to rotate, scroll or pinch to zoom."></canvas>
<div class="og-labels" aria-hidden="true"></div>
<header class="og-title">
  <div class="og-brand"><span>ODIN</span><span class="og-t">THOR</span></div>
  <div class="og-sub">LIVE PLANETARY CHARGE WATCH</div>
  <div class="og-live" role="status"><i class="og-dot"></i><span data-k="live">Connecting to the public snapshot…</span></div>
  <div class="og-disc">Research model scored in public, not an official earthquake or tsunami warning.</div>
</header>
<section class="og-sun og-panel" aria-label="Live solar readings">
  <div class="og-stat"><b data-k="flare">—</b><span>Flare now</span></div>
  <div class="og-stat"><b data-k="peak">—</b><span>24 h peak</span></div>
  <div class="og-stat"><b data-k="kp">—</b><span>Kp index</span></div>
  <div class="og-stat"><b data-k="density">—</b><span>Wind density</span></div>
  <div class="og-stat"><b data-k="speed">—</b><span>Wind speed</span></div>
  <div class="og-stat"><b data-k="score2">—</b><span>Score</span></div>
  <div class="og-meter"><div class="og-mlabel">Density vs charging line <em data-k="dline">—</em></div><div class="og-bar" data-k="dbar"><i></i><u></u></div></div>
  <div class="og-meter"><div class="og-mlabel">Polar absorption · ground share <em data-k="split">—</em></div><div class="og-split" data-k="sbar"><i></i><i></i></div></div>
</section>
<div class="og-zstrip" data-k="zstrip"></div>
<aside class="og-rail" aria-label="Zones, score and earthquakes">
  <button class="og-handle" type="button" data-k="handle">ZONES · SCORE · QUAKES</button>
  <div class="og-panel og-zones"><h3>Odin watch zones</h3><div data-k="zones"></div><p class="og-fine">Bar = modelled ground saturation. Amber line = 0.8, where the model releases the whole charge at once.</p></div>
  <div class="og-panel og-score"><h3>Scored in public</h3><div class="og-score-big" data-k="score">—</div><p class="og-fine" data-k="scorenote">Historical dataset, scored under the dataset's own rules.</p></div>
  <div class="og-panel og-quakes"><h3>Earthquakes · USGS</h3>
    <div class="og-seg" role="group" aria-label="Earthquake window"><button type="button" data-q="day" class="on">24 h · M2.5+</button><button type="button" data-q="week">7 days · M4.5+</button></div>
    <p class="og-fine" data-k="qsum" style="margin:0 0 6px">Loading the USGS catalogue…</p>
    <div class="og-qlist" data-k="qlist"></div>
  </div>
  <div class="og-panel og-layers" data-k="layers" aria-label="Layers"></div>
</aside>
<div class="og-hint">Drag to rotate · scroll to zoom · click a beacon or a quake</div>
<div class="og-controls" role="toolbar" aria-label="Globe controls">
  <button type="button" data-a="odin">Odin axis</button>
  <button type="button" data-a="thor">Thor axis</button>
  <button type="button" data-a="junction">Junction</button>
  <button type="button" data-a="replay">▶ Replay 7 days</button>
  <button type="button" data-a="spin" class="on" aria-pressed="true">⟲ Spin</button>
  <button type="button" data-a="full" aria-label="Fullscreen">⛶</button>
  <button type="button" data-a="open" hidden aria-label="Open the full globe"><span class="og-long">Open full globe </span>↗</button>
</div>
<div class="og-replay og-panel" data-k="replay" hidden></div>
<div class="og-card og-panel" data-k="card" hidden role="dialog" aria-live="polite"></div>
<div class="og-gate" data-k="gate" hidden><button type="button">Explore the globe</button></div>
<footer class="og-foot"><span>Odin is a research model scored in public — not an official earthquake or tsunami warning. For alerts use USGS and local authorities.</span><span>Quakes: <a href="https://earthquake.usgs.gov/earthquakes/map/" target="_blank" rel="noopener">USGS</a> · Earth: NASA Blue Marble &amp; Black Marble · Model: Jason Bell · Build: Echo</span></footer>
<div class="og-loading" data-k="loading"><div class="og-loader"><div class="og-ring"></div><span>ACQUIRING ORBIT</span></div></div>
`;

const LAYERS = [
  ['odin', 'Odin corridor', C.odin],
  ['thor', 'Thor corridor', C.thor],
  ['junction', 'Junction', C.junction],
  ['zones', 'Watch zones', C.amber],
  ['quakes', 'Earthquakes', '#ff7438'],
  ['wind', 'Solar wind', '#ffd98a'],
  ['aurora', 'Aurora (Kp)', '#4dffa0'],
  ['daynight', 'Day / night', '#9fd8ff'],
];

class OdinGlobe {
  constructor(root, opts = {}) {
    this.root = root;
    this.mode = opts.mode || 'full';
    this.dataBase = opts.dataBase || new URL('../', ASSET_BASE).href;
    this.siteBase = opts.siteBase || this.dataBase;
    this.onOpenFull = opts.onOpenFull || null;
    this.onRequestFullscreen = opts.onRequestFullscreen || null;
    this.allowFetch = opts.allowFetch !== false;
    const q = new URLSearchParams(location.search);
    const coarse = matchMedia('(pointer: coarse)').matches;
    const small = Math.min(screen.width || innerWidth, screen.height || innerHeight) < 700;
    this.hq = q.get('fx') === 'high' ? true : q.get('fx') === 'low' ? false : !(coarse || small);
    this.reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.layers = { odin: true, thor: true, junction: true, zones: true, quakes: true, wind: true, aurora: true, daynight: true };
    this.snapshot = null;
    this.dayQuakes = [];
    this.weekQuakes = null;
    this.quakeWindow = 'day';
    this.quakeSource = '';
    this.quakeGenerated = null;
    this.selected = null;
    this.replay = null;
    this.paused = false;
    this.gateOpen = this.mode === 'full';
    this.spin = !this.reduced;
    this.lastInteract = 0;
    this.clock = new THREE.Clock();
    this.tmp = new THREE.Vector3();
    this.tmp2 = new THREE.Vector3();
    this.build();
  }

  // ---------- setup ----------
  build() {
    const q = new URLSearchParams(location.search);
    if (!document.getElementById('og-style')) {
      const st = document.createElement('style');
      st.id = 'og-style';
      st.textContent = CSS;
      document.head.appendChild(st);
    }
    this.root.classList.add('og-root', `og-mode-${this.mode}`);
    this.root.innerHTML = TEMPLATE;
    this.$ = (k) => this.root.querySelector(`[data-k="${k}"]`);
    this.canvas = this.root.querySelector('.og-canvas');
    this.labelLayer = this.root.querySelector('.og-labels');
    if (this.mode !== 'full') {
      this.root.querySelector('[data-a="open"]').hidden = false;
      this.root.querySelector('[data-a="replay"]').hidden = true;
      this.root.querySelector('[data-a="odin"]').hidden = this.mode === 'embed';
      this.root.querySelector('[data-a="thor"]').hidden = this.mode === 'embed';
      this.root.querySelector('[data-a="junction"]').hidden = true;
    }
    try {
      this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, antialias: !this.hq, alpha: false, powerPreference: 'high-performance' });
    } catch (e) {
      this.fail('This browser could not start WebGL, so the 3D globe cannot be drawn here.');
      return;
    }
    const r = this.renderer;
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, this.hq ? 2 : 1.6));
    r.outputColorSpace = THREE.SRGBColorSpace;
    r.toneMapping = THREE.NeutralToneMapping;
    r.toneMappingExposure = 1.08;
    r.setClearColor(0x010309, 1);
    this.canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.fail('The graphics context was lost. Reload the page to restore the globe.'); });

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.01, 400);
    this.camera.position.copy(geoToVec3(26, -160, 9.5));
    this.camera.lookAt(0, 0, 0);

    const ctl = (this.controls = new OrbitControls(this.camera, this.canvas));
    ctl.enablePan = false;
    ctl.enableDamping = true;
    ctl.dampingFactor = 0.07;
    ctl.rotateSpeed = 0.45;
    ctl.zoomSpeed = 0.75;
    ctl.minDistance = 1.18;
    ctl.maxDistance = 14;
    ctl.autoRotate = false;
    ctl.autoRotateSpeed = 0.5;
    ctl.addEventListener('start', () => { this.lastInteract = performance.now(); this.fly = null; ctl.autoRotate = false; });
    ctl.addEventListener('end', () => { this.lastInteract = performance.now(); });
    this.setGate(this.gateOpen);

    if (this.hq) {
      const samples = q.has('msaa') ? Number(q.get('msaa')) : 0;
      const rt = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, samples });
      this.composer = new EffectComposer(r, rt);
      this.composer.addPass(new RenderPass(this.scene, this.camera));
      if (q.get('bloom') !== '0') {
        this.bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.6, 0.4, 0.9);
        this.composer.addPass(this.bloom);
      }
      this.composer.addPass(new OutputPass());
      if (!samples) this.composer.addPass(new FXAAPass());
    }

    this.sunDir = new THREE.Vector3(1, 0, 0);
    this.buildEarth();
    this.buildStars();
    this.buildWind();
    this.buildQuakes();
    this.buildBeacons();
    this.buildLabels();
    this.buildHud();
    this.bindInput();

    this.resize();
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(this.root);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.clock.getDelta(); });
    window.addEventListener('message', (ev) => {
      if (ev.source === window.parent && ev.data && typeof ev.data.odinVisible === 'boolean') this.paused = !ev.data.odinVisible;
    });
    this.loop = this.loop.bind(this);
    requestAnimationFrame(this.loop);
  }

  fail(msg) {
    const d = document.createElement('div');
    d.className = 'og-fail';
    d.innerHTML = `<div><p>${esc(msg)}</p><p>The Odin corridors are shown in the diagram below. Live readings stay on the <a href="${esc(this.siteBase)}" style="color:#57d7ff">OdinThor site</a>.</p><img alt="The Odin and Thor axes" src="${esc(new URL('assets/axes-diagram.png', this.siteBase).href)}"></div>`;
    this.root.appendChild(d);
    const l = this.$('loading');
    if (l) l.classList.add('done');
  }

  texture(name, srgb = true) {
    return new Promise((resolve) => {
      const loader = new THREE.TextureLoader();
      loader.setCrossOrigin('anonymous');
      loader.load(
        ASSET_BASE + 'tex/' + name,
        (t) => {
          t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
          t.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
          t.minFilter = THREE.LinearMipmapLinearFilter;
          resolve(t);
        },
        undefined,
        () => resolve(null),
      );
    });
  }

  buildEarth() {
    const blank = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
    blank.needsUpdate = true;
    const magPole = geoToVec3(GEOMAG_NORTH.lat, GEOMAG_NORTH.lon, 1);
    this.earthU = {
      dayMap: { value: blank }, nightMap: { value: blank }, waterMap: { value: blank }, bumpMap: { value: blank },
      bumpScale: { value: 0 }, sunDir: { value: this.sunDir }, time: { value: 0 }, dayNight: { value: 1 },
      odinOn: { value: 1 }, thorOn: { value: 1 }, auroraOn: { value: 1 }, kp: { value: 2 }, windGain: { value: 0.3 }, flowSpeed: { value: 0.08 },
      odinColor: { value: new THREE.Color(C.odin) }, thorColor: { value: new THREE.Color(C.thor) }, magPole: { value: magPole },
      odinFocus: { value: 0 }, thorFocus: { value: 0 },
    };
    const mat = new THREE.ShaderMaterial({ uniforms: this.earthU, vertexShader: S.earthVertex, fragmentShader: S.earthFragment });
    const seg = this.hq ? 256 : 160;
    this.earth = new THREE.Mesh(new THREE.SphereGeometry(1, seg, seg / 2), mat);
    this.earth.rotation.y = -Math.PI / 2;
    this.scene.add(this.earth);

    this.haloU = { sunDir: { value: this.sunDir }, dayNight: { value: 1 }, strength: { value: 1 } };
    const halo = new THREE.Mesh(
      new THREE.SphereGeometry(1.2, 96, 48),
      new THREE.ShaderMaterial({ uniforms: this.haloU, vertexShader: S.haloVertex, fragmentShader: S.haloFragment, side: THREE.BackSide, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }),
    );
    this.scene.add(halo);

    const res = this.hq ? '4k' : '2k';
    const loads = [
      this.texture(`earth-day-${res}.jpg`).then((t) => t && (this.earthU.dayMap.value = t)),
      this.texture(`earth-night-${res}.jpg`).then((t) => t && (this.earthU.nightMap.value = t)),
      this.texture('earth-water-2k.jpg', false).then((t) => t && (this.earthU.waterMap.value = t)),
    ];
    if (this.hq) loads.push(this.texture('earth-topo-2k.jpg', false).then((t) => { if (t) { this.earthU.bumpMap.value = t; this.earthU.bumpScale.value = 0.9; } }));
    Promise.all(loads).then(() => this.ready());
  }

  buildStars() {
    const n = this.hq ? 9000 : 5000;
    const pos = new Float32Array(n * 3), size = new Float32Array(n), col = new Float32Array(n * 3);
    const v = new THREE.Vector3(), c = new THREE.Color();
    for (let i = 0; i < n; i++) {
      v.set(Math.random() * 2 - 1, Math.random() * 2 - 1, Math.random() * 2 - 1);
      if (v.lengthSq() < 1e-4) v.set(1, 0, 0);
      v.normalize().multiplyScalar(160);
      pos.set([v.x, v.y, v.z], i * 3);
      const m = Math.pow(Math.random(), 7);
      size[i] = 0.8 + m * 2.6;
      const temp = Math.random();
      c.setRGB(temp < 0.15 ? 1.0 : 0.78 + temp * 0.2, 0.84 + temp * 0.1, temp > 0.8 ? 1.0 : 0.9);
      const b = 0.25 + m * 1.6;
      col.set([c.r * b, c.g * b, c.b * b], i * 3);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
    g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
    this.starU = { pixelRatio: { value: 1 }, time: { value: 0 } };
    const stars = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: this.starU, vertexShader: S.starVertex, fragmentShader: S.starFragment, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }));
    stars.frustumCulled = false;
    this.scene.add(stars);
  }

  buildWind() {
    const n = this.hq ? 2800 : 1300;
    const span = 9;
    const phase = new Float32Array(n), rr = new Float32Array(n), ang = new Float32Array(n), size = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      phase[i] = Math.random() * span * 2;
      rr[i] = 4.6 * Math.sqrt(Math.random());
      ang[i] = Math.random() * Math.PI * 2;
      size[i] = 0.6 + Math.random() * 1.4;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    g.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1));
    g.setAttribute('aR', new THREE.BufferAttribute(rr, 1));
    g.setAttribute('aAng', new THREE.BufferAttribute(ang, 1));
    g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
    this.windU = {
      time: { value: 0 }, speed: { value: 1.2 }, span: { value: span }, standoff: { value: 1.55 }, pixelRatio: { value: 1 },
      uDir: { value: new THREE.Vector3(1, 0, 0) }, uU: { value: new THREE.Vector3(0, 1, 0) }, uV: { value: new THREE.Vector3(0, 0, 1) },
      opacity: { value: 0.5 }, colA: { value: new THREE.Color('#ffd98a') }, colB: { value: new THREE.Color('#ffffff') },
    };
    this.wind = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: this.windU, vertexShader: S.windVertex, fragmentShader: S.windFragment, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }));
    this.wind.frustumCulled = false;
    this.scene.add(this.wind);
  }

  buildQuakes() {
    this.quakeU = { pixelRatio: { value: 1 }, camDist: { value: 3 }, time: { value: 0 } };
    this.quakeMat = new THREE.ShaderMaterial({ uniforms: this.quakeU, vertexShader: S.quakeVertex, fragmentShader: S.quakeFragment, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false });
    this.quakePts = new THREE.Points(new THREE.BufferGeometry(), this.quakeMat);
    this.quakePts.frustumCulled = false;
    this.scene.add(this.quakePts);
    this.ringGeo = new THREE.PlaneGeometry(2, 2);
    this.quakeRings = new THREE.Group();
    this.scene.add(this.quakeRings);
    this.shown = [];
  }

  makeRing(lat, lon, radiusDeg, color, opts = {}) {
    const u = {
      time: { value: 0 }, period: { value: opts.period || 2.4 }, count: { value: opts.count || 3 }, seed: { value: opts.seed ?? Math.random() },
      width: { value: opts.width || 0.05 }, strength: { value: opts.strength || 1.4 }, color: { value: new THREE.Color(color) },
    };
    const m = new THREE.Mesh(this.ringGeo, new THREE.ShaderMaterial({ uniforms: u, vertexShader: S.ringVertex, fragmentShader: S.ringFragment, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
    const p = geoToVec3(lat, lon, 1.0025);
    m.position.copy(p);
    m.lookAt(p.clone().multiplyScalar(2));
    m.scale.setScalar(Math.sin(radiusDeg * DEG));
    m.userData.u = u;
    return m;
  }

  buildBeacons() {
    this.beaconGroup = new THREE.Group();
    this.junctionGroup = new THREE.Group();
    this.scene.add(this.beaconGroup, this.junctionGroup);
    this.beamGeo = new THREE.CylinderGeometry(0.0032, 0.011, 1, 20, 1, true).translate(0, 0.5, 0);
    this.glowTex = glowTexture();
    this.zoneObjs = new Map();
    // Junction: pinned at the Antarctic magnetic point.
    const j = AXES.junction;
    const jc = new THREE.Color(C.junction);
    const beam = new THREE.Mesh(this.beamGeo, this.beamMaterial(jc, 1.6, 2.0));
    beam.scale.set(1.5, 0.26, 1.5);
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.glowTex, color: jc, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    glow.scale.setScalar(0.085);
    const g = new THREE.Group();
    g.add(beam, glow);
    const r1 = new THREE.Mesh(new THREE.RingGeometry(0.03, 0.034, 96).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: jc, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
    const r2 = new THREE.Mesh(new THREE.RingGeometry(0.05, 0.052, 96).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: new THREE.Color(C.thor), blending: THREE.AdditiveBlending, transparent: true, opacity: 0.6, depthWrite: false, side: THREE.DoubleSide }));
    g.add(r1, r2);
    this.placeOnSurface(g, j.lat, j.lon, 1.001);
    this.junctionGroup.add(g);
    this.junctionRing = this.makeRing(j.lat, j.lon, 5.5, C.thor, { period: 3.6, count: 3, width: 0.04, strength: 1.2 });
    this.junctionGroup.add(this.junctionRing);
  }

  beamMaterial(color, strength, rate) {
    return new THREE.ShaderMaterial({
      uniforms: { color: { value: color.clone() }, strength: { value: strength }, time: { value: 0 }, pulseRate: { value: rate } },
      vertexShader: S.beamVertex, fragmentShader: S.beamFragment, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, side: THREE.DoubleSide,
    });
  }

  placeOnSurface(obj, lat, lon, r) {
    const n = geoToVec3(lat, lon, 1);
    obj.position.copy(n).multiplyScalar(r);
    obj.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), n);
  }

  syncZones() {
    const zones = (this.snapshot && this.snapshot.zones) || [];
    const keep = new Set();
    for (const z of zones) {
      keep.add(z.name);
      let o = this.zoneObjs.get(z.name);
      if (!o) {
        const col = satColor(z.sat);
        const g = new THREE.Group();
        const beam = new THREE.Mesh(this.beamGeo, this.beamMaterial(col, 1.4, 3.0));
        const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.glowTex, color: col, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
        glow.scale.setScalar(0.06);
        const track = new THREE.Mesh(new THREE.RingGeometry(0.019, 0.0215, 72).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.18, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
        const arc = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ color: col, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
        g.add(beam, glow, track, arc);
        this.placeOnSurface(g, z.lat, z.lon, 1.0015);
        const ring = this.makeRing(z.lat, z.lon, 3.2, col, { period: 3.2, count: 2, width: 0.07, strength: 0.9 });
        this.beaconGroup.add(g, ring);
        o = { g, beam, glow, arc, ring, label: null };
        this.zoneObjs.set(z.name, o);
      }
      const col = satColor(z.sat);
      const frac = z.sat === null ? 0 : clamp(z.sat / MODEL.releaseSaturation, 0, 1);
      o.beam.material.uniforms.color.value.copy(col);
      o.beam.material.uniforms.pulseRate.value = z.sat !== null && z.sat >= MODEL.releaseSaturation ? 9 : 3;
      o.beam.scale.set(1, z.sat === null ? 0.03 : 0.04 + 0.30 * clamp(z.sat, 0, 1), 1);
      o.glow.material.color.copy(col);
      o.arc.geometry.dispose();
      o.arc.geometry = new THREE.RingGeometry(0.019, 0.0228, 72, 1, Math.PI / 2, Math.max(0.0001, Math.PI * 2 * frac)).rotateX(-Math.PI / 2);
      o.arc.material.color.copy(col);
      o.ring.userData.u.color.value.copy(col);
      o.ring.userData.u.period.value = z.sat !== null && z.sat >= MODEL.releaseSaturation ? 1.1 : 3.2;
      o.zone = z;
    }
    for (const [name, o] of this.zoneObjs) {
      if (!keep.has(name)) {
        this.beaconGroup.remove(o.g, o.ring);
        this.zoneObjs.delete(name);
      }
    }
    this.syncZoneLabels();
  }

  // ---------- labels ----------
  buildLabels() {
    this.labels = [];
    const axisLabel = (text, sub, lat, lon, kind) => this.addLabel({ kind: 'axis ' + kind, html: `<span class="og-lt" style="color:${kind === 'odin' ? C.odin : C.thor}">${text}</span><span class="og-ls">${sub}</span>`, pos: geoToVec3(lat, lon, 1.012), pick: { type: 'axis', axis: kind } });
    axisLabel('ODIN AXIS −120.5°', 'Direct ±1.2° · Grid ±10°', 9, AXES.odin.meridian, 'odin');
    axisLabel('ODIN ANTIPODE +59.5°', 'counts the same way', 9, AXES.odin.antipode, 'odin');
    axisLabel('THOR AXIS +29.5°', 'pinned 2026-12-04', -9, AXES.thor.meridian, 'thor');
    axisLabel('THOR ANTIPODE −150.5°', 'Direct ±1.2° · Grid ±10°', -9, AXES.thor.antipode, 'thor');
    const j = AXES.junction;
    this.addLabel({ kind: 'junction', html: `<span class="og-lt">ODIN–THOR JUNCTION</span><span class="og-ls">78.0°S 110.0°E · magnetic point</span>`, pos: geoToVec3(j.lat, j.lon, 1.29), pick: { type: 'junction' } });
    this.sunLabel = this.addLabel({ kind: 'sun', html: `<span class="og-lt">☀ SUN OVERHEAD</span>`, pos: new THREE.Vector3() });
  }

  addLabel(spec) {
    const el = document.createElement('div');
    el.className = 'og-label ' + spec.kind;
    el.innerHTML = spec.html;
    this.labelLayer.appendChild(el);
    const l = { el, pos: spec.pos, kind: spec.kind, pick: spec.pick || null, alt: spec.alt || 0, visible: true };
    this.labels.push(l);
    return l;
  }

  syncZoneLabels() {
    for (const [, o] of this.zoneObjs) {
      const z = o.zone;
      const html = `<span class="og-lt">${esc(z.name.toUpperCase())}</span><span class="og-ls">sat ${fmt(z.sat, 2)} · ${esc(z.status)}</span>`;
      const top = 1.0015 + (z.sat === null ? 0.03 : 0.04 + 0.30 * clamp(z.sat, 0, 1));
      if (!o.label) o.label = this.addLabel({ kind: 'zone', html, pos: geoToVec3(z.lat, z.lon, top), pick: { type: 'zone', name: z.name } });
      else { o.label.el.innerHTML = html; geoToVec3(z.lat, z.lon, top, o.label.pos); }
      o.label.el.style.setProperty('--c', '#' + satColor(z.sat).getHexString());
    }
  }

  layerVisibleFor(kind) {
    if (kind.startsWith('axis odin')) return this.layers.odin;
    if (kind.startsWith('axis thor')) return this.layers.thor;
    if (kind === 'junction') return this.layers.junction;
    if (kind === 'zone') return this.layers.zones;
    if (kind === 'sun') return this.layers.daynight && this.mode === 'full';
    return true;
  }

  updateLabels() {
    const w = this.width, h = this.height;
    const cam = this.camera.position;
    const camLen = cam.length();
    const horizon = 1 / camLen;
    const v = this.tmp;
    for (const l of this.labels) {
      if (!this.layerVisibleFor(l.kind)) { if (l.visible) { l.el.style.opacity = '0'; l.visible = false; } continue; }
      const p = l.pos;
      const plen = p.length();
      const cosA = (p.x * cam.x + p.y * cam.y + p.z * cam.z) / (plen * camLen);
      const lim = Math.min(horizon * (1 / plen), 0.999);
      let o = clamp((cosA - lim) / 0.12, 0, 1);
      if (o <= 0.01) { if (l.visible) { l.el.style.opacity = '0'; l.visible = false; } continue; }
      v.copy(p).project(this.camera);
      if (v.z > 1) { l.el.style.opacity = '0'; l.visible = false; continue; }
      const x = (v.x * 0.5 + 0.5) * w, y = (-v.y * 0.5 + 0.5) * h;
      const shift = l.kind === 'zone' ? ' translate(52%,-70%)' : l.kind.startsWith('axis') ? ' translate(calc(50% + 10px),0)' : '';
      l.el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-50%)` + shift;
      l.el.style.opacity = String(o);
      l.visible = true;
      l.sx = x; l.sy = y;
    }
  }

  // ---------- HUD ----------
  buildHud() {
    const layersEl = this.$('layers');
    if (this.mode === 'widget') {
      layersEl.classList.remove('og-panel');
      this.root.appendChild(layersEl);
    }
    layersEl.innerHTML = LAYERS.map(([k, label, col]) => `<button type="button" data-l="${k}" class="on" aria-pressed="true" style="--c:${col}"><i style="background:${col};color:${col}"></i>${label}</button>`).join('');
    if (this.mode === 'full' || this.mode === 'widget') {
      layersEl.style.display = '';
    }
    layersEl.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-l]');
      if (!b) return;
      const k = b.dataset.l;
      this.layers[k] = !this.layers[k];
      b.classList.toggle('on', this.layers[k]);
      b.setAttribute('aria-pressed', String(this.layers[k]));
      this.applyLayers();
    });
    this.root.querySelector('.og-controls').addEventListener('click', (e) => {
      const b = e.target.closest('button[data-a]');
      if (!b) return;
      const a = b.dataset.a;
      if (a === 'odin') { this.select({ type: 'axis', axis: 'odin' }, true); }
      else if (a === 'thor') { this.select({ type: 'axis', axis: 'thor' }, true); }
      else if (a === 'junction') { this.select({ type: 'junction' }, true); }
      else if (a === 'spin') {
        this.spin = !this.spin;
        b.classList.toggle('on', this.spin);
        b.setAttribute('aria-pressed', String(this.spin));
        if (!this.spin) this.controls.autoRotate = false;
      } else if (a === 'replay') { this.replay ? this.stopReplay() : this.startReplay(); }
      else if (a === 'full') { this.toggleFullscreen(); }
      else if (a === 'open') {
        const url = new URL('globe/', this.siteBase).href;
        if (this.onOpenFull) this.onOpenFull(url);
        else window.open(url, '_top');
      }
    });
    this.root.querySelector('.og-seg').addEventListener('click', (e) => {
      const b = e.target.closest('button[data-q]');
      if (!b) return;
      this.setQuakeWindow(b.dataset.q);
    });
    this.$('handle').addEventListener('click', () => this.root.querySelector('.og-rail').classList.toggle('open'));
    this.$('gate').querySelector('button').addEventListener('click', () => this.setGate(true));
    this.$('zones').addEventListener('click', (e) => {
      const b = e.target.closest('[data-zone]');
      if (b) this.select({ type: 'zone', name: b.dataset.zone }, true);
    });
    this.$('zstrip').addEventListener('click', (e) => {
      const b = e.target.closest('[data-zone]');
      if (b) { if (!this.gateOpen && this.mode === 'embed') this.setGate(true); this.select({ type: 'zone', name: b.dataset.zone }, true); }
    });
    this.$('qlist').addEventListener('click', (e) => {
      const b = e.target.closest('[data-q]');
      if (b) this.select({ type: 'quake', id: b.dataset.q }, true);
    });
    this.$('card').addEventListener('click', (e) => { if (e.target.closest('.og-x')) this.select(null); });
  }

  setGate(open) {
    this.gateOpen = open;
    const needsGate = this.mode === 'embed';
    this.controls.enabled = open || !needsGate;
    this.controls.enableZoom = open || !needsGate;
    this.canvas.style.touchAction = this.controls.enabled ? 'none' : 'pan-y';
    this.root.style.touchAction = this.controls.enabled ? 'none' : 'pan-y';
    const g = this.$('gate');
    if (g) g.hidden = !needsGate || open;
  }

  applyLayers() {
    const L = this.layers;
    this.earthU.odinOn.value = L.odin ? 1 : 0;
    this.earthU.thorOn.value = L.thor ? 1 : 0;
    this.earthU.auroraOn.value = L.aurora ? 1 : 0;
    this.earthU.dayNight.value = L.daynight ? 1 : 0;
    this.haloU.dayNight.value = L.daynight ? 1 : 0;
    this.junctionGroup.visible = L.junction;
    this.beaconGroup.visible = L.zones;
    this.quakePts.visible = L.quakes;
    this.quakeRings.visible = L.quakes;
    this.wind.visible = L.wind && !this.reduced;
  }

  renderSun() {
    const s = this.snapshot;
    if (!s) return;
    const sun = s.sun;
    const set = (k, html) => { const el = this.$(k); if (el) el.innerHTML = html; };
    set('flare', sun.flare ? `<span style="color:${flareTone(sun.flare)}">${esc(sun.flare)}</span>` : '—');
    set('peak', sun.peak ? `<span style="color:${flareTone(sun.peak)}">${esc(sun.peak)}</span>` : '—');
    set('kp', sun.kp === null ? '—' : `${fmt(sun.kp, 1)}<small>/9</small>`);
    set('density', sun.density === null ? '—' : `${fmt(sun.density, 1)}<small>p/cm³</small>`);
    set('speed', sun.speed === null ? '—' : `${fmt(sun.speed, 0)}<small>km/s</small>`);
    const sc = s.score;
    set('score2', sc.hits === null ? '—' : `${sc.hits}<small>/${sc.total}</small>`);
    if (sun.density !== null) {
      const max = Math.max(20, sun.density * 1.15);
      const bar = this.$('dbar');
      bar.querySelector('i').style.cssText = `width:${clamp((sun.density / max) * 100, 1, 100)}%;background:${sun.density >= MODEL.chargingDensity ? 'linear-gradient(90deg,#ffb454,#ff4f4a)' : 'linear-gradient(90deg,#1d5b8f,#57d7ff)'}`;
      bar.querySelector('u').style.left = `${(MODEL.chargingDensity / max) * 100}%`;
      set('dline', sun.density >= MODEL.chargingDensity ? `${fmt(sun.density, 1)} ≥ 10 · charging` : `${fmt(sun.density, 1)} < 10 · ground dissipates`);
    }
    if (sun.polar !== null) {
      const p = clamp(sun.polar, 0, 1);
      const sb = this.$('sbar').querySelectorAll('i');
      sb[0].style.width = `${p * 100}%`;
      sb[1].style.width = `${(1 - p) * 100}%`;
      set('split', `poles ${Math.round(p * 100)}% · ground ${Math.round((1 - p) * 100)}%`);
    }
  }

  renderZones() {
    const s = this.snapshot;
    if (!s) return;
    const rows = s.zones.slice().sort((a, b) => (b.sat ?? -1) - (a.sat ?? -1));
    this.$('zones').innerHTML = rows.map((z) => {
      const col = '#' + satColor(z.sat).getHexString();
      const rel = z.sat !== null && z.sat >= MODEL.releaseSaturation;
      const chip = rel ? '<span class="og-chip hot">RELEASE</span>' : z.status && z.status !== 'dissipating' ? `<span class="og-chip charge">${esc(z.status)}</span>` : `<span class="og-chip">${esc(z.status)}</span>`;
      const g = geometricVerdict(z.lon, AXES.odin.meridian);
      const sel = this.selected && this.selected.type === 'zone' && this.selected.name === z.name ? ' sel' : '';
      return `<button type="button" class="og-zrow${sel}" data-zone="${esc(z.name)}">
        <div class="og-zhead"><span class="og-zname">${esc(z.name)}</span><span class="og-zval">${fmt(z.sat, 3)}</span></div>
        <div class="og-bar"><i style="width:${z.sat === null ? 0 : clamp(z.sat, 0, 1) * 100}%;background:linear-gradient(90deg,${col}55,${col})"></i><u style="left:80%"></u>${z.sat24 !== null ? `<i style="left:${clamp(z.sat24, 0, 1) * 100}%;width:2px;background:#ffffff88"></i>` : ''}</div>
        <div class="og-zmeta"><span>${chip}</span><span>24 h max ${fmt(z.sat24, 3)} · Odin ${g.code} ${g.deviation.toFixed(1)}°</span></div>
      </button>`;
    }).join('');
    this.$('zstrip').innerHTML = rows.map((z) => {
      const col = '#' + satColor(z.sat).getHexString();
      return `<button type="button" data-zone="${esc(z.name)}"><i style="background:${col};box-shadow:0 0 8px ${col}"></i>${esc(z.name)} <b style="color:${col}">${fmt(z.sat, 2)}</b></button>`;
    }).join('');
    const sc = s.score;
    this.$('score').innerHTML = sc.hits === null ? '—' : `${sc.hits} <small>of</small> ${sc.total} <small>· ${sc.total ? Math.round((sc.hits / sc.total) * 100) : 0}%</small>`;
  }

  renderLive() {
    const s = this.snapshot;
    const el = this.$('live');
    const box = el.parentElement;
    box.classList.remove('stale', 'down');
    if (!s || !s.updated) {
      el.textContent = this.snapError ? 'Public snapshot unreachable — retrying' : 'Connecting to the public snapshot…';
      if (this.snapError) box.classList.add('down');
      return;
    }
    const age = Date.now() - s.updated;
    if (age > 20 * 60000) box.classList.add('stale');
    el.textContent = `LIVE · model ${hhmm(s.updated)} · ${ago(age)}`;
  }

  currentQuakes() {
    if (this.replay) return this.weekQuakes || [];
    if (this.quakeWindow === 'week' && this.weekQuakes) return this.weekQuakes;
    return this.dayQuakes;
  }

  renderQuakeList() {
    const list = this.currentQuakes();
    const now = this.simNow();
    const m5 = list.filter((q) => q.mag >= 5).length;
    const win = this.replay || this.quakeWindow === 'week' ? '7 days, M4.5+' : '24 h, M2.5+';
    const src = this.quakeSource ? ` · ${this.quakeSource}` : '';
    this.$('qsum').textContent = list.length ? `${list.length} events (${win}) · ${m5} at M5+${src}` : (this.quakeError ? 'USGS catalogue unreachable — showing the snapshot list if any.' : 'Loading the USGS catalogue…');
    const top = list.filter((q) => q.time <= now).slice().sort((a, b) => (b.mag - a.mag) || (b.time - a.time)).slice(0, 40);
    this.$('qlist').innerHTML = top.map((q) => {
      const col = '#' + magColor(q.mag).getHexString();
      const sel = this.selected && this.selected.type === 'quake' && this.selected.id === q.id ? ' sel' : '';
      return `<button type="button" class="og-qrow${sel}" data-q="${esc(q.id)}"><span class="og-mag" style="background:${col}">M${q.mag.toFixed(1)}</span><span class="og-qtext">${esc(q.place)}<small>${ago(now - q.time)} · ${hhmm(q.time)}</small></span></button>`;
    }).join('');
  }

  // ---------- data ----------
  applySnapshot(raw, fromTool = false) {
    const s = normSnapshot(raw);
    if (!s) return;
    this.snapshot = s;
    this.snapError = false;
    const sun = s.sun;
    this.earthU.kp.value = sun.kp ?? 2;
    const dens = sun.density ?? 3;
    const gain = clamp(dens / MODEL.chargingDensity, 0.08, 1.6);
    this.earthU.windGain.value = dens >= MODEL.chargingDensity ? gain : gain * 0.55;
    this.earthU.flowSpeed.value = 0.05 + clamp(((sun.speed ?? 400) - 250) / 600, 0, 1) * 0.12;
    this.windU.speed.value = 0.7 + clamp(((sun.speed ?? 400) - 250) / 550, 0, 1.4) * 1.4;
    this.windU.opacity.value = 0.45 + clamp(dens / MODEL.chargingDensity, 0, 1.6) * 0.6;
    const k = (sun.flare || 'B').charAt(0).toUpperCase();
    this.windU.colA.value.set(k === 'X' ? '#ff8f6b' : k === 'M' ? '#ffbe6b' : '#ffd98a');
    this.syncZones();
    this.renderSun();
    this.renderZones();
    this.renderLive();
    const fromFeed = this.quakeSource && this.quakeSource.startsWith('USGS (') || this.quakeSource === 'USGS live';
    if (!fromFeed) {
      const obs = fromTool && raw.observations ? quakesFromObservations(raw.observations) : [];
      const q = obs.length ? obs : quakesFromSnapshot(raw);
      if (q.length) { this.dayQuakes = q; this.quakeSource = obs.length ? 'USGS via OdinThor' : 'USGS via snapshot'; this.applyQuakes(); }
    }
    if (this.selected) this.renderCard();
  }

  async fetchJSON(url) {
    const r = await fetch(url, { cache: 'no-store', credentials: 'omit', mode: 'cors', signal: AbortSignal.timeout ? AbortSignal.timeout(12000) : undefined });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }

  async loadSnapshot() {
    if (!this.allowFetch) return;
    try {
      this.applySnapshot(await this.fetchJSON(new URL('snapshot.json', this.dataBase).href));
    } catch (e) {
      this.snapError = true;
      this.renderLive();
    }
  }

  async loadQuakes() {
    if (!this.allowFetch) return;
    for (const [url, label] of [[new URL('earthquakes.geojson', this.dataBase).href, 'USGS (cached 5 min)'], [USGS_DAY, 'USGS live']]) {
      try {
        const f = quakesFromFeed(await this.fetchJSON(url));
        if (!f) throw new Error('bad feed');
        this.dayQuakes = f.list;
        this.quakeGenerated = f.generated;
        this.quakeSource = label;
        this.quakeError = false;
        this.applyQuakes();
        return;
      } catch (e) { /* try the next source */ }
    }
    this.quakeError = true;
    this.renderQuakeList();
  }

  async loadWeek() {
    if (this.weekQuakes) return this.weekQuakes;
    try {
      const f = quakesFromFeed(await this.fetchJSON(USGS_WEEK));
      this.weekQuakes = f ? f.list : [];
    } catch (e) {
      this.weekQuakes = this.dayQuakes.filter((q) => q.mag >= 4.5);
    }
    return this.weekQuakes;
  }

  async setQuakeWindow(w) {
    this.quakeWindow = w;
    this.root.querySelectorAll('.og-seg button').forEach((b) => b.classList.toggle('on', b.dataset.q === w));
    if (w === 'week') await this.loadWeek();
    this.applyQuakes();
  }

  simNow() {
    return this.replay ? this.replay.t : Date.now();
  }

  applyQuakes() {
    const list = this.currentQuakes();
    this.shown = list;
    const n = list.length;
    const pos = new Float32Array(n * 3), mag = new Float32Array(n), age = new Float32Array(n), col = new Float32Array(n * 3), sel = new Float32Array(n);
    const v = new THREE.Vector3();
    list.forEach((q, i) => {
      geoToVec3(q.lat, q.lon, 1.006, v);
      pos.set([v.x, v.y, v.z], i * 3);
      mag[i] = q.mag;
      const c = magColor(q.mag);
      col.set([c.r * 1.6, c.g * 1.6, c.b * 1.6], i * 3);
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aMag', new THREE.BufferAttribute(mag, 1));
    g.setAttribute('aAge', new THREE.BufferAttribute(age, 1));
    g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
    g.setAttribute('aSel', new THREE.BufferAttribute(sel, 1));
    this.quakePts.geometry.dispose();
    this.quakePts.geometry = g;
    this.updateQuakeAges(true);
    this.renderQuakeList();
  }

  updateQuakeAges(rebuildRings = false) {
    const g = this.quakePts.geometry;
    const ageA = g.getAttribute('aAge');
    const selA = g.getAttribute('aSel');
    if (!ageA) return;
    const now = this.simNow();
    const list = this.shown;
    for (let i = 0; i < list.length; i++) {
      ageA.array[i] = (now - list[i].time) / 3600000;
      selA.array[i] = this.selected && this.selected.type === 'quake' && this.selected.id === list[i].id ? 1 : 0;
    }
    ageA.needsUpdate = true;
    selA.needsUpdate = true;
    const ringWindow = this.replay ? 10 : this.quakeWindow === 'week' ? 72 : 24;
    const want = list.filter((q) => q.mag >= (this.replay || this.quakeWindow === 'week' ? 5 : 4.5) && now >= q.time && (now - q.time) / 3600000 <= ringWindow).slice(0, 40);
    const key = want.map((q) => q.id).join('|');
    if (rebuildRings || key !== this.ringKey) {
      this.ringKey = key;
      for (const m of this.quakeRings.children) m.material.dispose();
      this.quakeRings.clear();
      for (const q of want) {
        const fresh = (now - q.time) / 3600000 < 3;
        const m = this.makeRing(q.lat, q.lon, 2.2 + (q.mag - 4.5) * 2.4, '#' + magColor(q.mag).getHexString(), { period: fresh ? 1.6 : 2.8, count: fresh ? 3 : 2, width: 0.05, strength: fresh ? 1.8 : 1.0 });
        this.quakeRings.add(m);
      }
    }
  }

  // ---------- replay ----------
  async startReplay() {
    const b = this.root.querySelector('[data-a="replay"]');
    b.textContent = '… loading week';
    await this.loadWeek();
    const end = Date.now();
    this.replay = { start: end - 7 * 86400000, end, t: end - 7 * 86400000, dur: 63000 };
    b.textContent = '■ Stop replay';
    b.classList.add('on');
    this.$('replay').hidden = false;
    this.applyQuakes();
  }

  stopReplay() {
    this.replay = null;
    const b = this.root.querySelector('[data-a="replay"]');
    b.textContent = '▶ Replay 7 days';
    b.classList.remove('on');
    this.$('replay').hidden = true;
    this.applyQuakes();
  }

  // ---------- selection ----------
  findQuake(id) {
    return this.currentQuakes().find((q) => q.id === id) || this.dayQuakes.find((q) => q.id === id) || null;
  }

  select(sel, fly = false) {
    this.selected = sel;
    this.earthU.odinFocus.value = sel && sel.type === 'axis' && sel.axis === 'odin' ? 1 : 0;
    this.earthU.thorFocus.value = sel && sel.type === 'axis' && sel.axis === 'thor' ? 1 : 0;
    this.renderCard();
    this.renderZones();
    this.renderQuakeList();
    this.updateQuakeAges();
    if (!sel || !fly) return;
    const fit = this.fitDistance();
    if (sel.type === 'zone') {
      const z = this.snapshot && this.snapshot.zones.find((x) => x.name === sel.name);
      if (z) this.flyTo(z.lat * 0.85, z.lon, fit * 0.72);
    } else if (sel.type === 'quake') {
      const q = this.findQuake(sel.id);
      if (q) this.flyTo(q.lat * 0.85, q.lon, fit * 0.72);
    } else if (sel.type === 'junction') {
      this.flyTo(-56, AXES.junction.lon, fit * 0.82);
    } else if (sel.type === 'axis') {
      this.flyTo(18, sel.axis === 'odin' ? AXES.odin.meridian : AXES.thor.meridian, this.fitDistance());
    }
  }

  renderCard() {
    const card = this.$('card');
    const sel = this.selected;
    if (!sel) { card.hidden = true; return; }
    let html = '';
    if (sel.type === 'zone') {
      const z = this.snapshot && this.snapshot.zones.find((x) => x.name === sel.name);
      if (!z) { card.hidden = true; return; }
      const go = geometricVerdict(z.lon, AXES.odin.meridian), gt = geometricVerdict(z.lon, AXES.thor.meridian);
      const near = this.dayQuakes.filter((q) => arcDeg(q.lat, q.lon, z.lat, z.lon) <= 9 && Date.now() - q.time <= 86400000);
      const big = near.reduce((m, q) => (q.mag > (m ? m.mag : -9) ? q : m), null);
      html = `<div class="og-kind">Odin watch zone · model output</div><h4>${esc(z.name)}</h4><dl>
        <dt>Saturation</dt><dd style="color:#${satColor(z.sat).getHexString()}">${fmt(z.sat, 3)} <span style="color:#7d8fa3">(release line 0.800)</span></dd>
        <dt>24 h max</dt><dd>${fmt(z.sat24, 3)}</dd>
        <dt>Status</dt><dd>${esc(z.status)}</dd>
        <dt>Odin verdict</dt><dd>${z.verdict ? esc(z.verdict) : '— (none issued)'}</dd>
        <dt>Odin geometry</dt><dd>${go.code} · ${go.deviation.toFixed(2)}° from −120.5°</dd>
        <dt>Thor geometry</dt><dd>${gt.code} · ${gt.deviation.toFixed(2)}° from +29.5°</dd>
        <dt>Location</dt><dd>${latlon(z.lat, z.lon)}</dd>
        <dt>USGS 24 h ≤1000 km</dt><dd>${near.length} event${near.length === 1 ? '' : 's'}${big ? ` · largest M${big.mag.toFixed(1)}` : ''}</dd></dl>`;
    } else if (sel.type === 'quake') {
      const q = this.findQuake(sel.id);
      if (!q) { card.hidden = true; return; }
      const zones = (this.snapshot && this.snapshot.zones) || [];
      let nz = null, nd = Infinity;
      for (const z of zones) { const d = arcDeg(q.lat, q.lon, z.lat, z.lon); if (d < nd) { nd = d; nz = z; } }
      html = `<div class="og-kind" style="color:#ff9a5c">USGS · observed earthquake</div><h4>M${q.mag.toFixed(1)} · ${esc(q.place)}</h4><dl>
        <dt>Time</dt><dd>${ymdhm(q.time)} · ${ago(Date.now() - q.time)}</dd>
        <dt>Depth</dt><dd>${q.depth === null ? '—' : q.depth.toFixed(1) + ' km'}</dd>
        <dt>Location</dt><dd>${latlon(q.lat, q.lon)}</dd>
        ${nz ? `<dt>Nearest zone</dt><dd>${esc(nz.name)} · ${Math.round(nd * 111.2).toLocaleString()} km</dd>` : ''}
        <dt>Odin geometry</dt><dd>${geometricVerdict(q.lon, AXES.odin.meridian).code} · ${geometricVerdict(q.lon, AXES.odin.meridian).deviation.toFixed(1)}°</dd></dl>
        ${q.url ? `<a href="${esc(q.url)}" target="_blank" rel="noopener noreferrer">USGS event page ↗</a>` : ''}`;
    } else if (sel.type === 'junction') {
      html = `<div class="og-kind" style="color:${C.thor}">Odin–Thor junction · model geometry</div><h4>Antarctic magnetic point</h4><dl>
        <dt>Pinned</dt><dd>78.0°S, 110.0°E · 2026-12-04</dd>
        <dt>Meaning</dt><dd style="font-family:inherit">Where the two axes meet: the mountain in Antarctica at the magnetic point.</dd>
        <dt>Thor</dt><dd>+29.5° · antipode −150.5°</dd>
        <dt>Odin</dt><dd>−120.5° · antipode +59.5°</dd></dl>`;
    } else if (sel.type === 'axis') {
      const odin = sel.axis === 'odin';
      const ax = odin ? AXES.odin : AXES.thor;
      const zones = (this.snapshot && this.snapshot.zones) || [];
      const inGrid = zones.filter((z) => geometricVerdict(z.lon, ax.meridian).code !== 'Ghost').map((z) => `${esc(z.name)} (${geometricVerdict(z.lon, ax.meridian).code})`);
      html = `<div class="og-kind" style="color:${odin ? C.odin : C.thor}">${odin ? 'Odin' : 'Thor'} axis · model geometry</div><h4>${odin ? 'Odin meridian −120.5°' : 'Thor meridian +29.5°'}</h4><dl>
        <dt>Antipode</dt><dd>${ax.antipode > 0 ? '+' : ''}${ax.antipode}°</dd>
        <dt>Direct</dt><dd>within 1.2° of the meridian</dd>
        <dt>Grid</dt><dd>within 10°</dd>
        <dt>Ghost</dt><dd>beyond 10°</dd>
        <dt>Zones on it</dt><dd>${inGrid.length ? inGrid.join(', ') : 'none of the five'}</dd></dl>
        <p class="og-fine">Pulses run north from the Antarctic junction; they brighten when solar-wind density crosses the charging line (10 p/cm³).</p>`;
    }
    card.innerHTML = `<button type="button" class="og-x" aria-label="Close">×</button>${html}`;
    card.hidden = false;
  }

  pick(x, y, touch) {
    const radius = touch ? 26 : 16;
    let best = null, bd = radius * radius;
    const cam = this.camera.position;
    const camLen = cam.length();
    const consider = (pos, item) => {
      if ((pos.x * cam.x + pos.y * cam.y + pos.z * cam.z) / (pos.length() * camLen) < 1 / camLen) return;
      const v = this.tmp2.copy(pos).project(this.camera);
      const sx = (v.x * 0.5 + 0.5) * this.width, sy = (-v.y * 0.5 + 0.5) * this.height;
      const d = (sx - x) ** 2 + (sy - y) ** 2;
      if (d < bd) { bd = d; best = item; }
    };
    if (this.layers.zones) for (const [, o] of this.zoneObjs) consider(geoToVec3(o.zone.lat, o.zone.lon, 1.01), { type: 'zone', name: o.zone.name });
    if (this.layers.junction) consider(geoToVec3(AXES.junction.lat, AXES.junction.lon, 1.01), { type: 'junction' });
    if (this.layers.quakes) {
      const now = this.simNow();
      for (const q of this.shown) if (q.time <= now) consider(geoToVec3(q.lat, q.lon, 1.006), { type: 'quake', id: q.id });
    }
    for (const l of this.labels) {
      if (!l.pick || !l.visible || l.sx === undefined) continue;
      const d = (l.sx - x) ** 2 + (l.sy - y) ** 2;
      if (d < bd) { bd = d; best = l.pick; }
    }
    this.select(best, false);
  }

  bindInput() {
    let down = null;
    this.canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
    this.canvas.addEventListener('pointerup', (e) => {
      if (!down) return;
      const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
      const dt = performance.now() - down.t;
      down = null;
      if (moved > 7 || dt > 600) return;
      if (this.mode === 'embed' && !this.gateOpen) { this.setGate(true); return; }
      const r = this.canvas.getBoundingClientRect();
      this.pick(e.clientX - r.left, e.clientY - r.top, e.pointerType === 'touch');
    });
    this.canvas.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') this.select(null);
      if (e.key === 'f' || e.key === 'F') this.toggleFullscreen();
    });
    document.addEventListener('fullscreenchange', () => setTimeout(() => this.resize(), 60));
  }

  toggleFullscreen() {
    if (this.onRequestFullscreen) { this.onRequestFullscreen(); return; }
    const el = this.mode === 'full' ? document.documentElement : this.root;
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else if (el.requestFullscreen) el.requestFullscreen().catch(() => { if (this.mode !== 'full') window.open(new URL('globe/', this.siteBase).href, '_top'); });
    else if (this.mode !== 'full') window.open(new URL('globe/', this.siteBase).href, '_top');
  }

  // ---------- camera ----------
  fitDistance() {
    const vf = this.camera.fov * DEG;
    const hf = 2 * Math.atan(Math.tan(vf / 2) * this.camera.aspect);
    const fill = this.mode === 'embed' ? 0.9 : this.mode === 'widget' ? 0.8 : this.width < 760 ? 0.86 : 0.74;
    const a = (Math.min(vf, hf) / 2) * fill;
    return clamp(1 / Math.sin(a), 1.6, 9);
  }

  flyTo(lat, lon, dist, ms = 1700) {
    const from = this.camera.position.clone();
    const to = geoToVec3(lat, lon, dist);
    this.fly = { a: from.clone().normalize(), b: to.clone().normalize(), la: from.length(), lb: dist, t0: performance.now(), ms: this.reduced ? 1 : ms };
    this.fly.q = new THREE.Quaternion().setFromUnitVectors(this.fly.a, this.fly.b);
    this.controls.autoRotate = false;
    this.lastInteract = performance.now();
  }

  ready() {
    if (this.isReady) return;
    this.isReady = true;
    this.applyLayers();
    const l = this.$('loading');
    setTimeout(() => l && l.classList.add('done'), 150);
    setTimeout(() => { if (l) l.style.display = 'none'; }, 1300);
    this.flyTo(16, AXES.odin.meridian + 4, this.fitDistance(), 3600);
    if (this.allowFetch) {
      this.loadSnapshot();
      this.loadQuakes();
      this.timers = [setInterval(() => this.loadSnapshot(), 60000), setInterval(() => this.loadQuakes(), 300000), setInterval(() => { this.renderLive(); if (!this.replay) { this.updateQuakeAges(); this.renderQuakeList(); } }, 20000)];
    }
  }

  resize() {
    const w = Math.max(1, this.root.clientWidth), h = Math.max(1, this.root.clientHeight);
    if (w === this.width && h === this.height) return;
    const wasFit = this.width ? Math.abs(this.camera.position.length() - this.fitDistance()) < 0.05 : false;
    this.width = w;
    this.height = h;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    const pr = this.renderer.getPixelRatio();
    if (this.mode === 'full') {
      const compact = w <= 760 || (h <= 520 && w <= 1000);
      const rail = this.root.querySelector('.og-rail');
      const L = this.$('layers');
      if (compact && L.parentElement !== rail) rail.appendChild(L);
      else if (!compact && L.parentElement !== this.root) this.root.appendChild(L);
    }
    if (this.composer) {
      this.composer.setPixelRatio(pr);
      this.composer.setSize(w, h);
    }
    this.starU.pixelRatio.value = pr;
    this.windU.pixelRatio.value = pr;
    this.quakeU.pixelRatio.value = pr;
    if (wasFit && !this.fly) this.camera.position.setLength(this.fitDistance());
  }

  // ---------- frame ----------
  loop() {
    requestAnimationFrame(this.loop);
    if (this.paused || document.hidden) { this.clock.getDelta(); return; }
    const dt = Math.min(this.clock.getDelta(), 0.1);
    const t = this.clock.elapsedTime;
    const now = performance.now();

    if (this.replay) {
      const r = this.replay;
      r.t += ((r.end - r.start) / r.dur) * dt * 1000;
      if (r.t >= r.end) r.t = r.start;
      this.$('replay').textContent = `REPLAY · ${ymdhm(r.t)} · quakes M4.5+ appear at their real times`;
      if (!this.lastAge || now - this.lastAge > 120) { this.lastAge = now; this.updateQuakeAges(); }
    }

    const sp = subsolarPoint(new Date(this.simNow()));
    geoToVec3(sp.lat, sp.lon, 1, this.sunDir);
    geoToVec3(sp.lat, sp.lon, 1.02, this.sunLabel.pos);
    const d = this.sunDir;
    this.windU.uDir.value.copy(d);
    const u = Math.abs(d.y) > 0.9 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 1, 0);
    this.windU.uU.value.crossVectors(d, u).normalize();
    this.windU.uV.value.crossVectors(d, this.windU.uU.value).normalize();

    if (this.fly) {
      const f = this.fly;
      const k = clamp((now - f.t0) / f.ms, 0, 1);
      const e = ease(k);
      const q = new THREE.Quaternion().slerpQuaternions(new THREE.Quaternion(), f.q, e);
      this.camera.position.copy(f.a).applyQuaternion(q).multiplyScalar(lerp(f.la, f.lb, e));
      this.camera.lookAt(0, 0, 0);
      if (k >= 1) { this.fly = null; this.lastInteract = now - 6000; }
    } else {
      const idle = now - this.lastInteract > 8000;
      this.controls.autoRotate = this.spin && idle && !this.reduced && (this.gateOpen || this.mode !== 'full');
      const dist = this.camera.position.length();
      this.controls.rotateSpeed = 0.45 * clamp((dist - 1) / 2, 0.12, 1);
      this.controls.autoRotateSpeed = 0.5 * clamp((dist - 1) / 2.2, 0.2, 1);
      this.controls.update(dt);
    }

    this.earthU.time.value = t;
    this.starU.time.value = t;
    this.windU.time.value = t;
    this.quakeU.time.value = t;
    this.quakeU.camDist.value = this.camera.position.length();
    for (const m of this.quakeRings.children) m.userData.u.time.value = t;
    for (const [, o] of this.zoneObjs) {
      o.ring.userData.u.time.value = t;
      o.beam.material.uniforms.time.value = t;
      const on = this.selected && this.selected.type === 'zone' && this.selected.name === o.zone.name;
      o.beam.material.uniforms.strength.value = on ? 2.6 : 1.4;
    }
    this.junctionRing.userData.u.time.value = t;
    this.junctionGroup.children[0].children[0].material.uniforms.time.value = t;
    this.haloU.strength.value = 1;

    this.updateLabels();
    if (this.composer) this.composer.render(dt);
    else this.renderer.render(this.scene, this.camera);
  }
}

export function mount(root, opts) {
  return new OdinGlobe(root, opts);
}

if (typeof window !== 'undefined') {
  window.OdinGlobe = { mount, version: VERSION };
}

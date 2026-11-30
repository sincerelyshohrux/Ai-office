// =====================================================================
//  Agent HQ — 3D ofis sahnasi (Three.js)
//  Xonalar markazdagi "The Brain" atrofida joylashadi. Tashqi API:
//    createScene(container, cfg) -> { setAgentStatus, setRoomRunning, focusRoom,
//      packet, setBrainCount, onPick, resetView }
// =====================================================================
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const SKIN = [0xf1c7a5, 0xd9a07a, 0xb97a56, 0x8d5a3b, 0xf5d6c0];
const HAIR = [0x2b1d16, 0x5a3825, 0x1a1a1a, 0x9b5a2a, 0xd8b26a, 0x3b2a20];
const SHIRT = [0x5b7cfa, 0xef6f6c, 0x58c39a, 0xf2a541, 0x9b6cf0, 0x3ec9c0, 0xe86fb3, 0xe9e9ef];
const RING_R = 24;          // xonalar halqasi radiusi
const COLS = 3;             // xonada bir qatordagi stollar soni

const css = (hex) => new THREE.Color(hex);
const shade = (hex, f) => { const c = css(hex); const hsl = {}; c.getHSL(hsl); c.setHSL(hsl.h, hsl.s * (f < 0 ? 0.9 : 0.75), Math.min(1, Math.max(0, hsl.l + f))); return c; };
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

function std(color, extra = {}) { return new THREE.MeshStandardMaterial({ color, roughness: 0.78, metalness: 0.05, ...extra }); }
function mesh(geo, mat, { cast = true, receive = true } = {}) { const m = new THREE.Mesh(geo, mat); m.castShadow = cast; m.receiveShadow = receive; return m; }
function box(w, h, d, mat, x = 0, y = 0, z = 0, opts) { const m = mesh(new THREE.BoxGeometry(w, h, d), mat, opts); m.position.set(x, y, z); return m; }

export function createScene(container, cfg) {
  // ------------------------------------------------------------ renderer
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  container.appendChild(renderer.domElement);

  const labels = new CSS2DRenderer();
  labels.domElement.className = 'labels-layer';
  container.appendChild(labels.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0a0d1c);

  // ------------------------------------------------------------ camera
  const VIEW = 114; // ko'rinadigan maydon kengligi (world birlikda)
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, -500, 500);
  const HOME = { target: new THREE.Vector3(1.5, 0, 1.5), zoom: 1 };
  const CAM_DIR = new THREE.Vector3(1, 0.86, 1).normalize();
  camera.position.copy(HOME.target).addScaledVector(CAM_DIR, 120);
  camera.lookAt(HOME.target);

  const controls = new OrbitControls(camera, labels.domElement);
  controls.target.copy(HOME.target);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.screenSpacePanning = true;
  controls.minZoom = 0.7; controls.maxZoom = 6;
  controls.minPolarAngle = 0.62; controls.maxPolarAngle = 1.05;
  const az0 = Math.PI / 4;
  controls.minAzimuthAngle = az0 - 0.7; controls.maxAzimuthAngle = az0 + 0.7;
  controls.mouseButtons = { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE };
  controls.touches = { ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE };

  // ------------------------------------------------------------ lights
  scene.add(new THREE.HemisphereLight(0xc9d6ff, 0x1a1530, 0.75));
  const sun = new THREE.DirectionalLight(0xfff1dc, 1.6);
  sun.position.set(30, 60, 18);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -48, right: 48, top: 48, bottom: -48, near: 1, far: 160 });
  sun.shadow.bias = -0.0006;
  scene.add(sun);

  // ------------------------------------------------------------ stars
  {
    const n = 1400, pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 260;
      pos[i * 3 + 1] = -20 - Math.random() * 60;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 260;
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0x8ea2ff, size: 1.6, sizeAttenuation: false, transparent: true, opacity: 0.55 })));
  }

  const pickables = [];
  const updaters = []; // har kadr chaqiriladigan funksiyalar (t, dt)

  // ------------------------------------------------------------ THE BRAIN
  const brain = new THREE.Group();
  scene.add(brain);
  const cyan = 0x55c8ff;
  brain.add(mesh(new THREE.CylinderGeometry(6.4, 6.8, 0.5, 64), std(0x151a2f, { roughness: 0.4, metalness: 0.4 }), { cast: false }));
  brain.children[0].position.y = -0.25;
  [[3.0, 0.1], [4.3, 0.08], [5.6, 0.06]].forEach(([r, w], i) => {
    const ring = new THREE.Mesh(new THREE.RingGeometry(r, r + w, 96), new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.9 - i * 0.2, side: THREE.DoubleSide }));
    ring.rotation.x = -Math.PI / 2; ring.position.y = 0.02;
    brain.add(ring);
    updaters.push((t) => { ring.material.opacity = (0.55 - i * 0.12) + 0.3 * Math.sin(t * 1.6 - i); });
  });
  const pedestal = mesh(new THREE.CylinderGeometry(0.35, 0.9, 3.2, 24), std(0x2a3354, { metalness: 0.6, roughness: 0.3 }));
  pedestal.position.y = 1.6; brain.add(pedestal);
  const orb = new THREE.Mesh(new THREE.SphereGeometry(1.7, 48, 48), new THREE.MeshStandardMaterial({ color: 0xbff0ff, emissive: 0x3cb8ff, emissiveIntensity: 2.2, transparent: true, opacity: 0.92, roughness: 0.2 }));
  orb.position.y = 5; brain.add(orb);
  const core = new THREE.Mesh(new THREE.SphereGeometry(0.75, 24, 24), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.2, 2.4, 2.6), toneMapped: false }));
  core.position.y = 5; brain.add(core);
  const shell = new THREE.Mesh(new THREE.IcosahedronGeometry(2.6, 2), new THREE.MeshBasicMaterial({ color: 0x7fd8ff, wireframe: true, transparent: true, opacity: 0.25 }));
  shell.position.y = 5; brain.add(shell);
  const orbits = [0, 1, 2].map((i) => {
    const t = new THREE.Mesh(new THREE.TorusGeometry(3.0 + i * 0.35, 0.03, 8, 120), new THREE.MeshBasicMaterial({ color: 0x9be3ff, transparent: true, opacity: 0.7 }));
    t.position.y = 5; t.rotation.set(Math.random() * 3, Math.random() * 3, 0); brain.add(t); return t;
  });
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 40, 24, 1, true), new THREE.MeshBasicMaterial({ color: 0x7fd8ff, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending, depthWrite: false }));
  beam.position.y = 25; brain.add(beam);
  const brainLight = new THREE.PointLight(0x55c8ff, 60, 40, 1.6);
  brainLight.position.y = 5; brain.add(brainLight);
  let brainPulse = 0;
  updaters.push((t, dt) => {
    shell.rotation.y += dt * 0.25; shell.rotation.x += dt * 0.1;
    orbits.forEach((o, i) => { o.rotation.x += dt * (0.4 + i * 0.2); o.rotation.y += dt * (0.3 - i * 0.15); });
    brainPulse = Math.max(0, brainPulse - dt * 1.5);
    const s = 1 + 0.04 * Math.sin(t * 2) + brainPulse * 0.18;
    orb.scale.setScalar(s); core.scale.setScalar(s);
    orb.material.emissiveIntensity = 2.0 + brainPulse * 2.5;
    beam.material.opacity = 0.14 + brainPulse * 0.25;
  });
  [orb, core, shell, pedestal].forEach((m) => { m.userData.pick = 'brain'; pickables.push(m); });
  const brainLabelEl = document.createElement('div');
  brainLabelEl.className = 'brain-label';
  brainLabelEl.innerHTML = '<b>THE BRAIN</b><span id="brainCount">0 notes · shared memory</span>';
  brainLabelEl.addEventListener('pointerdown', (e) => e.stopPropagation());
  brainLabelEl.addEventListener('click', () => pickCb && pickCb('brain'));
  const brainLabel = new CSS2DObject(brainLabelEl); brainLabel.position.set(0, 9.2, 0); brain.add(brainLabel);

  // ------------------------------------------------------------ ROOMS
  const rooms = {};
  const order = cfg.order;
  const SLOTS = order.length + 1; // +1: dam olish xonasi (Lounge)
  const slotPos = (i) => { const a = -Math.PI / 2 + (i / SLOTS) * Math.PI * 2 + Math.PI / 5; return [Math.cos(a) * RING_R, Math.sin(a) * RING_R]; };
  order.forEach((id, i) => {
    const dep = cfg.departments[id];
    const [cx, cz] = slotPos(i);
    rooms[id] = buildRoom(id, dep, cx, cz, i);
    buildRoad(cx, cz, dep.color, rooms[id]);
  });
  {
    const [cx, cz] = slotPos(order.length);
    rooms.lounge = buildLounge(cx, cz);
    buildRoad(cx, cz, rooms.lounge.color, rooms.lounge);
  }

  function wallScreenTexture(color) {
    const c = document.createElement('canvas'); c.width = 256; c.height = 128;
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
    const draw = (phase, active) => {
      const g = c.getContext('2d');
      g.fillStyle = '#0c1222'; g.fillRect(0, 0, 256, 128);
      g.strokeStyle = active ? color : '#3a4a6a'; g.lineWidth = 3; g.beginPath();
      for (let x = 0; x <= 256; x += 8) { const y = 70 + Math.sin((x + phase) / 18) * 18 + Math.sin((x + phase * 1.7) / 7) * 6; x ? g.lineTo(x, y) : g.moveTo(x, y); }
      g.stroke();
      for (let k = 0; k < 6; k++) { g.fillStyle = active ? (k % 2 ? '#7fd8ff' : color) : '#2b3854'; g.fillRect(14 + k * 38, 100 + ((k * 7 + phase / 4) % 12), 24, 4); }
      g.fillStyle = active ? '#ffffff' : '#56607a'; g.font = 'bold 15px monospace'; g.fillText(active ? 'RUNNING' : 'IDLE', 12, 24);
      tex.needsUpdate = true;
    };
    draw(0, false);
    return { tex, draw };
  }

  function buildRoom(id, dep, cx, cz, idx) {
    const n = dep.agents.length, cols = n > 8 ? 4 : COLS, rows = Math.ceil(n / cols);
    const W = 1.5 + cols * 3.5, D = 5.2 + rows * 3.5, H = 3.2;
    const g = new THREE.Group(); g.position.set(cx, 0, cz); scene.add(g);
    const col = css(dep.color);
    const floorMat = std(shade(dep.color, 0.08)), wallMat = std(shade(dep.color, -0.08)), trimMat = std(shade(dep.color, -0.22));
    const floor = box(W, 0.5, D, floorMat, 0, -0.25, 0, { cast: false }); g.add(floor);
    g.add(box(W - 1.4, 0.02, D - 1.6, std(shade(dep.color, 0.22)), 0.3, 0.01, 0.4, { cast: false }));
    g.add(box(W, 0.18, 0.12, trimMat, 0, -0.42, D / 2)); g.add(box(0.12, 0.18, D, trimMat, W / 2, -0.42, 0));
    g.add(box(W, H, 0.3, wallMat, 0, H / 2, -D / 2 + 0.15));
    g.add(box(0.3, H, D, wallMat, -W / 2 + 0.15, H / 2, 0));
    g.add(box(W, 0.12, 0.34, trimMat, 0, H + 0.06, -D / 2 + 0.15)); g.add(box(0.34, 0.12, D, trimMat, -W / 2 + 0.15, H + 0.06, 0));

    // devordagi ekran
    const ws = wallScreenTexture(dep.color);
    const screen = new THREE.Mesh(new THREE.PlaneGeometry(3.6, 1.8), new THREE.MeshBasicMaterial({ map: ws.tex, toneMapped: false }));
    screen.position.set(1.2, 2.0, -D / 2 + 0.31); g.add(screen);
    g.add(box(3.8, 2.0, 0.06, std(0x14161f), 1.2, 2.0, -D / 2 + 0.29));
    // javon va kitoblar
    g.add(box(0.35, 0.08, 2.4, std(0xe8dcc8), -W / 2 + 0.5, 2.0, -D / 2 + 2.6));
    for (let k = 0; k < 6; k++) g.add(box(0.26, 0.42 + (k % 3) * 0.08, 0.22, std(SHIRT[(k + idx) % SHIRT.length]), -W / 2 + 0.5, 2.27, -D / 2 + 1.6 + k * 0.36));
    // chiroq
    const lamp = new THREE.Group(); lamp.position.set(W / 2 - 1, 0, -D / 2 + 1);
    lamp.add(box(0.08, 2.6, 0.08, std(0x22242c), 0, 1.3, 0));
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.32, 16, 16), new THREE.MeshBasicMaterial({ color: new THREE.Color(2, 1.85, 1.5), toneMapped: false }));
    bulb.position.y = 2.7; lamp.add(bulb); g.add(lamp);
    // o'simliklar
    [[W / 2 - 0.9, D / 2 - 0.9], [-W / 2 + 0.9, D / 2 - 0.9]].forEach(([px, pz], k) => {
      const pot = mesh(new THREE.CylinderGeometry(0.32, 0.26, 0.55, 12), std(0xf2ede4)); pot.position.set(px, 0.27, pz); g.add(pot);
      const leaf = mesh(new THREE.IcosahedronGeometry(0.6 + k * 0.1, 0), std(k ? 0x3f8f55 : 0x4fa865, { flatShading: true }));
      leaf.position.set(px, 1.05, pz); g.add(leaf);
    });

    // stollar va agentlar
    const agents = {};
    dep.agents.forEach((a, i) => {
      const c = i % cols, r = Math.floor(i / cols);
      const ax = -W / 2 + 2.6 + c * 3.5, az = -D / 2 + 2.6 + r * 3.5;
      agents[a.id] = buildDesk(g, a, ax, az, idx * 10 + i, dep.color, i === 0);
    });

    // label
    const el = document.createElement('div');
    el.className = 'room-label';
    el.style.setProperty('--c', dep.color);
    el.innerHTML = `<i></i><div><b>${dep.name}</b><span class="rl-sub">${n} agents · <em>idle</em></span></div>`;
    el.addEventListener('pointerdown', (e) => e.stopPropagation());
    el.addEventListener('click', () => pickCb && pickCb(id));
    const lbl = new CSS2DObject(el); lbl.position.set(-W / 2 + 2.2, H + 1.6, -D / 2); g.add(lbl);

    g.traverse((m) => { if (m.isMesh) { m.userData.pick = id; pickables.push(m); } });
    const room = { id, g, W, D, agents, el, ws, running: false, color: dep.color, center: new THREE.Vector3(cx, 0, cz) };
    let acc = 0, phase = 0;
    updaters.push((t, dt) => {
      if (!room.running) return;
      acc += dt; phase += dt * 60;
      if (acc > 0.12) { acc = 0; ws.draw(phase, true); }
    });
    return room;
  }

  function buildDesk(g, a, x, z, seed, color, lead) {
    const grp = new THREE.Group(); grp.position.set(x, 0, z); g.add(grp);
    const deskMat = std(0xefe6d8), legMat = std(0x26272d);
    grp.add(box(2.4, 0.12, 1.15, deskMat, 0, 1.0, 0));
    [[-1.1, -0.48], [1.1, -0.48], [-1.1, 0.48], [1.1, 0.48]].forEach(([lx, lz]) => grp.add(box(0.08, 1.0, 0.08, legMat, lx, 0.5, lz)));
    // monitorlar (ekran agent tomonga va kameraga qaragan)
    const screens = [];
    const mons = lead ? [-0.55, 0.55] : [0];
    mons.forEach((mx) => {
      grp.add(box(1.0, 0.66, 0.06, std(0x1d1f26), mx, 1.62, -0.35));
      grp.add(box(0.08, 0.3, 0.08, legMat, mx, 1.2, -0.38));
      const s = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.56), new THREE.MeshBasicMaterial({ color: 0x1d2b45, toneMapped: false }));
      s.position.set(mx, 1.62, -0.316); grp.add(s); screens.push(s);
    });
    grp.add(box(0.8, 0.03, 0.26, std(0x30323a), 0, 1.075, 0.12));
    const mug = mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.16, 10), std(new THREE.Color(color))); mug.position.set(0.95, 1.14, 0.2); grp.add(mug);
    // stul
    const chair = new THREE.Group(); chair.position.set(0, 0, 0.95); grp.add(chair);
    chair.add(box(0.75, 0.1, 0.7, std(0x2a2c36), 0, 0.62, 0));
    chair.add(box(0.75, 0.85, 0.1, std(0x2a2c36), 0, 1.05, 0.34));
    chair.add(box(0.08, 0.6, 0.08, legMat, 0, 0.32, 0));
    // agent (kameraga orqasi bilan, monitorga qarab o'tiradi)
    const person = new THREE.Group(); person.position.set(0, 0.68, 0.9); grp.add(person);
    const shirt = SHIRT[seed % SHIRT.length], skin = SKIN[(seed * 3) % SKIN.length], hair = HAIR[(seed * 5) % HAIR.length];
    const body = mesh(new THREE.CapsuleGeometry(0.3, 0.42, 6, 14), std(shirt)); body.position.y = 0.55; person.add(body);
    const head = new THREE.Group(); head.position.y = 1.22; person.add(head);
    head.add(mesh(new THREE.SphereGeometry(0.27, 20, 20), std(skin)));
    const hairM = mesh(new THREE.SphereGeometry(0.29, 20, 12, 0, Math.PI * 2, 0, Math.PI * 0.55), std(hair)); hairM.position.y = 0.03; hairM.rotation.x = 0.35; head.add(hairM);
    if (seed % 3 === 0) { const hp = mesh(new THREE.TorusGeometry(0.3, 0.04, 8, 20, Math.PI), std(0x24262e)); hp.rotation.y = Math.PI / 2; hp.position.y = 0.02; head.add(hp); }
    [-0.28, 0.28].forEach((ax) => { const arm = mesh(new THREE.CapsuleGeometry(0.08, 0.36, 4, 8), std(shirt)); arm.position.set(ax, 0.62, -0.25); arm.rotation.x = 1.1; person.add(arm); });
    // holat halqasi
    const halo = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.045, 8, 32), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(2), toneMapped: false }));
    halo.rotation.x = Math.PI / 2; halo.position.y = 2.05; halo.visible = false; person.add(halo);
    const doneDot = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 12), new THREE.MeshBasicMaterial({ color: 0x57d39b }));
    doneDot.position.y = 1.85; doneDot.visible = false; person.add(doneDot);
    // ism tegi
    const tag = document.createElement('div'); tag.className = 'agent-tag'; tag.style.setProperty('--c', color);
    tag.innerHTML = `<i></i>${a.name}`;
    const tagObj = new CSS2DObject(tag); tagObj.position.set(0, 2.55, 0); person.add(tagObj);

    const ag = { status: 'idle', screens, person, head, halo, doneDot, tag, color: new THREE.Color(color), seed };
    updaters.push((t) => {
      if (ag.status === 'working') {
        head.position.y = 1.22 + Math.sin(t * 6 + seed) * 0.03;
        head.rotation.y = Math.sin(t * 1.3 + seed) * 0.25;
        halo.rotation.z = t * 3; halo.position.y = 2.05 + Math.sin(t * 3) * 0.06;
        screens.forEach((s, k) => s.material.color.copy(ag.color).multiplyScalar(1.5 + 0.5 * Math.sin(t * 8 + k + seed)));
      } else {
        head.position.y = 1.22 + Math.sin(t * 1.2 + seed) * 0.012;
      }
    });
    return ag;
  }


  // ------------------------------------------------------------ LOUNGE: stol tennisi + PlayStation
  function makePerson(seed, standing) {
    const p = new THREE.Group();
    const shirt = SHIRT[seed % SHIRT.length], skin = SKIN[(seed * 3) % SKIN.length], hair = HAIR[(seed * 5) % HAIR.length];
    const base = standing ? 0.72 : 0.12;
    if (standing) [-0.13, 0.13].forEach((lx) => { const l = mesh(new THREE.CapsuleGeometry(0.1, 0.5, 4, 8), std(0x2a2c38)); l.position.set(lx, 0.35, 0); p.add(l); });
    const body = mesh(new THREE.CapsuleGeometry(0.3, 0.42, 6, 14), std(shirt)); body.position.y = base + 0.45; p.add(body);
    const head = new THREE.Group(); head.position.y = base + 1.12; p.add(head);
    head.add(mesh(new THREE.SphereGeometry(0.27, 20, 20), std(skin)));
    const h = mesh(new THREE.SphereGeometry(0.29, 20, 12, 0, Math.PI * 2, 0, Math.PI * 0.55), std(hair)); h.position.y = 0.03; h.rotation.x = 0.35; head.add(h);
    const arms = [-0.34, 0.34].map((ax) => { const a = new THREE.Group(); a.position.set(ax, base + 0.75, 0); const m = mesh(new THREE.CapsuleGeometry(0.08, 0.38, 4, 8), std(shirt)); m.position.y = -0.24; a.add(m); p.add(a); return a; });
    return { p, head, arms };
  }

  function buildLounge(cx, cz) {
    const color = '#e86fb3', W = 14, D = 11, H = 3.2;
    const g = new THREE.Group(); g.position.set(cx, 0, cz); scene.add(g);
    const wallMat = std(shade(color, -0.1)), trimMat = std(shade(color, -0.24));
    g.add(box(W, 0.5, D, std(shade(color, 0.12)), 0, -0.25, 0, { cast: false }));
    g.add(box(W, 3.2, 0.3, wallMat, 0, H / 2, -D / 2 + 0.15));
    g.add(box(0.3, H, D, wallMat, -W / 2 + 0.15, H / 2, 0));
    g.add(box(W, 0.12, 0.34, trimMat, 0, H + 0.06, -D / 2 + 0.15)); g.add(box(0.34, 0.12, D, trimMat, -W / 2 + 0.15, H + 0.06, 0));
    g.add(box(W, 0.18, 0.12, trimMat, 0, -0.42, D / 2)); g.add(box(0.12, 0.18, D, trimMat, W / 2, -0.42, 0));
    const rug = new THREE.Mesh(new THREE.CircleGeometry(2.6, 40), std(0x6b4fd8)); rug.rotation.x = -Math.PI / 2; rug.position.set(W / 2 - 4, 0.015, -D / 2 + 3.6); rug.receiveShadow = true; g.add(rug);

    // --- PlayStation burchagi: TV, konsol, divan, 2 o'yinchi
    const tvX = W / 2 - 4, wallZ = -D / 2 + 0.3;
    const tvC = document.createElement('canvas'); tvC.width = 256; tvC.height = 144;
    const tvTex = new THREE.CanvasTexture(tvC); tvTex.colorSpace = THREE.SRGBColorSpace;
    const drawTV = (t) => {
      const c = tvC.getContext('2d');
      const sky = c.createLinearGradient(0, 0, 0, 144); sky.addColorStop(0, '#1b2a6b'); sky.addColorStop(1, '#e86fb3');
      c.fillStyle = sky; c.fillRect(0, 0, 256, 144);
      c.fillStyle = '#2b2d48'; c.beginPath(); c.moveTo(0, 144); c.lineTo(110, 62); c.lineTo(146, 62); c.lineTo(256, 144); c.fill();
      c.fillStyle = '#ffd34d';
      for (let k = 0; k < 6; k++) { const y = 62 + ((k * 14 + t * 60) % 82); const w = 2 + (y - 62) * 0.08; c.fillRect(128 - w / 2, y, w, 3 + (y - 62) * 0.08); }
      const car = (x, col) => { c.fillStyle = col; c.fillRect(x, 112, 34, 16); c.fillStyle = '#111'; c.fillRect(x + 3, 126, 8, 5); c.fillRect(x + 23, 126, 8, 5); };
      car(80 + Math.sin(t * 2.3) * 22, '#55c8ff'); car(142 + Math.sin(t * 1.7 + 1) * 22, '#ff6b6b');
      c.fillStyle = '#fff'; c.font = 'bold 13px monospace'; c.fillText(`P1 ${Math.floor(t / 7) % 9}  :  ${Math.floor(t / 9) % 9} P2`, 74, 18);
      tvTex.needsUpdate = true;
    };
    drawTV(0);
    g.add(box(4.4, 2.5, 0.12, std(0x111217), tvX, 2.0, wallZ + 0.08));
    const tv = new THREE.Mesh(new THREE.PlaneGeometry(4.15, 2.3), new THREE.MeshBasicMaterial({ map: tvTex, toneMapped: false }));
    tv.position.set(tvX, 2.0, wallZ + 0.15); g.add(tv);
    g.add(box(4.4, 0.55, 0.8, std(0x3a2c26), tvX, 0.28, wallZ + 0.55));
    g.add(box(0.32, 0.9, 0.62, std(0xf4f4f6), tvX + 2.6, 0.45, wallZ + 0.6));           // PS5
    g.add(box(0.1, 0.9, 0.64, std(0x111217), tvX + 2.6, 0.45, wallZ + 0.6));
    const tvLight = new THREE.PointLight(0x9b8cff, 8, 7, 1.5); tvLight.position.set(tvX, 2, wallZ + 1.6); g.add(tvLight);
    const sofaZ = -D / 2 + 4.4, sofaMat = std(0x5b4a8a);
    g.add(box(4.2, 0.5, 1.2, sofaMat, tvX, 0.4, sofaZ)); g.add(box(4.2, 1.0, 0.3, sofaMat, tvX, 0.9, sofaZ + 0.55));
    g.add(box(0.3, 0.8, 1.2, sofaMat, tvX - 2.1, 0.6, sofaZ)); g.add(box(0.3, 0.8, 1.2, sofaMat, tvX + 2.1, 0.6, sofaZ));
    const gamers = [-0.85, 0.85].map((dx, k) => {
      const pp = makePerson(40 + k * 7, false); pp.p.position.set(tvX + dx, 0.55, sofaZ + 0.05); g.add(pp.p);
      pp.arms.forEach((a) => (a.rotation.x = 1.1));
      const pad = box(0.36, 0.08, 0.18, std(k ? 0xf4f4f6 : 0x111217), 0, 0.82 + 0.12, -0.42); pp.p.add(pad);
      return pp;
    });

    // --- Stol tennisi
    const tX = -W / 2 + 4.6, tZ = D / 2 - 3.2;
    g.add(box(3.6, 0.1, 2.0, std(0x1f6f4a, { roughness: 0.5 }), tX, 1.0, tZ));
    g.add(box(3.6, 0.012, 0.04, new THREE.MeshBasicMaterial({ color: 0xffffff }), tX, 1.056, tZ, { cast: false }));
    g.add(box(0.04, 0.22, 2.1, std(0xf2f2f2), tX, 1.16, tZ));
    [[-1.6, -0.85], [1.6, -0.85], [-1.6, 0.85], [1.6, 0.85]].forEach(([lx, lz]) => g.add(box(0.08, 1.0, 0.08, std(0x26272d), tX + lx, 0.5, tZ + lz)));
    const players = [-1, 1].map((side, k) => {
      const pp = makePerson(60 + k * 11, true); pp.p.position.set(tX + side * 2.5, 0, tZ); pp.p.rotation.y = side < 0 ? -Math.PI / 2 : Math.PI / 2; g.add(pp.p);
      const paddle = mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.04, 16), std(k ? 0xd94a4a : 0x2c5fd9)); paddle.rotation.z = Math.PI / 2; paddle.position.y = -0.62; pp.arms[1].add(paddle);
      return pp;
    });
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.09, 12, 12), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.2, 2.0, 1.6), toneMapped: false }));
    g.add(ball);

    // --- bezaklar: avtomat, bean-bag, o'simliklar
    g.add(box(1.0, 2.4, 0.8, std(0x2b2f3f), -W / 2 + 0.8, 1.2, -D / 2 + 2.2));
    const vend = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 1.4), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.6, 1.4, 1.8), toneMapped: false }));
    vend.position.set(-W / 2 + 0.8, 1.45, -D / 2 + 2.61); g.add(vend);
    [[W / 2 - 1.3, D / 2 - 1.6, 0xf2a541], [W / 2 - 2.8, D / 2 - 1.1, 0x3ec9c0]].forEach(([bx, bz, c]) => { const b = mesh(new THREE.SphereGeometry(0.6, 18, 14), std(c)); b.scale.set(1, 0.6, 1); b.position.set(bx, 0.36, bz); g.add(b); });
    [[W / 2 - 0.8, -D / 2 + 0.9], [-W / 2 + 0.9, D / 2 - 0.9]].forEach(([px, pz]) => {
      const pot = mesh(new THREE.CylinderGeometry(0.32, 0.26, 0.55, 12), std(0xf2ede4)); pot.position.set(px, 0.27, pz); g.add(pot);
      const leaf = mesh(new THREE.IcosahedronGeometry(0.65, 0), std(0x4fa865, { flatShading: true })); leaf.position.set(px, 1.05, pz); g.add(leaf);
    });

    const el = document.createElement('div');
    el.className = 'room-label'; el.style.setProperty('--c', color);
    el.innerHTML = `<i></i><div><b>Lounge</b><span class="rl-sub">🏓 tennis · 🎮 PlayStation</span></div>`;
    el.addEventListener('pointerdown', (e) => e.stopPropagation());
    el.addEventListener('click', () => pickCb && pickCb('lounge'));
    const lbl = new CSS2DObject(el); lbl.position.set(-W / 2 + 2.2, H + 1.6, -D / 2); g.add(lbl);
    g.traverse((m) => { if (m.isMesh) { m.userData.pick = 'lounge'; pickables.push(m); } });

    let tvAcc = 0;
    updaters.push((t, dt) => {
      tvAcc += dt; if (tvAcc > 0.08) { tvAcc = 0; drawTV(t); }
      tvLight.intensity = 7 + Math.sin(t * 7) * 2;
      gamers.forEach((gm, k) => { gm.p.rotation.z = Math.sin(t * 2.2 + k * 2) * 0.12; gm.head.rotation.z = Math.sin(t * 2.2 + k * 2) * 0.1; });
      // to'p: chapdan o'ngga va qaytib, stolga urilib sakraydi
      const ph = (t * 0.8) % 2, u = ph < 1 ? ph : 2 - ph;
      const x = tX - 2.05 + u * 4.1;
      const hop = Math.abs(Math.sin(u * Math.PI * 2));
      ball.position.set(x, 1.12 + hop * 0.75, tZ + Math.sin(t * 1.3) * 0.5);
      players.forEach((pl, k) => {
        const near = k === 0 ? 1 - u : u;
        pl.arms[1].rotation.x = 0.5 + Math.max(0, near - 0.7) * 4;
        pl.arms[0].rotation.x = 0.2;
        pl.p.position.z = tZ + Math.sin(t * 1.3) * 0.4;
        pl.p.position.y = Math.abs(Math.sin(t * 6 + k)) * 0.05;
      });
    });
    return { id: 'lounge', g, W, D, agents: {}, el, color, running: false, center: new THREE.Vector3(cx, 0, cz) };
  }

  function buildRoad(cx, cz, color, room) {
    const dir = new THREE.Vector3(cx, 0, cz).normalize();
    const start = 6.6, end = RING_R - 4;
    const len = end - start, mid = dir.clone().multiplyScalar(start + len / 2);
    const road = box(2.0, 0.08, len, std(0x1b2036, { roughness: 0.9 }), mid.x, -0.04, mid.z, { cast: false });
    road.rotation.y = Math.atan2(dir.x, dir.z); scene.add(road);
    for (let d = start + 0.8; d < end - 0.4; d += 1.4) {
      const p = dir.clone().multiplyScalar(d);
      const dash = box(0.12, 0.02, 0.6, new THREE.MeshBasicMaterial({ color: 0x3a4466 }), p.x, 0.02, p.z, { cast: false, receive: false });
      dash.rotation.y = road.rotation.y; scene.add(dash);
    }
    // Brain bilan bog'lovchi yorug' chiziq
    const a = new THREE.Vector3(0, 5, 0), b = new THREE.Vector3(cx, 3.6, cz);
    const curve = new THREE.QuadraticBezierCurve3(a, a.clone().lerp(b, 0.5).setY(10), b);
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(40)), new THREE.LineBasicMaterial({ color: new THREE.Color(color), transparent: true, opacity: 0.28 }));
    scene.add(line);
    room.curve = curve; room.line = line;
    room.roadPath = [dir.clone().multiplyScalar(start + 0.5), dir.clone().multiplyScalar(end - 0.3)];
  }

  // ------------------------------------------------------------ yo'lovchilar
  const walkers = [];
  order.forEach((id, i) => {
    if (i % 2) return;
    const p = new THREE.Group();
    const shirt = SHIRT[(i * 3 + 1) % SHIRT.length];
    const body = mesh(new THREE.CapsuleGeometry(0.25, 0.55, 6, 10), std(shirt)); body.position.y = 0.6; p.add(body);
    const head = mesh(new THREE.SphereGeometry(0.23, 16, 16), std(SKIN[i % SKIN.length])); head.position.y = 1.3; p.add(head);
    const legs = [-0.12, 0.12].map((lx) => { const l = mesh(new THREE.CapsuleGeometry(0.08, 0.35, 4, 8), std(0x2a2c38)); l.position.set(lx, 0.2, 0); p.add(l); return l; });
    scene.add(p);
    walkers.push({ p, legs, room: rooms[id], t: Math.random(), dir: 1, speed: 0.05 + Math.random() * 0.03 });
  });
  {
    const lw = makePerson(77, true); lw.p.scale.setScalar(0.85); scene.add(lw.p);
    walkers.push({ p: lw.p, legs: [], room: rooms.lounge, t: 0.3, dir: 1, speed: 0.06 });
  }
  updaters.push((t, dt) => walkers.forEach((w) => {
    w.t += w.dir * w.speed * dt; if (w.t > 1 || w.t < 0) { w.dir *= -1; w.t = Math.min(1, Math.max(0, w.t)); }
    const [a, b] = w.room.roadPath; const side = w.room.roadPath[1].clone().normalize().applyAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2).multiplyScalar(0.45 * w.dir);
    w.p.position.copy(a).lerp(b, w.t).add(side);
    const fwd = b.clone().sub(a).multiplyScalar(w.dir); w.p.rotation.y = Math.atan2(fwd.x, fwd.z);
    if (w.legs.length) { w.legs[0].rotation.x = Math.sin(t * 9) * 0.5; w.legs[1].rotation.x = -Math.sin(t * 9) * 0.5; }
    w.p.position.y = Math.abs(Math.sin(t * 9)) * 0.05;
  }));

  // ------------------------------------------------------------ paketlar
  const packets = [];
  const packetGeo = new THREE.SphereGeometry(0.28, 12, 12);
  function packet(from, to, color) {
    const room = rooms[from === 'brain' ? to : from];
    if (!room) return;
    const m = new THREE.Mesh(packetGeo, new THREE.MeshBasicMaterial({ color: new THREE.Color(color || room.color).multiplyScalar(2.4), toneMapped: false }));
    scene.add(m);
    packets.push({ m, curve: room.curve, reverse: from !== 'brain', t: 0, speed: 0.55 + Math.random() * 0.2, toBrain: to === 'brain', room });
  }
  updaters.push((t, dt) => {
    for (let i = packets.length - 1; i >= 0; i--) {
      const p = packets[i]; p.t += dt * p.speed;
      const u = p.reverse ? 1 - p.t : p.t;
      p.m.position.copy(p.curve.getPoint(Math.min(1, Math.max(0, u))));
      p.m.scale.setScalar(1 + Math.sin(p.t * Math.PI) * 0.4);
      if (p.t >= 1) {
        scene.remove(p.m); p.m.material.dispose(); packets.splice(i, 1);
        if (p.toBrain) brainPulse = 1;
      }
    }
  });
  // fon: ishlayotgan xonalardan vaqti-vaqti bilan paketlar
  let ambient = 0;
  updaters.push((t, dt) => {
    ambient += dt;
    if (ambient < 1.1) return; ambient = 0;
    const work = Object.values(rooms).filter((r) => r.id !== 'lounge');
    const live = work.filter((r) => r.running);
    const pool = live.length ? live : (Math.random() < 0.35 ? work : []);
    pool.forEach((r) => { if (Math.random() < 0.7) packet(Math.random() < 0.5 ? 'brain' : r.id, Math.random() < 0.5 ? r.id : 'brain'); });
  });

  // ------------------------------------------------------------ postprocessing
  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.7, 0.55, 0.93);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  function resize() {
    const w = container.clientWidth, h = container.clientHeight, a = w / h;
    const vw = a > 1.2 ? VIEW : VIEW * 1.25, vh = vw / a;
    Object.assign(camera, { left: -vw / 2, right: vw / 2, top: vh / 2, bottom: -vh / 2 });
    camera.updateProjectionMatrix();
    renderer.setSize(w, h); composer.setSize(w, h); labels.setSize(w, h);
    bloom.resolution.set(w, h);
  }
  window.addEventListener('resize', resize); resize();

  // ------------------------------------------------------------ kamera animatsiyasi
  let fly = null;
  function flyTo(target, zoom, ms = 950) {
    fly = { t0: performance.now(), ms, fromT: controls.target.clone(), toT: target.clone(), fromZ: camera.zoom, toZ: zoom,
            fromP: camera.position.clone(), toP: target.clone().addScaledVector(CAM_DIR, 120) };
  }
  let focused = null;
  function focusRoom(id) {
    focused = id;
    document.body.classList.toggle('room-focused', !!id);
    Object.values(rooms).forEach((r) => r.el.classList.toggle('dim', !!id && r.id !== id));
    Object.values(rooms).forEach((r) => Object.values(r.agents).forEach((a) => a.tag.classList.toggle('show', r.id === id)));
    if (!id) return flyTo(HOME.target, HOME.zoom);
    const r = rooms[id];
    flyTo(r.center.clone().add(new THREE.Vector3(0, 1.2, 0)), Math.min(3, (0.46 * VIEW) / ((r.W + r.D) * 0.74)));
  }

  // ------------------------------------------------------------ tanlash (click/hover)
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  let pickCb = null, downAt = null;
  const el = labels.domElement;
  const pickAt = (ev) => {
    const r = el.getBoundingClientRect();
    ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObjects(pickables, false)[0];
    return hit ? hit.object.userData.pick : null;
  };
  el.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
  el.addEventListener('pointerup', (e) => {
    if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) return;
    if (e.target.closest('.room-label,.brain-label')) return;
    const p = pickAt(e); pickCb && pickCb(p);
  });
  let hoverT = 0;
  el.addEventListener('pointermove', (e) => {
    const now = performance.now(); if (now - hoverT < 60) return; hoverT = now;
    const p = pickAt(e);
    el.style.cursor = p ? 'pointer' : 'grab';
    Object.values(rooms).forEach((r) => r.el.classList.toggle('hover', r.id === p));
  });

  // ------------------------------------------------------------ loop
  const clock = new THREE.Clock();
  (function loop() {
    requestAnimationFrame(loop);
    const dt = Math.min(clock.getDelta(), 0.05), t = clock.elapsedTime;
    if (fly) {
      const k = Math.min(1, (performance.now() - fly.t0) / fly.ms), e = ease(k);
      controls.target.lerpVectors(fly.fromT, fly.toT, e);
      camera.position.lerpVectors(fly.fromP, fly.toP, e);
      camera.zoom = fly.fromZ + (fly.toZ - fly.fromZ) * e; camera.updateProjectionMatrix();
      if (k >= 1) fly = null;
    }
    updaters.forEach((f) => f(t, dt));
    controls.update();
    composer.render();
    labels.render(scene, camera);
  })();

  // ------------------------------------------------------------ tashqi API
  const api = {
    onPick(cb) { pickCb = cb; },
    focusRoom,
    resetView() { focusRoom(null); },
    packet,
    pulseBrain() { brainPulse = 1; },
    setBrainCount(n) { const s = document.getElementById('brainCount'); if (s) s.textContent = `${n.toLocaleString()} notes · shared memory`; },
    setRoomRunning(id, on) {
      const r = rooms[id]; if (!r) return;
      r.running = on; r.line.material.opacity = on ? 0.75 : 0.28;
      if (!on) r.ws.draw(0, false);
      const busy = Object.values(r.agents).filter((a) => a.status === 'working').length;
      r.el.querySelector('.rl-sub').innerHTML = `${Object.keys(r.agents).length} agents · <em class="${on ? 'on' : ''}">${on ? `${Math.max(busy, 1)} running` : 'idle'}</em>`;
      r.el.classList.toggle('live', on);
    },
    setAgentStatus(dept, aid, status) {
      const a = rooms[dept]?.agents[aid]; if (!a) return;
      a.status = status;
      a.halo.visible = status === 'working';
      a.doneDot.visible = status === 'done';
      a.doneDot.material.color.set(status === 'error' ? 0xff6b6b : 0x57d39b);
      if (status === 'error') a.doneDot.visible = true;
      a.screens.forEach((s) => s.material.color.set(status === 'working' ? a.color : status === 'done' ? 0x1f4a3c : 0x1d2b45));
      a.tag.dataset.status = status;
      api.setRoomRunning(dept, rooms[dept].running);
    },
    get focused() { return focused; },
  };
  return api;
}

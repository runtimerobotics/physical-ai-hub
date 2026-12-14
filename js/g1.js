// 3D Unitree G1 in the home page hero: Unitree's own model (assets/g1, BSD-3), waving. Drag to turn it.
// Wide screens only, so phones never download three.js or the model.
const fig = document.querySelector('.g1');
if (fig && matchMedia('(min-width: 1100px)').matches) {
  start().catch(() => fig.remove());
}

async function start() {
  const THREE = await import('three');
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
  const { RoomEnvironment } = await import('three/addons/environments/RoomEnvironment.js');

  const canvas = fig.querySelector('canvas');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.9;
  const key = new THREE.DirectionalLight(0xffffff, 2.2);
  key.position.set(2.5, 4, 2);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -1, right: 1, top: 1, bottom: -1, near: 0.5, far: 10 });
  scene.add(key);
  const rim = new THREE.DirectionalLight(0x38e1ff, 2.5);
  rim.position.set(-2, 2, -3);
  scene.add(rim);

  const floor = new THREE.Mesh(new THREE.CircleGeometry(1.2, 48), new THREE.ShadowMaterial({ opacity: 0.35 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 20);
  camera.position.set(2.85, 1.0, 1.35);
  const controls = new OrbitControls(camera, canvas);
  controls.target.set(0, 0.74, 0);
  controls.update();
  Object.assign(controls, { enableZoom: false, enablePan: false, enableDamping: true, minPolarAngle: 1.1, maxPolarAngle: 1.75 });

  const gltf = await new GLTFLoader().loadAsync(new URL('../assets/g1/g1.glb', import.meta.url).href);
  const robot = gltf.scene;
  robot.rotation.x = -Math.PI / 2; // MuJoCo is Z-up, three.js is Y-up
  robot.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  scene.add(robot);

  // joint name -> [link node, axis from g1.xml, rest quaternion]
  const AXES = { waist_yaw: 'z', left_shoulder_roll: 'x', left_elbow: 'y', right_shoulder_pitch: 'y', right_shoulder_roll: 'x', right_shoulder_yaw: 'z', right_elbow: 'y', right_wrist_roll: 'x' };
  const joints = {};
  for (const [j, ax] of Object.entries(AXES)) {
    const node = robot.getObjectByName(`${j}_link`);
    if (!node) throw new Error(`missing ${j}`);
    joints[j] = [node, new THREE.Vector3(ax === 'x' ? 1 : 0, ax === 'y' ? 1 : 0, ax === 'z' ? 1 : 0), node.quaternion.clone()];
  }
  const q = new THREE.Quaternion();
  const set = (j, a) => { const [n, ax, rest] = joints[j]; n.quaternion.copy(rest).multiply(q.setFromAxisAngle(ax, a)); };

  const ease = (x) => x * x * (3 - 2 * x);
  // 7 s loop: raise the right arm, wave three times, lower it.
  function pose(t) {
    const c = (t % 7) / 7;
    const up = ease(Math.min(1, Math.max(0, c < 0.5 ? (c - 0.05) / 0.12 : (0.95 - c) / 0.12)));
    const wave = up * Math.sin(t * 2 * Math.PI * 1.4);
    set('right_shoulder_pitch', -0.15 * up);
    set('right_shoulder_roll', -1.15 * up);
    set('right_shoulder_yaw', -1.5 * up);
    set('right_elbow', -0.7 * up + 0.3 * wave); // forearm swings side to side
    set('right_wrist_roll', 0.2 * wave);
    set('left_shoulder_roll', 0.15 + 0.03 * Math.sin(t * 1.6));
    set('left_elbow', 0.4);
    set('waist_yaw', 0.08 * Math.sin(t * 0.7));
  }

  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let onScreen = true;
  new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; }).observe(fig);
  const resize = () => {
    const { width, height } = canvas.getBoundingClientRect();
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
  };
  addEventListener('resize', resize);
  resize();
  fig.classList.add('ready');

  const clock = new THREE.Clock();
  if (still) { pose(2.2); controls.update(); renderer.render(scene, camera); return; }
  renderer.setAnimationLoop(() => {
    if (!onScreen || !fig.offsetParent) return; // hero hidden on other tabs, or scrolled away
    pose(clock.getElapsedTime());
    controls.update();
    renderer.render(scene, camera);
  });
}

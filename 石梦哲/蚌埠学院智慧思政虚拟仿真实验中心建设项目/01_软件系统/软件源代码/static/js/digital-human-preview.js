import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const root = document.querySelector("[data-digital-human-runtime-url]");
const canvas = document.querySelector("[data-digital-human-canvas]");
const loading = document.querySelector("[data-digital-human-loading]");
const status = document.querySelector("[data-human-status]");
const buttons = [...document.querySelectorAll("[data-human-clip]")];

if (root && canvas) {
  const runtimeUrl = root.dataset.digitalHumanRuntimeUrl;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.shadowMap.enabled = true;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x071521);
  scene.fog = new THREE.FogExp2(0x071521, 0.012);
  const camera = new THREE.PerspectiveCamera(35, 1, 0.05, 100);
  camera.position.set(2.8, 2.2, 4.8);
  const controls = new OrbitControls(camera, canvas);
  controls.target.set(0, 1.0, 0);
  controls.enableDamping = true;
  controls.update();

  scene.add(new THREE.HemisphereLight(0xd7e7f2, 0x203040, 2.2));
  const key = new THREE.DirectionalLight(0xffe0b5, 3.2);
  key.position.set(-3, 5, 4);
  key.castShadow = true;
  scene.add(key);
  const rim = new THREE.DirectionalLight(0x5da7c5, 1.8);
  rim.position.set(3, 3, -4);
  scene.add(rim);
  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(4, 64),
    new THREE.MeshStandardMaterial({ color: 0x152330, roughness: 0.8 }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.01;
  scene.add(floor);

  const loader = new GLTFLoader();
  let mixer = null;
  let action = null;
  let clip = null;
  let courseSpeaking = false;
  const ranges = {
    idle: [1 / 24, 40 / 24],
    walk: [50 / 24, 90 / 24],
    talk: [100 / 24, 140 / 24],
    lip_flap: [150 / 24, 166 / 24],
  };

  function resize() {
    const rect = canvas.parentElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    renderer.setSize(rect.width, rect.height, false);
    camera.aspect = rect.width / rect.height;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(canvas.parentElement);
  resize();

  function animate() {
    requestAnimationFrame(animate);
    controls.update();
    mixer?.update(1 / 60);
    if (courseSpeaking && action && action.time >= ranges.talk[1]) action.time = ranges.talk[0];
    renderer.render(scene, camera);
  }

  loader
    .loadAsync(runtimeUrl)
    .then((gltf) => {
      scene.add(gltf.scene);
      loading.hidden = true;
      status.textContent = `模型已加载 · ${gltf.scene.children.length} 个场景节点`;
      const animations = gltf.animations || [];
      if (animations.length) {
        mixer = new THREE.AnimationMixer(gltf.scene);
        clip = animations[0];
        action = mixer.clipAction(clip);
        action.play();
        action.paused = true;
        status.textContent = `模型已加载 · ${animations.length} 段动画 · ${gltf.scene.children.length} 个节点`;
      }
      if (new URLSearchParams(location.search).get("mode") === "lesson") {
        window.addEventListener("message", event => {
          if (event.origin !== location.origin || event.source !== window.parent ||
              event.data?.type !== "course-narration" || !action) return;
          courseSpeaking = event.data.playing === true;
          action.time = courseSpeaking ? ranges.talk[0] : ranges.idle[0];
          action.paused = !courseSpeaking;
          status.textContent = courseSpeaking ? "正在播放讲解动作" : "讲解动作已暂停";
        });
        window.parent.postMessage({type: "course-avatar-ready"}, location.origin);
      }
      buttons.forEach((button) => {
        button.addEventListener("click", () => {
          if (!action || !clip) return;
          const range = ranges[button.dataset.humanClip] || [0, clip.duration];
          action.paused = true;
          action.time = Math.min(range[0], clip.duration);
          action.play();
          action.paused = false;
          setTimeout(() => {
            action.paused = true;
            button.blur();
          }, Math.max(800, (range[1] - range[0]) * 1000));
          status.textContent = `播放：${button.textContent}`;
        });
      });
      animate();
    })
    .catch((error) => {
      loading.textContent = `数字人加载失败：${error.message}`;
      status.textContent = "模型未加载，未伪造播放结果";
    });
}

import * as THREE from "three";
import {GLTFLoader} from "three/addons/loaders/GLTFLoader.js";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";

const root = document.querySelector("[data-teaching-model]");
const canvas = root.querySelector("[data-teaching-canvas]");
const status = root.querySelector("[data-model-status]");

async function start() {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: true});
  try {
    const {scene: model, animations} = await new GLTFLoader().loadAsync(root.dataset.teachingModel);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x1c2b3b);
    scene.add(model, new THREE.HemisphereLight(0xf9f4e7, 0x9aa6b1, 2.3));
    const key = new THREE.DirectionalLight(0xfff4d9, 2.0);
    key.position.set(12, 18, 10);
    scene.add(key);
    const camera = new THREE.PerspectiveCamera(43, 1, .01, 300);
    const orbit = new OrbitControls(camera, canvas);
    const bounds = new THREE.Box3().setFromObject(model, true);
    const overall = bounds.getBoundingSphere(new THREE.Sphere());
    const perspective = new THREE.Vector3(1, .72, 1.05).normalize();

    function frame(sphere) {
      const radius = Math.max(sphere.radius, overall.radius * .09);
      const halfFov = THREE.MathUtils.degToRad(camera.fov / 2);
      const viewAngle = Math.min(halfFov, Math.atan(Math.tan(halfFov) * camera.aspect));
      const distance = radius * 1.15 / Math.sin(viewAngle);
      orbit.target.copy(sphere.center);
      camera.position.copy(sphere.center).addScaledVector(perspective, distance);
      camera.near = Math.max(distance / 500, .001);
      camera.far = distance + overall.radius * 20;
      camera.updateProjectionMatrix();
      orbit.maxDistance = overall.radius * 12 + distance;
      orbit.update();
    }

    function resize() {
      const {clientWidth: width, clientHeight: height} = canvas;
      renderer.setSize(width, height, false);
      camera.aspect = Math.max(width, 1) / Math.max(height, 1);
      camera.updateProjectionMatrix();
    }

    const reset = root.querySelector("[data-model-reset]");
    resize();
    frame(overall);
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    status.textContent = "三维展项已就绪。";
    reset.disabled = false;
    reset.addEventListener("click", () => {
      frame(overall);
      status.textContent = "已回到整体视图。";
    });

    for (const button of root.querySelectorAll("[data-model-focus]")) {
      const target = model.getObjectByName(button.dataset.modelFocus);
      if (!target) continue;
      button.disabled = false;
      button.addEventListener("click", () => {
        const targetBounds = new THREE.Box3().setFromObject(target, true);
        frame(targetBounds.getBoundingSphere(new THREE.Sphere()));
        status.textContent = button.textContent.trim();
      });
    }

    const slider = root.querySelector("[data-model-time]");
    const play = root.querySelector("[data-model-play]");
    const clip = animations[0];
    const mixer = new THREE.AnimationMixer(model);
    let action, playing = false, previous = 0;
    if (clip) {
      root.querySelector("[data-model-animation]").hidden = false;
      action = mixer.clipAction(clip).setLoop(THREE.LoopOnce, 1);
      action.clampWhenFinished = true;
      action.play().paused = true;
      play.addEventListener("click", () => {
        if (!playing && action.time >= clip.duration) seek(0);
        setPlaying(!playing);
      });
      root.querySelector("[data-model-restore]").addEventListener("click", () => seek(0));
      slider.addEventListener("input", () => seek(Number(slider.value) * clip.duration / 1000));
      mixer.addEventListener("finished", () => setPlaying(false));
    }

    function setPlaying(state) {
      playing = state;
      action.paused = !state;
      play.textContent = state ? "暂停演示" : "播放演示";
      status.textContent = state ? "正在播放展项演示。" : "展项演示已暂停。";
    }

    function seek(time) {
      setPlaying(false);
      action.time = time;
      mixer.update(0);
      slider.value = Math.round(action.time / clip.duration * 1000);
    }

    renderer.setAnimationLoop(timestamp => {
      if (playing) {
        mixer.update(Math.min(.1, Math.max(0, timestamp - previous) / 1000));
        slider.value = Math.round(action.time / clip.duration * 1000);
      }
      previous = timestamp;
      renderer.render(scene, camera);
    });
    window.addEventListener("pagehide", event => {
      if (event.persisted) return;
      observer.disconnect();
      orbit.dispose();
      renderer.setAnimationLoop(null);
      renderer.dispose();
    }, {once: true});
  } catch (error) {
    renderer.dispose();
    throw error;
  }
}

start().catch(error => {
  status.textContent = "三维展项加载失败，请重新打开资源或检查浏览器的图形支持。";
  console.error(error);
});

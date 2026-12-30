import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { loadVenue } from "./xr-equipment-venue.js";

const info = JSON.parse(document.getElementById("anhui-space-config").textContent);
const root = document.querySelector("[data-topic-space]");
const get = name => root.querySelector(`[data-topic-${name}]`);
const canvas = get("canvas");
const status = get("status");
const form = get("form");
const audio = get("audio");
const animation = get("animation");
const feedback = get("feedback");
const buttons = [...root.querySelectorAll("[data-topic-stop]")];
const passed = new Set(info.passed);
const stopModels = new Map();
const ray = new THREE.Raycaster();
const cursor = new THREE.Vector2();
let active = 0;
let pending = false;
let venue;
let yaw = 0, pitch = -.04, lastFrame = 0;
let drag;
let currentAnimation;
const movement = new Set();
const keys = {ArrowUp:"ahead", ArrowDown:"back", ArrowLeft:"left", ArrowRight:"right",
  w:"ahead", s:"back", a:"left", d:"right"};

function displayProgress() {
  get("progress").textContent = `已完成 ${passed.size} / ${info.stops.length} 个展项任务。`;
}

function look() {
  if (!venue) return;
  venue.camera.rotation.set(pitch, yaw, 0, "YXZ");
}

function free(x, z) {
  const [minX, maxX, minZ, maxZ] = info.bounds;
  if (x < minX || x > maxX || z < minZ || z > maxZ) return false;
  const radius = .25;
  return !info.stops.some(({collision: [left, right, near, far]}) =>
    x > left - radius && x < right + radius && z > near - radius && z < far + radius);
}

function face(x, z) {
  yaw = Math.atan2(venue.camera.position.x - x, venue.camera.position.z - z);
  pitch = -.13;
  look();
}

function visit(index, relocate) {
  const stop = info.stops[index];
  active = index;
  if (relocate && venue) {
    const [x, z] = stop.position;
    const [width, depth] = stop.size;
    const approaches = [
      [x - Math.sign(x) * (width / 2 + 1.55), z + .83],
      [x, z + depth / 2 + 1.55],
    ];
    const approach = approaches.find(([px, pz]) => free(px, pz));
    if (approach) venue.camera.position.set(approach[0], info.spawn[1], approach[1]);
    face(x, z);
  }
  audio.pause();
  audio.hidden = true;
  get("station").hidden = false;
  get("title").textContent = stop.title;
  get("evidence").textContent = stop.evidence;
  get("question").textContent = stop.question;
  feedback.textContent = "";
  animation.hidden = !stopModels.get(index)?.action;
  buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
  get("answers").replaceChildren(...stop.options.map((answer, i) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "radio";
    input.name = "answer";
    input.value = i;
    input.required = true;
    label.append(input, answer);
    return label;
  }));
}

function reset() {
  if (!venue) return;
  venue.camera.position.fromArray(info.spawn);
  face(0, -4.3);
  status.textContent = "已回到入口。";
}

function stopAnimations() {
  if (!currentAnimation) return;
  currentAnimation.action.stop();
  currentAnimation = null;
}

async function loadExhibit(loader, stop, index) {
  const {scene: model, animations} = await loader.loadAsync(stop.model);
  const group = new THREE.Group();
  group.userData.topicStation = index;
  group.add(model);
  model.rotation.y = THREE.MathUtils.degToRad(stop.rotation);
  const bounds = new THREE.Box3().setFromObject(group, true);
  const size = bounds.getSize(new THREE.Vector3());
  const center = bounds.getCenter(new THREE.Vector3());
  if (bounds.isEmpty()) throw new Error("missing exhibit meshes");
  model.position.sub(new THREE.Vector3(center.x, bounds.min.y, center.z));
  const sizeScale = Math.min(stop.size[0] * .72 / (size.x || 1), stop.size[1] * .66 / (size.z || 1), 1.7 / (size.y || 1));
  group.scale.setScalar(sizeScale);
  group.position.set(stop.position[0], .36, stop.position[1]);
  venue.scene.add(group);
  const mixer = new THREE.AnimationMixer(model);
  const action = animations[0] ? mixer.clipAction(animations[0]).setLoop(THREE.LoopOnce, 1) : null;
  stopModels.set(index, {mixer, action, group});
  if (active === index) animation.hidden = !action;
}

function animate(time) {
  if (!venue) return;
  const delta = Math.min(.04, Math.max(0, time - (lastFrame || time)) / 1000);
  lastFrame = time;
  if (movement.size) {
    const dx = Number(movement.has("right")) - Number(movement.has("left"));
    const dz = Number(movement.has("back")) - Number(movement.has("ahead"));
    const length = Math.hypot(dx, dz) || 1;
    const step = 2.7 * delta / length;
    const direction = new THREE.Vector3(dx, 0, dz).applyAxisAngle(THREE.Object3D.DEFAULT_UP, yaw).multiplyScalar(step);
    const pos = venue.camera.position;
    if (free(pos.x + direction.x, pos.z)) pos.x += direction.x;
    if (free(pos.x, pos.z + direction.z)) pos.z += direction.z;
  }
  currentAnimation?.mixer.update(delta);
  canvas.dataset.location = venue.camera.position.toArray().map(value => value.toFixed(3)).join(",");
  venue.render();
  animationFrame = requestAnimationFrame(animate);
}

let animationFrame;
canvas.addEventListener("pointerdown", event => {
  canvas.focus();
  drag = {id: event.pointerId, x: event.clientX, y: event.clientY};
  canvas.setPointerCapture(event.pointerId);
});
canvas.addEventListener("pointermove", event => {
  if (drag?.id !== event.pointerId) return;
  yaw -= (event.clientX - drag.x) * .006;
  pitch = THREE.MathUtils.clamp(pitch - (event.clientY - drag.y) * .006, -.65, .55);
  drag.x = event.clientX;
  drag.y = event.clientY;
  look();
});
["pointerup", "pointercancel", "lostpointercapture"].forEach(name =>
  canvas.addEventListener(name, () => { drag = null; }));
let down;
canvas.addEventListener("pointerdown", event => { down = [event.clientX, event.clientY]; });
canvas.addEventListener("click", event => {
  if (!venue || !down || Math.hypot(down[0] - event.clientX, down[1] - event.clientY) > 7) return;
  const rect = canvas.getBoundingClientRect();
  cursor.set(2 * (event.clientX - rect.x) / rect.width - 1, 1 - 2 * (event.clientY - rect.y) / rect.height);
  ray.setFromCamera(cursor, venue.camera);
  const hit = ray.intersectObjects([venue.model, ...[...stopModels.values()].map(row => row.group)])[0];
  for (let node = hit?.object; node; node = node.parent) {
    const name = /^Station_([123])$/.exec(node.name);
    if (!name && !Number.isInteger(node.userData.topicStation)) continue;
    const index = name ? Number(name[1]) - 1 : node.userData.topicStation;
    stopAnimations();
    visit(index, false);
    break;
  }
});
canvas.addEventListener("keydown", event => {
  const direction = keys[event.key];
  if (!direction) return;
  event.preventDefault();
  movement.add(direction);
});
canvas.addEventListener("keyup", event => movement.delete(keys[event.key]));
canvas.addEventListener("blur", () => movement.clear());
window.addEventListener("blur", () => movement.clear());
for (const button of root.querySelectorAll("[data-topic-move]")) {
  const direction = button.dataset.topicMove;
  button.addEventListener("pointerdown", event => {
    movement.add(direction);
    button.setPointerCapture(event.pointerId);
  });
  ["pointerup", "pointercancel", "lostpointercapture"].forEach(name =>
    button.addEventListener(name, () => movement.delete(direction)));
}

buttons.forEach((button, index) => button.addEventListener("click", () => {
  stopAnimations();
  visit(index, true);
}));
get("reset").addEventListener("click", reset);
get("voice").addEventListener("click", async () => {
  const url = info.stops[active].audio;
  audio.src = url;
  try {
    await audio.play();
    if (info.stops[active].audio === url) audio.hidden = false;
  } catch {
    if (info.stops[active].audio === url) feedback.textContent = "本机语音暂不可用，可阅读讲解文字。";
  }
});
animation.addEventListener("click", () => {
  if (!stopModels.get(active)?.action) return;
  stopAnimations();
  currentAnimation = stopModels.get(active);
  currentAnimation.action.reset().play();
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (pending) return;
  const index = active;
  const params = new FormData(form);
  params.set("station", index);
  pending = true;
  try {
    const response = await fetch(form.action, {method:"POST", body:params});
    if (!response.ok) throw new Error("review failed");
    const data = await response.json();
    for (const value of data.passed) passed.add(value);
    displayProgress();
    if (index === active) feedback.textContent = data.correct
      ? "证据选择正确，已记录。" : "这项证据还不足以回答问题，请对照展项和资料后重试。";
  } catch {
    if (index === active) feedback.textContent = "暂时无法核对答案，请重试。";
  } finally {
    pending = false;
  }
});

window.addEventListener("pagehide", event => {
  cancelAnimationFrame(animationFrame);
  if (event.persisted) return;
  audio.pause();
  const resources = new Set();
  for (const {group, mixer} of stopModels.values()) {
    mixer.stopAllAction();
    group.traverse(node => {
      if (!node.isMesh) return;
      resources.add(node.geometry);
      for (const material of [node.material].flat()) {
        resources.add(material);
        for (const value of Object.values(material)) if (value?.isTexture) resources.add(value);
      }
    });
  }
  for (const resource of resources) resource.dispose();
});
window.addEventListener("pageshow", event => {
  if (event.persisted && venue) animationFrame = requestAnimationFrame(animate);
});

async function start() {
  displayProgress();
  visit(0, false);
  venue = await loadVenue(canvas, info.model);
  reset();
  venue.resize();
  animationFrame = requestAnimationFrame(animate);
  const loader = new GLTFLoader();
  const exhibits = await Promise.allSettled(info.stops.map((stop, index) =>
    stop.model ? loadExhibit(loader, stop, index) : null));
  status.textContent = exhibits.some(result => result.status === "rejected")
    ? "三维空间已加载，部分独立展项暂不可用。" : "三维空间和展项已加载。";
}

start().catch(() => { status.textContent = "三维空间暂时无法加载，可继续阅读资料并完成证据任务。"; });

import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const canvas = document.querySelector("#scene-canvas");
const status = document.querySelector("#load-status");
const selectedName = document.querySelector("#selected-object");
const selectedHelp = document.querySelector("#selected-help");
const renderer = new THREE.WebGLRenderer({
  canvas,
  antialias: true,
  powerPreference: "high-performance",
});
const assetKey =
  new URLSearchParams(window.location.search).get("asset") || "prototype";
const assetCatalog = {
  prototype: {
    url: "../exports/glb/original_ideological_education_hall.glb",
    eyebrow: "SMARTEDU XR · MAYA 资产验证",
    title: "原创思政教育虚拟展厅技术原型",
    description: "验证 Maya 2025 导出模型的比例、层级、材质、坐标和对象拾取能力。",
    notice: "技术原型，不计入正式十套教学场景；当前不提供 VR 播放声明。",
  },
  "se-scene-001": {
    url: "../exports/glb/SE-SCENE-001/SE-SCENE-001-Full.glb",
    eyebrow: "SE-SCENE-001 · 党史教育展馆样片",
    title: "党史教育展馆",
    description: "Maya 2025 实际建模、分块 FBX 导出及 GLB 实时引擎加载验证。",
    notice: "候选正式场景，等待艺术与项目负责人验收；当前不代表 VR 设备端完成。",
  },
  "se-scene-001-v3": {
    url: "../../delivery/3d/SE-SCENE-001-V3-candidate-05/glb/SE-SCENE-001-V3-Full.glb",
    eyebrow: "SE-SCENE-001 · V3 艺术深化候选",
    title: "党史教育展馆 V3",
    description: "原创图文展墙、连续玻璃展柜、书页装置和数字互动区的实时引擎验证。",
    notice: "美术候选版本，等待项目负责人视觉确认；当前不代表 VR 设备端完成。",
  },
};
const selectedAsset = assetCatalog[assetKey] || assetCatalog.prototype;
document.querySelector(".eyebrow").textContent = selectedAsset.eyebrow;
document.querySelector(".viewer-header h1").textContent = selectedAsset.title;
document.querySelector(".viewer-header p:not(.eyebrow)").textContent =
  selectedAsset.description;
document.querySelector(".prototype-note").textContent = selectedAsset.notice;
document.title = `${selectedAsset.title} | SmartEdu XR`;
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;

const scene = new THREE.Scene();
scene.background = new THREE.Color("#0b1926");
scene.fog = new THREE.Fog("#0b1926", 22, 42);

const camera = new THREE.PerspectiveCamera(46, 1, 0.05, 100);
camera.position.set(0, 2.4, 8.5);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 1;
controls.maxDistance = 30;
controls.maxPolarAngle = Math.PI * 0.88;

scene.add(new THREE.HemisphereLight("#c9e4f1", "#1a2020", 1.9));
const keyLight = new THREE.DirectionalLight("#ffe6bd", 2.8);
keyLight.position.set(4, 8, 7);
keyLight.castShadow = true;
scene.add(keyLight);
const fillLight = new THREE.DirectionalLight("#7db6d4", 1.1);
fillLight.position.set(-7, 4, -3);
scene.add(fillLight);

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let model = null;
let selected = null;
let sceneSphere = null;
let ceilingGroup = null;
const originalEmissive = new Map();

function resize() {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  renderer.setSize(width, height, false);
  camera.aspect = width / Math.max(1, height);
  camera.updateProjectionMatrix();
}

function frameCamera(view = "overview") {
  if (!model || !sceneSphere) return;
  const center = sceneSphere.center;
  const radius = sceneSphere.radius;
  const museumScene = assetKey === "se-scene-001" || assetKey === "se-scene-001-v3";
  const views =
    museumScene
      ? {
          overview: new THREE.Vector3(center.x + 18, 17, center.z + 20),
          entrance: new THREE.Vector3(center.x, 2.15, center.z + 22),
          ceiling: new THREE.Vector3(center.x + 18, 23, center.z + 19),
        }
      : {
          overview: new THREE.Vector3(center.x, 3.35, 5.25),
          entrance: new THREE.Vector3(center.x, 1.82, 5.85),
          ceiling: new THREE.Vector3(center.x + Math.min(radius * 0.12, 2.0), 4.35, 4.8),
        };
  if (ceilingGroup) ceilingGroup.visible = view !== "ceiling";
  camera.position.copy(views[view] || views.overview);
  controls.target.set(center.x, 1.65, center.z - (museumScene ? 1.0 : 0.4));
  controls.update();
}

function setStatus(text, type = "") {
  status.textContent = text;
  status.classList.toggle("is-ready", type === "ready");
  status.classList.toggle("is-error", type === "error");
}

function resetSelection() {
  if (selected) {
    const materials = Array.isArray(selected.material)
      ? selected.material
      : [selected.material];
    materials.filter(Boolean).forEach((material) => {
      const original = originalEmissive.get(material.uuid);
      if (original) material.emissive.copy(original);
    });
  }
  selected = null;
  selectedName.textContent = "尚未选择对象";
  selectedHelp.textContent = "单击展品、展板或建筑构件，验证对象级拾取。";
}

function selectMesh(mesh) {
  resetSelection();
  selected = mesh;
  const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  materials.filter(Boolean).forEach((material) => {
    if (!originalEmissive.has(material.uuid) && material.emissive) {
      originalEmissive.set(material.uuid, material.emissive.clone());
    }
    if (material.emissive) material.emissive.set("#5f4a1e");
  });
  selectedName.textContent = mesh.name || mesh.parent?.name || "未命名对象";
  selectedHelp.textContent = `可拾取对象 · ${mesh.geometry?.attributes?.position?.count || 0} 顶点 · 层级 ${mesh.parent?.name || "根节点"}`;
}

canvas.addEventListener("pointerdown", (event) => {
  if (!model) return;
  const bounds = canvas.getBoundingClientRect();
  pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1;
  pointer.y = -((event.clientY - bounds.top) / bounds.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObject(model, true).find((result) => result.object.isMesh);
  if (hit) selectMesh(hit.object);
  else resetSelection();
});

document.querySelectorAll("[data-view]").forEach((button) => {
  button.addEventListener("click", () => frameCamera(button.dataset.view));
});

window.addEventListener("resize", resize);
resize();

new GLTFLoader().load(
  selectedAsset.url,
  (gltf) => {
    model = gltf.scene;
    model.name = model.name || "SMARTEDU_XR_HALL";
    scene.add(model);
    model.updateMatrixWorld(true);
    ceilingGroup =
      model.getObjectByName("GRP_CEILING") ||
      model.getObjectByName("GRP_CEILING_TRANSFORM") ||
      null;

    const box = new THREE.Box3().setFromObject(model);
    sceneSphere = box.getBoundingSphere(new THREE.Sphere());
    let meshes = 0;
    let nodes = 0;
    const materialIds = new Set();
    model.traverse((object) => {
      nodes += 1;
      if (!object.isMesh) return;
      meshes += 1;
      object.castShadow = true;
      object.receiveShadow = true;
      const materials = Array.isArray(object.material) ? object.material : [object.material];
      materials.filter(Boolean).forEach((material) => materialIds.add(material.uuid));
    });

    document.querySelector("#mesh-count").textContent = String(meshes);
    document.querySelector("#node-count").textContent = String(nodes);
    document.querySelector("#material-count").textContent = String(materialIds.size);
    const size = box.getSize(new THREE.Vector3());
    document.querySelector("#scene-size").textContent =
      `${size.x.toFixed(1)} × ${size.y.toFixed(1)} × ${size.z.toFixed(1)} 米`;
    frameCamera("overview");
    setStatus("GLB 已加载 · 可交互", "ready");
    document.body.dataset.modelReady = "true";
    window.__SMARTEDU_MODEL_READY__ = true;
    window.__SMARTEDU_SCENE_STATS__ = {
      meshes,
      nodes,
      materials: materialIds.size,
      bounds: { x: size.x, y: size.y, z: size.z },
    };
  },
  (event) => {
    if (event.total) {
      setStatus(`正在加载三维模型 ${Math.round((event.loaded / event.total) * 100)}%`);
    }
  },
  (error) => {
    console.error(error);
    setStatus("三维模型加载失败", "error");
    selectedHelp.textContent = "请检查 GLB 文件、静态服务路径和浏览器控制台。";
  },
);

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();

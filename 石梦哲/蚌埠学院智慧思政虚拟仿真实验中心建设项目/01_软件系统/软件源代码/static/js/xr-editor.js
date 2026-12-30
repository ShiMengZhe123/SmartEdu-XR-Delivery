import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { clone as cloneSkeleton } from "three/addons/utils/SkeletonUtils.js";
import { createMaterialTinter } from "./xr-material-utils.js";

const root = document.querySelector("[data-scene-editor]");
if (root) {
  initEditor(root);
}

function parseJSONScript(id, fallback) {
  const element = document.getElementById(id);
  if (!element) return fallback;
  try {
    return JSON.parse(element.textContent);
  } catch {
    return fallback;
  }
}

function initEditor(rootElement) {
  const canvas = rootElement.querySelector("[data-scene-canvas]");
  const wrap = rootElement.querySelector("[data-canvas-wrap]");
  const loading = rootElement.querySelector("[data-loading]");
  const toastElement = rootElement.querySelector("[data-toast]");
  const saveState = document.querySelector("[data-save-state]");
  const selectionLabel = rootElement.querySelector("[data-selection-label]");
  const inspector = rootElement.querySelector("[data-inspector-form]");
  const inspectorEmpty = rootElement.querySelector("[data-inspector-empty]");
  const hotspotEditor = rootElement.querySelector("[data-hotspot-editor]");
  const hotspotList = rootElement.querySelector("[data-hotspot-list]");
  const hotspotCount = rootElement.querySelector("[data-hotspot-count]");
  const csrfToken = rootElement.querySelector(
    "[data-csrf-form] input[name=csrfmiddlewaretoken]",
  )?.value;
  const saveUrl = rootElement.dataset.saveUrl;
  let expectedRevision = Number(rootElement.dataset.revision);
  const assets = new Map(
    parseJSONScript("xr-assets-data", []).map((asset) => [Number(asset.id), asset]),
  );
  let definition = parseJSONScript("xr-scene-definition", {
    schema: 1,
    objects: [],
    hotspots: [],
    environment: {},
  });
  definition.objects ??= [];
  definition.hotspots ??= [];
  definition.environment ??= {};

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x071521);
  scene.fog = new THREE.FogExp2(0x071521, 0.012);

  const camera = new THREE.PerspectiveCamera(52, 1, 0.05, 400);
  camera.position.set(14, 10, 18);

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;

  const orbit = new OrbitControls(camera, canvas);
  orbit.target.set(0, 1.5, 0);
  orbit.enableDamping = true;
  orbit.dampingFactor = 0.075;
  orbit.maxPolarAngle = Math.PI * 0.49;
  orbit.minDistance = 1.5;
  orbit.maxDistance = 90;

  const transform = new TransformControls(camera, canvas);
  transform.setSize(0.9);
  transform.setTranslationSnap(0.25);
  transform.setRotationSnap(THREE.MathUtils.degToRad(5));
  scene.add(transform.getHelper());

  const ambient = new THREE.HemisphereLight(0xd7e7f2, 0x3b2d23, 1.75);
  scene.add(ambient);
  const key = new THREE.DirectionalLight(0xfff0d8, 3.2);
  key.position.set(8, 15, 10);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.left = -28;
  key.shadow.camera.right = 28;
  key.shadow.camera.top = 28;
  key.shadow.camera.bottom = -28;
  scene.add(key);
  const fill = new THREE.DirectionalLight(0x8bb8d5, 1.15);
  fill.position.set(-12, 8, -8);
  scene.add(fill);

  const grid = new THREE.GridHelper(60, 120, 0x526f80, 0x233d4c);
  grid.material.opacity = 0.42;
  grid.material.transparent = true;
  grid.position.y = -0.015;
  scene.add(grid);

  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const gltfCache = new Map();
  const instances = new Map();
  const hotspotMeshes = new Map();
  let selectedId = null;
  let selectedHotspotId = null;
  let mode = "translate";
  let history = [];
  let historyIndex = -1;
  let transformStart = null;
  let pointerDownPoint = null;
  let toastTimer = null;

  const loader = new GLTFLoader();
  const setMaterialColor = createMaterialTinter(THREE);

  function cloneDefinition() {
    return JSON.parse(JSON.stringify(definition));
  }

  function commitHistory() {
    const snapshot = cloneDefinition();
    const serialized = JSON.stringify(snapshot);
    if (history[historyIndex] === serialized) return;
    history = history.slice(0, historyIndex + 1);
    history.push(serialized);
    historyIndex = history.length - 1;
    if (history.length > 80) {
      history.shift();
      historyIndex -= 1;
    }
    markChanged();
  }

  function applyHistory(snapshot) {
    definition = JSON.parse(snapshot);
    rebuildAllObjects();
    renderHotspots();
    selectObject(null);
    selectHotspot(null);
    markChanged();
  }

  function undo() {
    if (historyIndex <= 0) return;
    historyIndex -= 1;
    applyHistory(history[historyIndex]);
  }

  function redo() {
    if (historyIndex >= history.length - 1) return;
    historyIndex += 1;
    applyHistory(history[historyIndex]);
  }

  function markChanged() {
    if (saveState) saveState.textContent = "有未保存修改";
  }

  function toast(message, isError = false) {
    clearTimeout(toastTimer);
    toastElement.textContent = message;
    toastElement.classList.toggle("is-error", isError);
    toastElement.classList.add("is-visible");
    toastTimer = setTimeout(() => {
      toastElement.classList.remove("is-visible");
    }, 3200);
  }

  function createObjectId() {
    return `object-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
  }

  function getObjectData(id) {
    return definition.objects.find((item) => item.id === id);
  }

  async function loadAsset(assetId) {
    const numericId = Number(assetId);
    if (gltfCache.has(numericId)) return gltfCache.get(numericId);
    const asset = assets.get(numericId);
    if (!asset) throw new Error("素材不存在或无权读取。");
    const promise = loader.loadAsync(asset.runtime_url);
    gltfCache.set(numericId, promise);
    try {
      const gltf = await promise;
      gltfCache.set(numericId, gltf);
      return gltf;
    } catch (error) {
      gltfCache.delete(numericId);
      throw error;
    }
  }

  async function buildObject(item) {
    const wrapper = new THREE.Group();
    wrapper.name = item.name;
    wrapper.userData.instanceId = item.id;
    wrapper.userData.assetId = item.asset_id;
    const gltf = await loadAsset(item.asset_id);
    const model = cloneSkeleton(gltf.scene);
    model.traverse((child) => {
      if (!child.isMesh) return;
      child.castShadow = true;
      child.receiveShadow = true;
      child.userData.instanceId = item.id;
    });
    setMaterialColor(model, item.material_color || "#ffffff");
    wrapper.add(model);
    wrapper.position.fromArray(item.transform.position);
    wrapper.rotation.set(
      ...item.transform.rotation.map((value) => THREE.MathUtils.degToRad(value)),
    );
    wrapper.scale.fromArray(item.transform.scale);
    wrapper.visible = item.visible !== false;
    return wrapper;
  }

  async function rebuildAllObjects() {
    for (const object of instances.values()) scene.remove(object);
    instances.clear();
    transform.detach();
    await Promise.all(
      definition.objects.map(async (item) => {
        try {
          const object = await buildObject(item);
          instances.set(item.id, object);
          scene.add(object);
        } catch (error) {
          toast(`素材“${item.name}”加载失败：${error.message}`, true);
        }
      }),
    );
  }

  function selectObject(id) {
    selectedId = id;
    const object = id ? instances.get(id) : null;
    if (!object) {
      transform.detach();
      inspector.hidden = true;
      inspectorEmpty.hidden = false;
      selectionLabel.textContent = "未选择对象";
      rootElement.querySelector("[data-object-id]").textContent = "无选中对象";
      return;
    }
    transform.attach(object);
    inspector.hidden = false;
    inspectorEmpty.hidden = true;
    selectionLabel.textContent = object.name;
    rootElement.querySelector("[data-object-id]").textContent = id;
    syncInspector();
  }

  function dataForPosition() {
    const data = getObjectData(selectedId);
    if (!data) return null;
    const object = instances.get(selectedId);
    const previous = data.transform.position.slice();
    const next = object.position.toArray().map((value) => round(value));
    const delta = next.map((value, index) => round(value - previous[index]));
    data.transform.position = next;
    data.transform.rotation = [
      THREE.MathUtils.radToDeg(object.rotation.x),
      THREE.MathUtils.radToDeg(object.rotation.y),
      THREE.MathUtils.radToDeg(object.rotation.z),
    ].map((value) => round(value));
    data.transform.scale = object.scale.toArray().map((value) => round(value));
    data.name = object.name;
    if (delta.some((value) => value !== 0)) {
      definition.hotspots.forEach((hotspot) => {
        if (hotspot.owner_object_id !== data.id) return;
        hotspot.position = hotspot.position.map(
          (value, index) => round(Number(value) + delta[index]),
        );
      });
      renderHotspots();
    }
    return data;
  }

  function round(value) {
    return Math.round(Number(value) * 10000) / 10000;
  }

  function syncInspector() {
    const data = getObjectData(selectedId);
    if (!data) return;
    inspector.querySelector("[data-property=name]").value = data.name;
    inspector.querySelector("[data-property=material_color]").value =
      data.material_color || "#ffffff";
    inspector.querySelector("[data-property=visible]").checked =
      data.visible !== false;
    inspector.querySelectorAll("[data-transform]").forEach((input) => {
      const type = input.dataset.transform;
      const axis = Number(input.dataset.axis);
      input.value = round(data.transform[type][axis]);
    });
  }

  function updateObjectFromInspector(input) {
    const data = dataForPosition();
    const object = instances.get(selectedId);
    if (!data || !object) return;
    if (input.dataset.property === "name") {
      data.name = input.value.trim().slice(0, 120) || data.id;
      object.name = data.name;
      selectionLabel.textContent = data.name;
    } else if (input.dataset.property === "material_color") {
      data.material_color = input.value;
      setMaterialColor(object, input.value);
    } else if (input.dataset.property === "visible") {
      data.visible = input.checked;
      object.visible = input.checked;
    } else if (input.dataset.transform) {
      const type = input.dataset.transform;
      const axis = Number(input.dataset.axis);
      let value = Number(input.value);
      if (!Number.isFinite(value)) return;
      if (type === "scale") value = Math.max(0.01, Math.min(100, value));
      if (type === "rotation") {
        object.rotation[["x", "y", "z"][axis]] = THREE.MathUtils.degToRad(value);
      } else {
        object[type][["x", "y", "z"][axis]] = value;
      }
      dataForPosition();
    }
    commitHistory();
  }

  function hitObject(event) {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects([...instances.values()], true);
    for (const hit of hits) {
      let current = hit.object;
      while (current) {
        if (current.userData.instanceId) return instances.get(current.userData.instanceId);
        current = current.parent;
      }
    }
    return null;
  }

  function dropPosition(event) {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const point = new THREE.Vector3();
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    return raycaster.ray.intersectPlane(plane, point) ? point : new THREE.Vector3();
  }

  async function addAsset(assetId, point = new THREE.Vector3()) {
    const asset = assets.get(Number(assetId));
    if (!asset) {
      toast("无法添加该素材。", true);
      return;
    }
    const conflict = assetConflictMessage(asset);
    if (conflict) {
      toast(conflict, true);
      return;
    }
    const origin = Array.isArray(asset.origin) && asset.origin.length === 3
      ? asset.origin.map(Number)
      : [0, 0, 0];
    const collisionProxies = (asset.collision_proxies || []).map((proxy) => ({
      ...proxy,
      position: proxy.position.map(
        (value, index) => round(Number(value) - origin[index]),
      ),
    }));
    const item = {
      id: createObjectId(),
      name: `${asset.name} ${definition.objects.length + 1}`,
      asset_id: asset.id,
      transform: {
        position: [round(point.x), round(Math.max(0, point.y)), round(point.z)],
        rotation: [0, 0, 0],
        scale: [1, 1, 1],
      },
      material_color: "#ffffff",
      visible: true,
      collision_proxies: collisionProxies,
    };
    definition.objects.push(item);
    try {
      const object = await buildObject(item);
      instances.set(item.id, object);
      scene.add(object);
      (asset.hotspots || []).forEach((hotspot) => {
        definition.hotspots.push({
          ...hotspot,
          id: `hotspot-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
          position: hotspot.position.map(
            (value, index) => round(Number(value) - origin[index] + point.getComponent(index)),
          ),
          owner_object_id: item.id,
        });
      });
      renderHotspots();
      selectObject(item.id);
      commitHistory();
      toast(`已添加“${asset.name}”。`);
    } catch (error) {
      definition.objects = definition.objects.filter((entry) => entry.id !== item.id);
      toast(`素材添加失败：${error.message}`, true);
    }
  }

  function assetConflictMessage(asset) {
    const selectedAssets = definition.objects
      .map((item) => assets.get(Number(item.asset_id)))
      .filter(Boolean);
    const slugs = new Set(selectedAssets.map((item) => item.slug));
    const ownConflicts = new Set(asset.conflict_slugs || []);
    if ([...ownConflicts].some((slug) => slugs.has(slug))) {
      return `该素材与当前场景中的互斥资产不能同时使用。`;
    }
    if (selectedAssets.some((item) =>
      (item.conflict_slugs || []).includes(asset.slug)
    )) {
      return `当前场景中的组合资产已包含该素材。`;
    }
    if (
      asset.composition_mode === "full" &&
      selectedAssets.some(
        (item) =>
          item.source_scene_id &&
          item.source_scene_id === asset.source_scene_id,
      )
    ) {
      return "完整场景不能与同场景的拆分资产重复叠加。";
    }
    if (
      selectedAssets.some((item) => item.composition_mode === "full") &&
      asset.slug !== "smartedu-classroom-guide" &&
      asset.composition_mode !== "full"
    ) {
      return "当前场景已使用完整场景，请先删除完整场景再添加拆分资产。";
    }
    if (
      asset.composition_mode !== "component" &&
      selectedAssets.some((item) => item.slug === asset.slug)
    ) {
      return "该组合资产已在场景中，不能重复添加。";
    }
    return "";
  }

  function duplicateSelected() {
    const data = getObjectData(selectedId);
    if (!data) return;
    const duplicate = JSON.parse(JSON.stringify(data));
    duplicate.id = createObjectId();
    duplicate.name = `${data.name} 副本`;
    duplicate.transform.position[0] += 0.5;
    duplicate.transform.position[2] += 0.5;
    definition.objects.push(duplicate);
    buildObject(duplicate).then((object) => {
      instances.set(duplicate.id, object);
      scene.add(object);
      selectObject(duplicate.id);
      commitHistory();
    });
  }

  function deleteSelected() {
    if (!selectedId || selectedId === "base-scene") {
      toast("基础场景不能删除。", true);
      return;
    }
    scene.remove(instances.get(selectedId));
    instances.delete(selectedId);
    definition.objects = definition.objects.filter((item) => item.id !== selectedId);
    definition.hotspots = definition.hotspots.filter(
      (hotspot) => hotspot.owner_object_id !== selectedId,
    );
    selectObject(null);
    commitHistory();
  }

  function snapToWall() {
    const enabled = rootElement.querySelector("[data-wall-snap]").checked;
    const object = instances.get(selectedId);
    const base = instances.get("base-scene") || [...instances.values()][0];
    if (!enabled || !object || !base || object === base) return;
    const baseBox = new THREE.Box3().setFromObject(base);
    const objectBox = new THREE.Box3().setFromObject(object);
    const size = objectBox.getSize(new THREE.Vector3());
    const candidates = [
      { axis: "x", value: baseBox.min.x + size.x / 2 },
      { axis: "x", value: baseBox.max.x - size.x / 2 },
      { axis: "z", value: baseBox.min.z + size.z / 2 },
      { axis: "z", value: baseBox.max.z - size.z / 2 },
    ];
    candidates.sort(
      (a, b) => Math.abs(object.position[a.axis] - a.value) -
        Math.abs(object.position[b.axis] - b.value),
    );
    const wall = candidates[0];
    object.position[wall.axis] = wall.value;
    dataForPosition();
    transform.detach();
    transform.attach(object);
    toast("对象已贴合最近的场景墙面。");
  }

  function focusSelected() {
    const object = instances.get(selectedId);
    if (!object) return;
    const box = new THREE.Box3().setFromObject(object);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const distance = Math.max(2, Math.max(size.x, size.y, size.z) * 2.2);
    orbit.target.copy(center);
    camera.position.copy(center).add(new THREE.Vector3(distance, distance * 0.7, distance));
    orbit.update();
  }

  function resetCamera() {
    camera.position.set(14, 10, 18);
    orbit.target.set(0, 1.5, 0);
    orbit.update();
  }

  function addHotspot() {
    const object = instances.get(selectedId);
    const position = object
      ? object.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 1.2, 0))
      : orbit.target.clone();
    const hotspot = {
      id: `hotspot-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
      label: `教学热点 ${definition.hotspots.length + 1}`,
      position: position.toArray().map(round),
      content: "请在右侧填写该热点的教学内容。",
      target_url: "",
      owner_object_id: selectedId || "",
    };
    definition.hotspots.push(hotspot);
    renderHotspots();
    selectHotspot(hotspot.id);
    commitHistory();
  }

  function hotspotGroup(id) {
    return scene.getObjectByName(`hotspot-${id}`);
  }

  const guidePicker = rootElement.querySelector("[data-guide-pick]");
  const guideAdd = rootElement.querySelector("[data-guide-add]");
  const guideOrder = rootElement.querySelector("[data-guide-order]");
  const guideLeader = rootElement.querySelector("[data-guide-leader]");

  function updateGuideRoute(route) {
    definition.guide_route = route;
    if (!route.length) definition.guide_leader = "";
    renderGuideRoute();
    commitHistory();
  }

  function renderGuideRoute() {
    const stops = new Map(definition.hotspots.map(hotspot => [hotspot.id, hotspot]));
    const route = definition.guide_route || [];
    const eligible = definition.hotspots.filter(hotspot => {
      const owner = definition.objects.find(object => object.id === hotspot.owner_object_id);
      return owner?.visible !== false && assets.get(owner?.asset_id)?.slug === "smartedu-classroom-guide"
        && hotspot.animation_id === "guide-talk" && hotspot.content.trim().length > 0
        && hotspot.content.trim().length <= 1200 && !route.includes(hotspot.id);
    });
    const selected = guidePicker.value;
    guidePicker.replaceChildren(...eligible.map(hotspot => new Option(hotspot.label, hotspot.id)));
    if (eligible.some(hotspot => hotspot.id === selected)) guidePicker.value = selected;
    guideAdd.disabled = !eligible.length || route.length >= 24;
    const guides = definition.objects.filter(object => object.visible !== false
      && assets.get(object.asset_id)?.slug === "smartedu-classroom-guide");
    guideLeader.replaceChildren(new Option("原位依次讲解", ""),
      ...guides.map(object => new Option(object.name, object.id)));
    const leader = definition.guide_leader || "";
    if (leader && !guides.some(object => object.id === leader)) {
      guideLeader.add(new Option("原带路讲解员已不可用", leader));
    }
    guideLeader.value = leader;
    guideLeader.disabled = !route.length;
    guideOrder.replaceChildren(...route.map((key, index) => {
      const row = document.createElement("li");
      row.append(stops.get(key)?.label || "已删除的讲解点");
      for (const [label, destination] of [["上移", index - 1], ["下移", index + 1], ["移出", null]]) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.disabled = destination !== null && (destination < 0 || destination >= route.length);
        button.addEventListener("click", () => {
          const next = route.slice();
          next.splice(index, 1);
          if (destination !== null) next.splice(destination, 0, key);
          updateGuideRoute(next);
        });
        row.append(button);
      }
      return row;
    }));
  }

  guideAdd.addEventListener("click", () => {
    if (guidePicker.value) updateGuideRoute([...(definition.guide_route || []), guidePicker.value]);
  });
  guideLeader.addEventListener("change", () => {
    definition.guide_leader = guideLeader.value;
    commitHistory();
  });

  function renderHotspots() {
    renderGuideRoute();
    for (const mesh of hotspotMeshes.values()) scene.remove(mesh);
    hotspotMeshes.clear();
    definition.hotspots.forEach((item, index) => {
      const marker = new THREE.Group();
      marker.name = `hotspot-${item.id}`;
      marker.userData.hotspotId = item.id;
      marker.position.fromArray(item.position);
      const orb = new THREE.Mesh(
        new THREE.SphereGeometry(0.08, 20, 20),
        new THREE.MeshStandardMaterial({
          color: 0xd3b36e,
          emissive: 0x6b4c17,
          emissiveIntensity: 0.9,
          roughness: 0.28,
        }),
      );
      orb.userData.hotspotId = item.id;
      marker.add(orb);
      const stem = new THREE.Mesh(
        new THREE.CylinderGeometry(0.018, 0.018, 0.38, 10),
        new THREE.MeshStandardMaterial({ color: 0xd3b36e, roughness: 0.4 }),
      );
      stem.position.y = -0.23;
      marker.add(stem);
      marker.userData.order = index + 1;
      hotspotMeshes.set(item.id, marker);
      scene.add(marker);
    });
    hotspotCount.textContent = `${definition.hotspots.length} 个`;
    hotspotList.replaceChildren(
      ...definition.hotspots.map((item) => {
        const li = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = item.label;
        button.addEventListener("click", () => selectHotspot(item.id));
        li.append(button);
        return li;
      }),
    );
  }

  const hotspotResource = hotspotEditor.querySelector("[data-hotspot-resource]");
  const mediaEvent = hotspotEditor.querySelector("[data-hotspot-media-event]");
  const mediaRadius = hotspotEditor.querySelector("[data-hotspot-media-radius]");
  const mediaPractice = hotspotEditor.querySelector("[data-hotspot-media-practice]");
  const mediaActions = [...hotspotEditor.querySelectorAll("[data-hotspot-media-action]")];
  function refreshMediaFields() {
    mediaEvent.disabled = !hotspotResource.value;
    mediaRadius.disabled = !hotspotResource.value || !["near", "enter", "leave"].includes(mediaEvent.value);
    mediaPractice.disabled = !hotspotResource.value || mediaEvent.value !== "complete";
    for (const action of mediaActions) action.disabled = !hotspotResource.value;
  }
  function updateResource() {
    const hotspot = definition.hotspots.find(item => item.id === selectedHotspotId);
    if (!hotspot) return;
    if (hotspotResource.value) {
      hotspot.resource_id = Number(hotspotResource.value);
      hotspot.media_event = mediaEvent.value;
      hotspot.media_radius = mediaRadius.valueAsNumber || 3;
      hotspot.media_practice = mediaPractice.value;
      const actions = mediaActions.map(input => input.value).filter(Boolean);
      if (actions.length) hotspot.media_sequence = actions;
      else delete hotspot.media_sequence;
    } else {
      delete hotspot.resource_id;
      delete hotspot.media_event;
      delete hotspot.media_radius;
      delete hotspot.media_practice;
      delete hotspot.media_sequence;
    }
    refreshMediaFields();
    commitHistory();
  }
  for (const input of [hotspotResource, mediaEvent, mediaRadius, mediaPractice, ...mediaActions]) {
    input.addEventListener("change", updateResource);
  }

  const motionBind = {
    object: hotspotEditor.querySelector("[data-motion-bind-object]"),
    clip: hotspotEditor.querySelector("[data-motion-bind-clip]"),
    trigger: hotspotEditor.querySelector("[data-motion-bind-trigger]"),
    note: hotspotEditor.querySelector("[data-motion-bind-note]"),
  };

  function populateMotionClips(hotspot) {
    const item = definition.objects.find(object => object.id === motionBind.object.value);
    const clips = assets.get(Number(item?.asset_id))?.animation_clips || [];
    motionBind.clip.replaceChildren(new Option("未绑定动画", ""),
      ...clips.map(clip => new Option(clip.title, clip.id)));
    motionBind.clip.value = hotspot.animation_id || "";
    motionBind.trigger.disabled = !motionBind.clip.value;
    motionBind.note.disabled = !motionBind.clip.value;
  }

  function updateMotionBinding(event) {
    const hotspot = definition.hotspots.find(item => item.id === selectedHotspotId);
    if (!hotspot) return;
    if (event.target === motionBind.object) {
      delete hotspot.animation_id;
      hotspot.owner_object_id = motionBind.object.value;
      populateMotionClips(hotspot);
    }
    if (motionBind.clip.value) {
      hotspot.animation_id = motionBind.clip.value;
      hotspot.animation_trigger = motionBind.trigger.value;
      hotspot.animation_note = motionBind.note.value;
    } else {
      delete hotspot.animation_id;
      delete hotspot.animation_trigger;
      delete hotspot.animation_note;
    }
    motionBind.trigger.disabled = !hotspot.animation_id;
    motionBind.note.disabled = !hotspot.animation_id;
    commitHistory();
  }
  for (const control of Object.values(motionBind)) {
    control.addEventListener("change", updateMotionBinding);
  }

  function selectHotspot(id) {
    selectedHotspotId = id;
    const hotspot = definition.hotspots.find((item) => item.id === id);
    hotspotEditor.hidden = !hotspot;
    if (!hotspot) return;
    hotspotEditor.querySelector("[data-hotspot=label]").value = hotspot.label;
    hotspotEditor.querySelector("[data-hotspot=content]").value = hotspot.content;
    motionBind.object.replaceChildren(new Option("未关联对象", ""),
      ...definition.objects.map(item => new Option(item.name, item.id)));
    hotspotResource.value = hotspot.resource_id || "";
    mediaEvent.value = hotspot.media_event || "click";
    mediaRadius.value = hotspot.media_radius || 3;
    mediaPractice.value = hotspot.media_practice || "";
    for (const [index, action] of mediaActions.entries()) action.value = hotspot.media_sequence?.[index] || "";
    refreshMediaFields();
    motionBind.object.value = hotspot.owner_object_id || "";
    motionBind.trigger.value = hotspot.animation_trigger || "select";
    motionBind.note.value = hotspot.animation_note || "";
    populateMotionClips(hotspot);
  }

  function deleteHotspot() {
    if (!selectedHotspotId) return;
    definition.hotspots = definition.hotspots.filter(
      (item) => item.id !== selectedHotspotId,
    );
    selectHotspot(null);
    renderHotspots();
    commitHistory();
  }

  function updateHotspot(input) {
    const hotspot = definition.hotspots.find((item) => item.id === selectedHotspotId);
    if (!hotspot) return;
    hotspot[input.dataset.hotspot] = input.value;
    renderHotspots();
    markChanged();
  }

  async function saveScene() {
    dataForPosition();
    definition.environment.camera = {
      position: camera.position.toArray().map(round),
      target: orbit.target.toArray().map(round),
    };
    const liveColliders = [];
    definition.objects.forEach((item) => {
      const proxies = Array.isArray(item.collision_proxies)
        ? item.collision_proxies
        : [];
      const position = item.transform.position;
      const rotation = item.transform.rotation.map(
        (value) => THREE.MathUtils.degToRad(Number(value)),
      );
      const scale = item.transform.scale;
      const cos = Math.cos(rotation[1]);
      const sin = Math.sin(rotation[1]);
      proxies.forEach((proxy) => {
        const local = proxy.position.map(Number);
        liveColliders.push({
          name: `${item.id}-${proxy.name || "collider"}`,
          size: [
            round(Number(proxy.size[0]) * Math.abs(scale[0])),
            round(Number(proxy.size[1]) * Math.abs(scale[1])),
            round(Number(proxy.size[2]) * Math.abs(scale[2])),
          ],
          position: [
            round(position[0] + local[0] * cos + local[2] * sin),
            round(position[1] + local[1]),
            round(position[2] - local[0] * sin + local[2] * cos),
          ],
        });
      });
    });
    if (liveColliders.length) {
      definition.environment.collision_proxies = liveColliders;
    }
    const buttons = rootElement.querySelectorAll("[data-action=save]");
    buttons.forEach((button) => {
      button.disabled = true;
    });
    if (saveState) saveState.textContent = "正在保存…";
    try {
      const response = await fetch(saveUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify({
          definition,
          expected_revision: expectedRevision,
        }),
      });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.message || "保存失败。");
      definition = result.definition;
      expectedRevision = result.revision;
      if (saveState) saveState.textContent = `已保存 V${result.revision}`;
      toast(`场景已保存为 V${result.revision}。`);
    } catch (error) {
      if (saveState) saveState.textContent = "保存失败";
      toast(error.message, true);
    } finally {
      buttons.forEach((button) => {
        button.disabled = false;
      });
    }
  }

  transform.addEventListener("dragging-changed", (event) => {
    orbit.enabled = !event.value;
    if (event.value) {
      transformStart = dataForPosition()
        ? JSON.stringify({ definition })
        : null;
    } else if (transformStart) {
      snapToWall();
      dataForPosition();
      commitHistory();
      transformStart = null;
    }
  });
  transform.addEventListener("objectChange", () => {
    dataForPosition();
    syncInspector();
  });

  rootElement.querySelectorAll("[data-mode]").forEach((button) => {
    button.addEventListener("click", () => {
      mode = button.dataset.mode;
      transform.setMode(mode);
      rootElement.querySelectorAll("[data-mode]").forEach((item) => {
        item.classList.toggle("is-active", item === button);
      });
    });
  });

  rootElement.querySelector("[data-grid-snap]").addEventListener("change", (event) => {
    transform.setTranslationSnap(event.target.checked ? 0.25 : null);
  });

  rootElement.querySelectorAll("[data-action]").forEach((button) => {
    button.addEventListener("click", () => {
      const action = button.dataset.action;
      if (action === "undo") undo();
      else if (action === "redo") redo();
      else if (action === "duplicate") duplicateSelected();
      else if (action === "delete") deleteSelected();
      else if (action === "focus") focusSelected();
      else if (action === "reset-camera") resetCamera();
      else if (action === "add-hotspot") addHotspot();
      else if (action === "delete-hotspot") deleteHotspot();
    });
  });

  document.querySelectorAll("[data-action=save]").forEach((button) => {
    button.addEventListener("click", saveScene);
  });

  rootElement.querySelectorAll("[data-asset-item], [data-asset-id]").forEach((button) => {
    button.addEventListener("dragstart", (event) => {
      event.dataTransfer.setData("text/xr-asset", button.dataset.assetId);
      event.dataTransfer.effectAllowed = "copy";
    });
    button.addEventListener("click", () => addAsset(button.dataset.assetId));
  });

  rootElement.querySelector("[data-asset-search]").addEventListener("input", (event) => {
    const query = event.target.value.trim().toLowerCase();
    rootElement.querySelectorAll("[data-asset-search-text]").forEach((item) => {
      item.hidden = query && !item.dataset.assetSearchText.toLowerCase().includes(query);
    });
  });

  wrap.addEventListener("dragover", (event) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
  });
  wrap.addEventListener("drop", (event) => {
    event.preventDefault();
    const assetId = event.dataTransfer.getData("text/xr-asset");
    if (assetId) addAsset(assetId, dropPosition(event));
  });

  canvas.addEventListener("pointerdown", (event) => {
    pointerDownPoint = { x: event.clientX, y: event.clientY };
  });
  canvas.addEventListener("pointerup", (event) => {
    if (!pointerDownPoint) return;
    const moved = Math.hypot(
      event.clientX - pointerDownPoint.x,
      event.clientY - pointerDownPoint.y,
    );
    pointerDownPoint = null;
    if (moved > 4) return;
    const hit = hitObject(event);
    if (hit) {
      selectObject(hit.userData.instanceId);
      return;
    }
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hotspotHit = raycaster.intersectObjects([...hotspotMeshes.values()], true)[0];
    if (hotspotHit) {
      let current = hotspotHit.object;
      while (current && !current.userData.hotspotId) current = current.parent;
      if (current) selectHotspot(current.userData.hotspotId);
    } else {
      selectObject(null);
    }
  });

  inspector.addEventListener("change", (event) => {
    if (event.target.matches("input")) updateObjectFromInspector(event.target);
  });
  hotspotEditor.addEventListener("input", (event) => {
    if (event.target.matches("[data-hotspot]")) updateHotspot(event.target);
  });

  document.addEventListener("keydown", (event) => {
    const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(event.target.tagName);
    if (typing) return;
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
      event.preventDefault();
      event.shiftKey ? redo() : undo();
    } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "d") {
      event.preventDefault();
      duplicateSelected();
    } else if (event.key === "Delete" || event.key === "Backspace") {
      event.preventDefault();
      deleteSelected();
    }
  });

  const resizeObserver = new ResizeObserver(() => {
    const rect = wrap.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    renderer.setSize(rect.width, rect.height, false);
    camera.aspect = rect.width / rect.height;
    camera.updateProjectionMatrix();
  });
  resizeObserver.observe(wrap);

  function animate() {
    requestAnimationFrame(animate);
    orbit.update();
    for (const [index, marker] of [...hotspotMeshes.values()].entries()) {
      marker.rotation.y += 0.003 + index * 0.0001;
    }
    renderer.render(scene, camera);
  }

  async function start() {
    renderHotspots();
    const initialCamera = definition.environment.camera;
    if (initialCamera?.position && initialCamera?.target) {
      camera.position.fromArray(initialCamera.position);
      orbit.target.fromArray(initialCamera.target);
      orbit.update();
    }
    await rebuildAllObjects();
    history = [JSON.stringify(definition)];
    historyIndex = 0;
    loading.hidden = true;
    animate();
  }

  start().catch((error) => {
    loading.innerHTML = `<strong>场景加载失败</strong><small>${escapeHTML(error.message)}</small>`;
    toast(`场景加载失败：${error.message}`, true);
  });
}

function escapeHTML(value) {
  const node = document.createElement("span");
  node.textContent = String(value);
  return node.innerHTML;
}

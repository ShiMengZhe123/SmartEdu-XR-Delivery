import { Frustum, Matrix4 } from "three";

const LIMIT = 420;
const KEY = "smartedu-render-diagnostics";
const guides = /court.*dh|guide|narrator|讲解员/i;

export function mountRenderDiagnostics(root, canvas, renderer) {
  const params = new URLSearchParams(location.search);
  if (params.get("xrdiag") !== "1") return null;
  const watched = (params.get("xrwatch") || "").trim().toLowerCase().slice(0, 100);
  const objects = [];
  const wrappers = new Map();
  const records = [];
  const projection = new Matrix4();
  const frustum = new Frustum();
  let last = 0;
  let frameStart = 0;
  const form = document.createElement("div");
  form.className = "xr-room-panel";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "button button-secondary";
  button.textContent = "导出本地渲染诊断";
  form.append(button);
  root.querySelector(".xr-player-guide").prepend(form);

  function record(kind, data) {
    if (records.length >= LIMIT) records.shift();
    records.push({elapsedMs: Math.round(performance.now()), kind, ...data});
  }

  function vector(value) { return value.toArray().map(number => Number(number.toFixed(3))); }
  function snapshot() {
    return {scene: location.pathname, watched: watched || "讲解员与部分网格", records};
  }
  function persist() {
    try { sessionStorage.setItem(KEY, JSON.stringify(snapshot())); } catch {}
  }
  button.addEventListener("click", () => {
    let previous = null;
    try { previous = JSON.parse(sessionStorage.getItem(KEY)); } catch {}
    const url = URL.createObjectURL(new Blob([JSON.stringify({current: snapshot(), previous}, null, 2)],
      {type: "application/json"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "场馆渲染诊断.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  canvas.addEventListener("webglcontextlost", () => { record("context-lost", {}); persist(); });
  canvas.addEventListener("webglcontextrestored", () => record("context-restored", {}));

  return {
    record,
    add(id, wrapper) {
      wrappers.set(id, wrapper);
      const meshes = [];
      wrapper.traverse(node => { if (node.isMesh) meshes.push(node); });
      const matches = watched ? meshes.filter(mesh => mesh.name.toLowerCase().includes(watched))
        : meshes.filter(mesh => guides.test(mesh.name));
      for (const mesh of matches.concat(meshes.slice(0, watched ? 0 : 4))) {
        if (objects.length >= 48 || objects.some(entry => entry.mesh === mesh)) continue;
        const entry = {id, mesh, submitted: 0};
        objects.push(entry);
        const native = mesh.onAfterRender;
        mesh.onAfterRender = function (...args) {
          entry.submitted = frameStart;
          return native.apply(this, args);
        };
        entry.restore = () => { mesh.onAfterRender = native; };
      }
      record("object-loaded", {id, meshCount: meshes.length, visible: wrapper.visible});
    },
    beforeDraw() { frameStart++; },
    afterDraw(now, camera, motion) {
      if (now - last < 300) return;
      last = now;
      projection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(projection);
      const changes = [];
      for (const entry of objects) {
        const {mesh} = entry;
        let visible = true;
        for (let node = mesh; node; node = node.parent) visible &&= node.visible;
        const sphere = mesh.boundingSphere ?? mesh.geometry?.boundingSphere;
        const box = mesh.boundingBox ?? mesh.geometry?.boundingBox;
        const state = {
          id: entry.id, node: mesh.name, visible, frustumCulled: mesh.frustumCulled,
          inFrustum: sphere ? frustum.intersectsObject(mesh) : null,
          drawn: entry.submitted === frameStart, attached: Boolean(mesh.parent),
          sphere: sphere ? {center: vector(sphere.center), radius: Number(sphere.radius.toFixed(3))} : null,
          box: box ? {min: vector(box.min), max: vector(box.max)} : null,
        };
        const flag = JSON.stringify([state.visible, state.frustumCulled, state.inFrustum, state.drawn, state.attached]);
        if (flag !== entry.flag) changes.push(state);
        entry.flag = flag;
      }
      record("frame", {
        camera: {position: vector(camera.position), rotation: vector(camera.quaternion), near: camera.near, far: camera.far},
        quality: {pixelRatio: renderer.getPixelRatio(), shadows: renderer.shadowMap.enabled, width: canvas.width, height: canvas.height},
        drawCalls: renderer.info.render.calls, geometries: renderer.info.memory.geometries,
        textures: renderer.info.memory.textures,
        animation: motion.active ? {key: motion.active.key, status: motion.active.status,
          seconds: Number(motion.active.action.time.toFixed(2)), globallyPaused: motion.paused} : null,
        changes,
        selectedObjects: watched ? [...new Set(objects.map(entry => entry.id))].map(id => {
          const wrapper = wrappers.get(id);
          return {id, position: vector(wrapper.position), heading: Number(wrapper.rotation.y.toFixed(3))};
        }) : undefined,
      });
    },
    dispose(error) {
      for (const entry of objects) entry.restore();
      record("viewer-disposed", {watchedMeshes: objects.length, error: error || null,
        geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures});
      persist();
    },
  };
}

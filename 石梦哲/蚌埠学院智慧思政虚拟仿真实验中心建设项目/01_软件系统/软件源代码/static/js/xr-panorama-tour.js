import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const tour = document.querySelector("[data-panorama-tour]");
if (tour) initialize(tour);

function initialize(root) {
  const items = JSON.parse(document.getElementById("gallery-panorama-media").textContent);
  const host = root.querySelector("[data-panorama-canvas]");
  const status = root.querySelector("[data-panorama-status]");
  const select = root.querySelector("[data-panorama-select]");
  const prev = root.querySelector("[data-panorama-prev]");
  const next = root.querySelector("[data-panorama-next]");
  const bar = root.querySelector("[data-panorama-video-controls]");
  const seek = root.querySelector("[data-panorama-seek]");
  const time = root.querySelector("[data-panorama-time]");
  const play = root.querySelector("[data-panorama-play]");
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({antialias: true});
  } catch {
    status.textContent = "当前环境无法显示三维全景。";
    for (const button of [prev, next, select]) button.disabled = true;
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.domElement.setAttribute("aria-label", "纪念馆全景，拖动以观察四周");
  host.append(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(62, 1, .01, 80);
  camera.position.set(.1, 0, 0);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enablePan = controls.enableZoom = false;
  controls.rotateSpeed = -.35;
  const geometry = new THREE.SphereGeometry(50, 56, 32).scale(-1, 1, 1);
  const material = new THREE.MeshBasicMaterial();
  scene.add(new THREE.Mesh(geometry, material));
  const video = document.createElement("video");
  video.playsInline = true;
  video.preload = "auto";
  video.muted = true;
  const loader = new THREE.TextureLoader();
  let selected = 0;
  let request;
  let url;
  let frame;
  let mediaReady = false;
  const render = () => renderer.render(scene, camera);
  controls.addEventListener("change", render);
  const resize = new ResizeObserver(() => {
    const size = host.getBoundingClientRect();
    if (!size.width || !size.height) return;
    renderer.setSize(size.width, size.height, false);
    camera.aspect = size.width / size.height;
    camera.updateProjectionMatrix();
    render();
  });
  resize.observe(host);

  function setTexture(texture) {
    material.map?.dispose();
    material.map = texture;
    if (texture) texture.colorSpace = THREE.SRGBColorSpace;
    material.needsUpdate = true;
    render();
  }

  function playbackState() {
    const duration = Number.isFinite(video.duration) ? video.duration : 0;
    seek.disabled = !duration;
    seek.max = duration;
    seek.value = video.currentTime;
    time.value = `${video.currentTime.toFixed(1)} / ${duration.toFixed(1)} 秒`;
    play.disabled = !mediaReady;
    play.textContent = video.paused ? "播放" : "暂停";
  }

  function tick() {
    render();
    if (!video.paused) frame = requestAnimationFrame(tick);
  }

  video.addEventListener("play", () => {
    cancelAnimationFrame(frame);
    playbackState();
    tick();
  });
  for (const event of ["loadedmetadata", "timeupdate", "pause", "ended", "seeked"]) {
    video.addEventListener(event, () => {
      playbackState();
      render();
    });
  }

  function moveTo(seconds) {
    if (!Number.isFinite(video.duration)) return;
    video.currentTime = THREE.MathUtils.clamp(seconds, 0, video.duration);
  }

  function releaseMedia() {
    request?.abort();
    video.pause();
    cancelAnimationFrame(frame);
    video.removeAttribute("src");
    video.load();
    if (url) URL.revokeObjectURL(url);
    url = null;
    mediaReady = false;
    setTexture(null);
  }

  async function open(index) {
    releaseMedia();
    selected = index;
    const pending = new AbortController();
    request = pending;
    const item = items[index];
    camera.position.set(.1, 0, 0);
    controls.update();
    select.selectedIndex = index;
    prev.disabled = index === 0;
    next.disabled = index === items.length - 1;
    bar.hidden = !item.video;
    playbackState();
    status.textContent = "正在加载全景。";
    try {
      if (item.video) {
        const response = await fetch(item.url, {signal: pending.signal, credentials: "same-origin"});
        if (!response.ok || !response.headers.get("Content-Type")?.startsWith("video/")) throw new Error();
        const blob = await response.blob();
        if (pending.signal.aborted) return;
        url = URL.createObjectURL(blob);
        video.src = url;
        await new Promise((resolve, reject) => {
          const options = {once: true, signal: pending.signal};
          video.addEventListener("loadeddata", resolve, options);
          video.addEventListener("error", reject, options);
          pending.signal.addEventListener("abort", resolve, {once: true});
        });
        if (pending.signal.aborted) return;
        setTexture(new THREE.VideoTexture(video));
      } else {
        const texture = await loader.loadAsync(item.url);
        if (pending.signal.aborted) {
          texture.dispose();
          return;
        }
        setTexture(texture);
      }
      mediaReady = true;
      playbackState();
      status.textContent = item.title;
    } catch {
      if (!pending.signal.aborted) status.textContent = "无法读取此全景。请重新选择或确认访问权限。";
    }
  }

  for (const item of items) select.add(new Option(item.title, item.key));
  select.addEventListener("change", () => open(select.selectedIndex));
  prev.addEventListener("click", () => open(selected - 1));
  next.addEventListener("click", () => open(selected + 1));
  seek.addEventListener("input", () => moveTo(Number(seek.value)));
  root.querySelector("[data-panorama-back]").addEventListener("click", () => moveTo(video.currentTime - 5));
  root.querySelector("[data-panorama-forward]").addEventListener("click", () => moveTo(video.currentTime + 5));
  play.addEventListener("click", async () => {
    if (!video.paused) {
      video.pause();
      return;
    }
    try {
      await video.play();
    } catch {
      status.textContent = "无法播放此全景视频。";
    }
  });
  window.addEventListener("pagehide", event => {
    if (event.persisted) return;
    releaseMedia();
    controls.dispose();
    resize.disconnect();
    geometry.dispose();
    material.dispose();
    renderer.dispose();
  });
  open(0);
}

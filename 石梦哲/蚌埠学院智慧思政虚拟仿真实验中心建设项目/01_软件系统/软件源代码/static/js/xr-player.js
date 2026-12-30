import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { clone as cloneSkeleton } from "three/addons/utils/SkeletonUtils.js";
import { createMaterialTinter } from "./xr-material-utils.js";
import { SceneMotion } from "./xr-motion.js?v=20261209-doors";
import { SceneProximity } from "./xr-proximity.js?v=2";
import { setupRoomVoice } from "./xr-room-voice.js?v=discussion";
import { mountGuideRoute } from "./xr-guide-route.js";
import { makeGuideWalk } from "./xr-guide-walk.js";
import { mountRenderDiagnostics } from "./xr-render-diagnostics.js";
import { gestures, jumpHeight, roomActions } from "./xr-room-avatar.js";
import { mountPartyHistory } from "./party-history.js?v=20261209-doors";
import { setupClassroom } from "./xr-classroom.js?v=3";
import { mountPartySpace } from "./party-history-space.js?v=12";
import { localHistoryRoute } from "./local-history-navigation.js?v=3";
import { mountOfflinePractice } from "./xr-practice-offline.js";

const root = document.querySelector("[data-scene-player]");
if (root) initPlayer(root);

// These authored finish layers share the exposed plane of their wall or paving.
// Give only the finish mesh priority, keeping the shared source materials intact.
const galleryFinishOverlay = /^(?:(?:East|West)WallTrim|Threshold|ADV_SpliceHeader)_\d+$/;

function trackPracticePlayer(motion) {
  let playedAction = null;
  let restoredAction = null;
  let finishedAction = null;
  let continuousAction = null;
  motion.playButton.addEventListener("click", () => {
    if (motion.active?.status === "playing") {
      if (motion.active.action.time < .03) continuousAction = motion.active;
      playedAction = motion.active;
      restoredAction = null;
      finishedAction = null;
    }
  });
  motion.panel.querySelector("[data-motion-stop]").addEventListener("click", () => {
    restoredAction = motion.active;
    playedAction = null;
    finishedAction = null;
    continuousAction = null;
  });
  for (const control of [motion.slider, motion.speed, motion.loop]) {
    control.addEventListener("input", () => { continuousAction = null; });
  }
  motion.panel.addEventListener("xr-animation-finished", () => {
    if (motion.active === playedAction) finishedAction = playedAction;
  });
  return () => {
    const state = motion.active;
    if (!state) return null;
    return {
      type: "practice-snapshot", object: state.object, clip: state.meta.id,
      seconds: Number(motion.slider.value), duration: state.clip.duration,
      status: state.status, speed: Number(motion.speed.value),
      played: state === playedAction ? 1 : 0, restored: state === restoredAction ? 1 : 0,
      finished: state === finishedAction ? 1 : 0,
      continuous: state === continuousAction ? 1 : 0,
    };
  };
}

function connectPracticePlayer(motion) {
  if (window.parent === window) return;
  const snapshot = trackPracticePlayer(motion);
  const respond = payload => window.parent.postMessage(payload, location.origin);
  window.addEventListener("message", event => {
    if (event.origin !== location.origin || event.source !== window.parent) return;
    if (event.data?.type === "practice-ready-request") respond({type: "practice-ready"});
    if (event.data?.type === "practice-snapshot-request") {
      const state = snapshot();
      if (state) respond(state);
    }
  });
  respond({type: "practice-ready"});
}

function parseJSONScript(id, fallback) {
  try {
    return JSON.parse(document.getElementById(id)?.textContent || JSON.stringify(fallback));
  } catch {
    return fallback;
  }
}

function playerButton(anchor, attribute, label) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "button button-secondary";
  button.setAttribute(attribute, "");
  button.textContent = label;
  button.hidden = true;
  anchor.after(button);
  return button;
}

function initPlayer(rootElement) {
  const loadStarted = performance.now();
  const canvas = rootElement.querySelector("[data-scene-canvas]");
  const wrap = canvas.parentElement;
  const loading = rootElement.querySelector("[data-loading]");
  let offlineExpired = false;
  if (rootElement.dataset.offlineScene === "1") {
    const expiry = Date.parse(rootElement.dataset.offlineExpires);
    const closeExpiredGallery = () => {
      offlineExpired = true;
      const message = document.createElement("p");
      message.textContent = "场馆离线授权已到期，请联网重新下载。";
      rootElement.replaceChildren(message);
    };
    if (!Number.isFinite(expiry) || expiry <= Date.now()) {
      closeExpiredGallery();
      return;
    }
    window.setTimeout(closeExpiredGallery, expiry - Date.now());
  }
  const hotspotList = rootElement.querySelector("[data-player-hotspots]");
  const timeLabel = document.querySelector("[data-learning-time]");
  const toastElement = rootElement.querySelector("[data-toast]");
  const csrfToken = rootElement.querySelector(
    "[data-csrf-form] input[name=csrfmiddlewaretoken]",
  )?.value;
  const heartbeatUrl = rootElement.dataset.heartbeatUrl;
  const createRoomUrl = rootElement.dataset.createRoomUrl;
  const roomRoot = rootElement.dataset.roomRoot;
  const roomWsRoot = rootElement.dataset.roomWsRoot;
  const digitalHumanUrl = rootElement.dataset.digitalHumanUrl;
  const currentDisplayName = rootElement.dataset.displayName;
  const trackLearning = rootElement.dataset.trackLearning === "1";
  const roomState = rootElement.querySelector("[data-room-state]");
  const roomCodeLabel = rootElement.querySelector("[data-room-code]");
  const roomMembers = rootElement.querySelector("[data-room-members]");
  const roomActionBar = rootElement.querySelector("[data-room-actions]");
  const runButton = roomActionBar?.querySelector("[data-room-action=run]");
  const roomJoystick = rootElement.querySelector("[data-room-joystick]");
  const joystickPad = roomJoystick?.querySelector("[data-joystick-pad]");
  const roomJoinForm = rootElement.querySelector("[data-room-join]");
  const roomCopy = rootElement.dataset.offlineScene === "1" ? null
    : playerButton(roomCodeLabel, "data-room-copy", "复制房间链接");
  const roomChatForm = rootElement.querySelector("[data-room-chat-form]");
  const roomChatLog = rootElement.querySelector("[data-room-chat-log]");
  const definition = parseJSONScript("xr-scene-definition", {
    objects: [],
    hotspots: [],
    environment: {},
  });
  const media = parseJSONScript("xr-scene-media", {});
  const mediaPanel = rootElement.querySelector("[data-teaching-media]");
  const mediaRules = (definition.hotspots || []).filter(item => item.media_event && media[item.resource_id])
    .map(item => ({...item, center: new THREE.Vector3().fromArray(item.position), inside: false}));
  let nextMediaCheck = 0;
  let disposePanorama;
  const assets = new Map(
    parseJSONScript("xr-assets-data", []).map((asset) => [Number(asset.id), asset]),
  );
  const collisionProxies = Array.isArray(definition.environment?.collision_proxies)
    ? definition.environment.collision_proxies
    : [];
  let walkingFloorColliders = [];
  const visitingActors = [];
  const gallery = parseJSONScript("xr-party-history", null);

  const scene = new THREE.Scene();
  const rural=gallery?.scene==="009";
  const wing = ["002", "003", "004", "005", "006", "007"].includes(gallery?.scene);
  scene.background = new THREE.Color(rural ? 0xbdd4dd : 0x071521);
  scene.fog = new THREE.FogExp2(scene.background, rural ? .004 : .01);
  const camera = new THREE.PerspectiveCamera(50, 1, gallery ? .10 : .05, gallery ? 120 : 400);
  const displayCamera = camera.clone();
  const thirdPersonToggle = rootElement.querySelector("[data-third-person]");
  const thirdPersonTarget = new THREE.Vector3();
  const thirdPersonOffset = new THREE.Vector3();
  const cameraProbe = new THREE.Vector3();
  const initialCamera = definition.environment?.camera;
  camera.position.fromArray(initialCamera?.position || [14, 10, 18]);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  const mobileProfile = window.matchMedia("(max-width: 640px)").matches;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, mobileProfile ? 1.35 : 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.shadowMap.enabled = !gallery;
  const diagnostic = mountRenderDiagnostics(rootElement, canvas, renderer);
  const orbit = new OrbitControls(camera, canvas);
  orbit.target.fromArray(initialCamera?.target || [0, 1.5, 0]);
  orbit.enableDamping = true;
  orbit.dampingFactor = 0.07;
  orbit.maxPolarAngle = Math.PI * 0.49;
  orbit.maxDistance = 80;
  orbit.minDistance = 1.2;

  scene.add(new THREE.HemisphereLight(0xd7e7f2, 0x392c23, 1.9));
  const key = new THREE.DirectionalLight(0xfff0d8, 3.1);
  key.position.set(8, 15, 10);
  key.castShadow = true;
  scene.add(key);
  const fill = new THREE.DirectionalLight(0x8bb8d5, 1.2);
  fill.position.set(-12, 8, -8);
  scene.add(fill);
  const growLamp = rural ? new THREE.PointLight(0xffde9b,0,6,2) : null;
  if(growLamp) {
    growLamp.position.set(-19,2.72,-46.7);
    scene.add(growLamp);
  }

  const loader = new GLTFLoader();
  let guideWalk;
  let leaderModel;
  let navigationFloor;
  let remoteAvatarPromise = null;
  let localAvatar = null;
  let thirdPerson = false;
  let localMotion = "idle";
  let gesture;
  let running = false;
  const joystick = new THREE.Vector2();
  let lastLocalPosition;
  let lastRemoteSnapshot = 0;
  let nextPositionUpdate = 0;
  const applyColor = createMaterialTinter(THREE);
  const cache = new Map();
  const markers = new Map();
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const learningSession = crypto.randomUUID();
  const remoteMarkers = new Map();
  let activeRoom = "";
  let roomSyncTimer = null;
  let roomSyncPending = false;
  let roomSceneReady = false;
  let pendingRoomState;
  let pendingRoomAnimation;
  let roomSocket = null;
  let roomSocketRetryTimer = null;
  let roamEnabled = false;
  let yaw = 0;
  let pitch = 0;
  let lookPointer = null;
  const pressedMoves = new Set();
  const moveSpeed = 3.4;
  const playerRadius = 0.32;
  const eyeHeight = 1.7;
  let lastFrameTime = performance.now();
  let activeSeconds = 0;
  let lastHotspot = "";
  let lastInteraction = Date.now();
  let toastTimer = null;
  let partyHistory;
  let partySpace;
  let proximity;
  const galleryPanel = rootElement.querySelector("[data-ph-content]");
  const spaceReader = rootElement.querySelector("[data-space-reader]");
  let classroom;
  let localMemberId;
  let classroomHost;
  let classroomRequestId = 0;
  const classroomPending = new Map();
  const leaveButton = rootElement.querySelector("[data-classroom-leave]");
  let galleryModel;
  let pointerStart;
  let pointerDragged = false;
  let guidedRoute;
  const entryDoorButton = gallery
    ? playerButton(rootElement.querySelector("[data-roam-toggle]"), "data-entry-door", "打开入口门")
    : null;
  const entryDoorId = gallery?.entryMotion || (gallery?.scene === "010" ? "lh_door" : "entrance_glass_door");
  let entryDoorTarget;
  let entryDoorNearby = false;
  let entryDoorOverride;
  let entryDoorOpen = false;

  function inDoorway() {
    return entryDoorTarget && Math.abs(camera.position.x - entryDoorTarget[0]) < 1.35
      && Math.abs(camera.position.z - entryDoorTarget[2]) < .85;
  }

  function updateEntryDoor(delta) {
    if (!entryDoorTarget) return false;
    const zone = gallery.entryTrigger || {minX:-1.6,maxX:1.6,minZ:16,maxZ:20.1};
    const margin = entryDoorNearby ? .45 : 0;
    const {x,z} = camera.position;
    const near = (roamEnabled || guidedRoute) && x > zone.minX - margin && x < zone.maxX + margin
      && z > Math.min(zone.minZ, entryDoorTarget[2] - 1.8) - margin && z < zone.maxZ + margin;
    if (entryDoorNearby && !near) entryDoorOverride = undefined;
    entryDoorNearby = Boolean(near);
    const open = Boolean(inDoorway() || (entryDoorOverride ?? entryDoorNearby));
    if (open !== entryDoorOpen) entryDoorButton.textContent = open ? "关闭入口门" : "打开入口门";
    entryDoorOpen = open;
    return motion.updateEntranceDoor(open, delta);
  }

  entryDoorButton?.addEventListener("click", () => {
    if (motion.paused) {
      toast("请先继续全部动画，再操作入口门。");
      return;
    }
    if (entryDoorOpen && inDoorway()) {
      toast("请先离开门洞，再关闭入口门。");
      return;
    }
    if (motion.active?.key === motion.entranceDoor?.key && motion.active.status !== "stopped") {
      motion.stop(false);
    }
    entryDoorOverride = !entryDoorOpen;
    updateEntryDoor(0);
  });

  const galleryBar = rootElement.querySelector(".party-history-bar");
  let globalMotion = rootElement.querySelector("[data-motion-global]");
  // An open showcase server may still have its older templates cached.
  if (galleryBar && !globalMotion) {
    globalMotion = document.createElement("button");
    globalMotion.type = "button";
    globalMotion.dataset.motionGlobal = "";
    globalMotion.hidden = true;
    galleryBar.querySelector("[data-ph-home]").after(globalMotion);
  }
  const motion = new SceneMotion(rootElement.querySelector("[data-motion-panel]"), {
    global: globalMotion,
    manual(key) { proximity?.manual(key); },
    focus(position, target) {
      if (roamEnabled) setRoam(false);
      orbit.target.copy(target);
      if (!collidesAt(position)) camera.position.copy(position);
      orbit.update();
    },
    send(payload) {
      if (roomSocket?.readyState === WebSocket.OPEN) roomSocket.send(JSON.stringify(payload));
      else toast("实时房间尚未连接。");
    },
  });

  function toast(message) {
    clearTimeout(toastTimer);
    toastElement.textContent = message;
    toastElement.classList.add("is-visible");
    toastTimer = setTimeout(() => toastElement.classList.remove("is-visible"), 3600);
  }

  function inspectExhibit(name, host) {
    const original = scene.getObjectByName(name);
    if (!original) return null;
    original.updateWorldMatrix(true, false);
    const exhibit = original.clone(true);
    original.matrixWorld.decompose(exhibit.position, exhibit.quaternion, exhibit.scale);
    const bounds = new THREE.Box3().setFromObject(exhibit);
    if (bounds.isEmpty()) return null;
    const center = bounds.getCenter(new THREE.Vector3());
    const radius = bounds.getSize(new THREE.Vector3()).length() / 2;
    exhibit.position.sub(center);
    const preview = new THREE.Scene();
    preview.background = new THREE.Color(0x382e29);
    preview.add(exhibit, new THREE.HemisphereLight(0xffffff, 0x6b4633, 2.2));
    const light = new THREE.DirectionalLight(0xffecd5, 2.3);
    light.position.set(1, 2, 2);
    preview.add(light);
    const eye = new THREE.PerspectiveCamera(37, 1.5, .015, 30);
    eye.position.set(radius * 1.5, radius * 1.5, radius * 2.8);
    const drawing = new THREE.WebGLRenderer({ antialias: true });
    drawing.setPixelRatio(Math.min(1.5, window.devicePixelRatio));
    const width = Math.max(host.clientWidth, 200);
    drawing.setSize(width, width / 1.5, false);
    drawing.domElement.setAttribute("aria-label", "展品独立三维视图，可拖动旋转或滚轮缩放");
    host.append(drawing.domElement);
    const controls = new OrbitControls(eye, drawing.domElement);
    controls.enablePan = false;
    controls.minDistance = radius * .54;
    controls.maxDistance = radius * 5;
    const render = () => drawing.render(preview, eye);
    controls.addEventListener("change", render);
    controls.update();
    render();
    return () => {
      controls.dispose();
      drawing.dispose();
      drawing.forceContextLoss();
      drawing.domElement.remove();
    };
  }

  function tractorPractice() {
    const original=galleryModel?.getObjectByName("Tractor");
    if(!original)return null;
    const resumeDisplay = motion.holdTaskPart("base-scene", "Tractor");
    if(roamEnabled)setRoam(false);
    const savedEye=camera.position.clone(),savedTarget=orbit.target.clone();
    const copy=original.clone(true);
    const bounds=new THREE.Box3().setFromObject(copy);
    const center=bounds.getCenter(new THREE.Vector3());
    copy.position.sub(center);
    copy.position.y+=center.y-bounds.min.y;
    const vehicle=new THREE.Group();
    vehicle.add(copy);
    scene.add(vehicle);
    vehicle.position.set(.15,0,-26);
    let heading=0, distance=0, cockpit=false, travel=0, lifted=false;
    const wheels=Array.from({length:4},(_,i)=>copy.getObjectByName("ADV_Tractor_Wheel"+i));
    const steering=copy.getObjectByName("LH_tiller");
    function draw() {
      vehicle.rotation.y=Math.PI/2+heading;
      const look=new THREE.Vector3(-Math.sin(heading),0,-Math.cos(heading));
      orbit.target.copy(vehicle.position).addScaledVector(look,cockpit ? 4 : 1.45);
      orbit.target.y=cockpit ? 1.15 : .75;
      camera.position.copy(vehicle.position).addScaledVector(look,cockpit ? -.46 : -5.25);
      camera.position.y=cockpit ? 1.43 : 2.7;
      if(!cockpit)camera.position.x+=2.1;
      orbit.update();
    }
    draw();
    return {
      drive(meters) {
        const forward=new THREE.Vector3(-Math.sin(heading),0,-Math.cos(heading));
        const next=vehicle.position.clone().addScaledVector(forward,meters);
        const footprint=[0,-1.12,1.12].map(t=>next.clone().addScaledVector(forward,t));
        if(next.z>-14 || next.z<-58 || Math.abs(next.x)>2.45 ||
            footprint.some(point=>collidesAt(point)))return {blocked:true,distance,travel};
        vehicle.position.copy(next);
        wheels.forEach((wheel,i)=>{if(wheel)wheel.rotateZ(-meters/(i%2===0 ? .53 : .34))});
        distance+=Math.abs(meters);
        travel+=meters;
        draw();
        return {blocked:false,distance,travel};
      },
      turn(delta) {
        heading=THREE.MathUtils.clamp(heading+delta,-.46,.46);
        draw();
        return heading;
      },
      view() {cockpit=!cockpit;draw();return cockpit},
      tiller() {
        if(!steering)return false;
        lifted=!lifted;
        steering.rotation.z=lifted ? -.42 : 0;
        return lifted;
      },
      close() {
        resumeDisplay();
        scene.remove(vehicle);
        camera.position.copy(savedEye);
        orbit.target.copy(savedTarget);
        orbit.update();
      },
    };
  }

  async function loadAsset(id) {
    if (cache.has(id)) return cache.get(id);
    const asset = assets.get(Number(id));
    if (!asset) throw new Error("场景引用了无权读取的素材。");
    const promise = loader.loadAsync(mobileProfile && asset.mobile_url ? asset.mobile_url : asset.runtime_url);
    cache.set(id, promise);
    return promise;
  }

  async function loadObjects() {
    await Promise.all(
      (definition.objects || []).map(async (item) => {
        const gltf = await loadAsset(item.asset_id);
        const wrapper = new THREE.Group();
        const model = cloneSkeleton(gltf.scene);
        wrapper.add(model);
        wrapper.name = item.name;
        wrapper.position.fromArray(item.transform.position);
        wrapper.rotation.set(...item.transform.rotation.map(THREE.MathUtils.degToRad));
        wrapper.scale.fromArray(item.transform.scale);
        wrapper.visible = item.visible !== false;
        if (gallery && item.id === "base-scene") {
          galleryModel = model;
          const checked = new Set();
          const finishes = new Map();
          model.traverse(node => {
            if (!node.isMesh) return;
            for (const material of Array.isArray(node.material) ? node.material : [node.material]) {
              if (!checked.has(material)) {
                checked.add(material);
                if (/^(MAT_glass|ADV_M_Glass001)(?:_[0-9]+)?$/i.test(material.name)) {
                  material.depthWrite = false;
                  material.depthTest = true;
                  material.forceSinglePass = true;
                }
                if (material.map && /board/i.test(material.name)) {
                  material.map.anisotropy = Math.min(mobileProfile ? 4 : 8, renderer.capabilities.getMaxAnisotropy());
                  material.map.needsUpdate = true;
                }
              }
            }
            if (galleryFinishOverlay.test(node.name)) {
              const offset = material => {
                if (!finishes.has(material)) {
                  const finish = material.clone();
                  finish.polygonOffset = true;
                  finish.polygonOffsetFactor = -1;
                  finish.polygonOffsetUnits = -2;
                  finishes.set(material, finish);
                }
                return finishes.get(material);
              };
              node.material = Array.isArray(node.material) ? node.material.map(offset) : offset(node.material);
            }
          });
        }
        applyColor(wrapper, item.material_color || "#ffffff");
        scene.add(wrapper);
        diagnostic?.add(item.id, wrapper);
        motion.register({...item, visible: wrapper.visible}, model, gltf,
          assets.get(Number(item.asset_id))?.animation_clips, gallery && item.id === "base-scene");
        if (item.id === "base-scene") navigationFloor = wrapper;
        if (definition.guide_leader && item.id !== definition.guide_leader && wrapper.visible
          && assets.get(Number(item.asset_id))?.slug === "smartedu-classroom-guide") visitingActors.push(wrapper);
        if (definition.guide_leader && !gallery) {
          const asset = assets.get(Number(item.asset_id));
          const proxies = item.collision_proxies || asset?.collision_proxies || [];
          wrapper.updateMatrixWorld(true);
          if (item.id === "base-scene") {
            walkingFloorColliders = proxies.map(proxy => {
              const center = new THREE.Vector3().fromArray(proxy.position);
              const half = new THREE.Vector3().fromArray(proxy.size).multiplyScalar(.5);
              return new THREE.Box3(center.clone().sub(half), center.add(half)).applyMatrix4(wrapper.matrixWorld);
            });
          }
        }
        if (item.id === definition.guide_leader && gltf.animations.length) {
          const entry = motion.items.find(clip => clip.object === item.id && clip.meta.id === "guide-talk");
          if (entry) leaderModel = {wrapper, mixer: entry.mixer, take: gltf.animations[0]};
        }
      }),
    );
  }

  function renderHotspotNavigation() {
    hotspotList.replaceChildren(
      ...(definition.hotspots || []).map((hotspot, index) => {
        if (partySpace) {
          const li=document.createElement("li");
          const button=document.createElement("button");
          button.type="button";
          button.textContent=hotspot.label;
          button.addEventListener("click", () => partySpace.open(hotspot.id,button));
          li.append(button);
          return li;
        }
        const marker = new THREE.Group();
        marker.name = `learn-hotspot-${hotspot.id}`;
        marker.position.fromArray(hotspot.position);
        const orb = new THREE.Mesh(
          new THREE.SphereGeometry(0.09, 22, 22),
          new THREE.MeshStandardMaterial({
            color: 0xe3c17a,
            emissive: 0x7a571b,
            emissiveIntensity: 1.1,
          }),
        );
        orb.userData.hotspot = hotspot;
        marker.add(orb);
        markers.set(hotspot.id, marker);
        scene.add(marker);

        const li = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = `${String(index + 1).padStart(2, "0")} · ${hotspot.label}`;
        const content = document.createElement("p");
        content.textContent = hotspot.content;
        const resource = media[hotspot.resource_id];
        if (resource) {
          const link = document.createElement("a");
          link.href = resource.url;
          link.textContent = `打开资料 · ${resource.title}`;
          content.append(document.createElement("br"), link);
        }
        content.hidden = true;
        button.addEventListener("click", () => {
          const nextHidden = !content.hidden;
          hotspotList.querySelectorAll("p").forEach((item) => item.hidden = true);
          content.hidden = nextHidden;
          focusHotspot(hotspot);
        });
        li.append(button, content);
        return li;
      }),
    );
  }

  function showTeachingMedia(hotspot, index = 0) {
    const resource = media[hotspot.resource_id];
    if (!mediaPanel || !resource) return;
    disposePanorama?.();
    disposePanorama = null;
    const sequence = hotspot.media_sequence || ["media"];
    const action = sequence[index];
    const heading = document.createElement("h2");
    heading.textContent = resource.title;
    const link = document.createElement("a");
    link.href = resource.url;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = "在新窗口打开原资料";
    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "关闭资料";
    close.addEventListener("click", () => {
      disposePanorama?.();
      disposePanorama = null;
      mediaPanel.hidden = true;
      mediaPanel.replaceChildren();
    });
    mediaPanel.replaceChildren(heading);
    const mime = resource.mime || "";
    const type = mime.startsWith("image/") ? "img" : mime.startsWith("audio/") ? "audio"
      : mime.startsWith("video/") ? "video" : "";
    if (action === "intro") {
      const content = document.createElement("p");
      content.textContent = hotspot.content || hotspot.label;
      mediaPanel.append(content);
    } else if (action === "animation") {
      heading.textContent = "播放动画 · " + hotspot.label;
      motion.triggerHotspot({...hotspot, animation_trigger: "play"});
    } else if (resource.kind === "panorama" && type === "img") {
      const surface = document.createElement("div");
      const open = document.createElement("button");
      open.type = "button";
      open.textContent = "打开全景";
      open.addEventListener("click", () => {
        disposePanorama?.();
        surface.replaceChildren();
        disposePanorama = showPanorama(surface, resource.url, resource.title);
      });
      mediaPanel.append(open, surface);
      if (action === "panorama") open.click();
    } else if (resource.slides) {
      const slides = document.createElement("div");
      mediaPanel.append(slides);
      showSlidePages(slides, resource.slides);
    } else if (type) {
      const player = document.createElement(type);
      player.src = resource.url;
      if (type === "img") player.alt = resource.title;
      else {
        player.controls = true;
        player.preload = "metadata";
      }
      mediaPanel.append(player);
    }
    if (action !== "intro" && action !== "animation") mediaPanel.append(link);
    if (index + 1 < sequence.length) {
      const next = document.createElement("button");
      next.type = "button";
      next.textContent = "继续下一行为";
      next.addEventListener("click", () => showTeachingMedia(hotspot, index + 1));
      mediaPanel.append(next);
    }
    mediaPanel.append(close);
    mediaPanel.hidden = false;
  }

  async function showSlidePages(container, url) {
    container.textContent = "正在加载幻灯片。";
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error();
      const {pages} = await response.json();
      if (!pages.length) throw new Error();
      const heading = document.createElement("h3");
      const text = document.createElement("pre");
      const visual = document.createElement("img");
      const previous = document.createElement("button");
      const next = document.createElement("button");
      previous.type = next.type = "button";
      previous.textContent = "上一页";
      next.textContent = "下一页";
      let page = 0;
      const display = () => {
        heading.textContent = pages[page].title;
        text.textContent = pages[page].text;
        visual.alt = pages[page].title;
        visual.hidden = !pages[page].image;
        if (pages[page].image) visual.src = pages[page].image;
        else visual.removeAttribute("src");
        previous.disabled = page === 0;
        next.disabled = page === pages.length - 1;
      };
      previous.addEventListener("click", () => { page--; display(); });
      next.addEventListener("click", () => { page++; display(); });
      container.replaceChildren(heading, text, visual, previous, next);
      display();
    } catch {
      container.textContent = "无法读取此课件。可尝试打开原资料。";
    }
  }

  function showPanorama(container, url, title) {
    const view = new THREE.WebGLRenderer({antialias: true});
    view.setSize(Math.max(200, container.clientWidth), 170);
    view.domElement.setAttribute("aria-label", title);
    container.append(view.domElement);
    const space = new THREE.Scene();
    const eye = new THREE.PerspectiveCamera(65, view.domElement.width / view.domElement.height, .01, 110);
    eye.position.set(0, 0, 1);
    const controls = new OrbitControls(eye, view.domElement);
    controls.enablePan = controls.enableZoom = false;
    const geometry = new THREE.SphereGeometry(50, 48, 24);
    let disposed = false;
    const texture = new THREE.TextureLoader().load(url, () => {
      if (!disposed) view.render(space, eye);
    }, undefined, () => {
      if (!disposed) container.textContent = "全景图片读取失败。";
    });
    texture.colorSpace = THREE.SRGBColorSpace;
    const material = new THREE.MeshBasicMaterial({map: texture, side: THREE.BackSide});
    space.add(new THREE.Mesh(geometry, material));
    controls.addEventListener("change", () => view.render(space, eye));
    view.render(space, eye);
    return () => {
      disposed = true;
      controls.dispose();
      geometry.dispose();
      material.dispose();
      texture.dispose();
      view.dispose();
    };
  }

  const completedMedia = new Set();
  async function checkCompletedPractices() {
    const url = mediaPanel?.dataset.completionUrl;
    if (!url) return;
    try {
      const response = await fetch(url, {cache: "no-store"});
      if (!response.ok) return;
      const {completed} = await response.json();
      const rule = mediaRules.find(row => row.media_event === "complete"
        && completed.includes(row.media_practice) && !completedMedia.has(row.id));
      if (!rule) return;
      completedMedia.add(rule.id);
      showTeachingMedia(rule);
    } catch {}
  }

  function checkMediaRules(now) {
    if (!mediaRules.length || !roamEnabled || now < nextMediaCheck) return;
    nextMediaCheck = now + 250;
    let match;
    for (const rule of mediaRules) {
      const radius = rule.media_radius + (rule.inside ? .35 : 0);
      const within = rule.center.distanceToSquared(camera.position) <= radius * radius;
      if (within !== rule.inside) {
        rule.inside = within;
        if (within ? ["enter", "near"].includes(rule.media_event) : rule.media_event === "leave") {
          match ??= rule;
        }
      }
    }
    if (match) showTeachingMedia(match);
  }

  function collidesAt(position, planning = false) {
    if (rural && position.z>19.75) return true;
    if (wing && position.z>gallery.routeBounds[3]+.2) return true;
    if (motion.collidesAt(position, playerRadius, eyeHeight, planning)) return true;
    return collisionProxies.some((collider) => {
      const size = collider.size || [];
      const center = collider.position || [];
      if (size.length !== 3 || center.length !== 3) return false;
      const halfX = Number(size[0]) / 2;
      const halfY = Number(size[1]) / 2;
      const halfZ = Number(size[2]) / 2;
      const overlapsX = Math.abs(position.x - Number(center[0])) < halfX + playerRadius;
      const overlapsZ = Math.abs(position.z - Number(center[2])) < halfZ + playerRadius;
      const overlapsY =
        1.78 > Number(center[1]) - halfY &&
        0.04 < Number(center[1]) + halfY;
      return overlapsX && overlapsY && overlapsZ;
    });
  }

  function updateRoam(delta) {
    if (!roamEnabled) return;
    const direction = new THREE.Vector3(joystick.x, 0, joystick.y);
    const joystickStrength = joystick.length();
    if (pressedMoves.has("forward")) direction.z -= 1;
    if (pressedMoves.has("backward")) direction.z += 1;
    if (pressedMoves.has("left")) direction.x -= 1;
    if (pressedMoves.has("right")) direction.x += 1;
    if (!direction.lengthSq()) return;
    direction.normalize().applyAxisAngle(new THREE.Vector3(0, 1, 0), yaw);
    const strength = pressedMoves.size ? 1 : joystickStrength;
    direction.multiplyScalar(strength * moveSpeed * delta * (activeRoom && running ? 1.65 : 1));
    // Axis-separated, small movement steps allow sliding along walls and prevent tunneling.
    const steps = Math.max(1, Math.ceil(direction.length() / 0.08));
    const step = direction.multiplyScalar(1 / steps);
    for (let i = 0; i < steps; i++) {
      const nx = camera.position.clone(); nx.x += step.x;
      if (!collidesAt(nx)) camera.position.x = nx.x;
      const nz = camera.position.clone(); nz.z += step.z;
      if (!collidesAt(nz)) camera.position.z = nz.z;
    }
    camera.position.y = eyeHeight;
    lastInteraction = Date.now();
    const positionLabel = rootElement.querySelector("[data-roam-position]");
    positionLabel.textContent = `X ${camera.position.x.toFixed(1)} · Z ${camera.position.z.toFixed(1)}`;
  }

  function setRoam(enabled) {
    if (enabled && collidesAt(camera.position)) {
      toast("当前位置无法开始漫游，请先选择空旷区域。");
      return;
    }
    pressedMoves.clear();
    joystick.set(0, 0);
    lookPointer = null;
    if (!enabled && roamEnabled) {
      // Preserve look direction when returning to orbit mode.
      const forward = new THREE.Vector3();
      camera.getWorldDirection(forward);
      orbit.target.copy(camera.position).addScaledVector(forward, 3);
    }
    roamEnabled = enabled;
    if (!enabled) setThirdPerson(false);
    orbit.enabled = !enabled;
    rootElement.querySelector("[data-roam-controls]").hidden = !enabled;
    rootElement.querySelector("[data-roam-toggle]").textContent = enabled
      ? "退出第一人称漫游"
      : "进入第一人称漫游";
    if (enabled) {
      camera.rotation.reorder("YXZ");
      const euler = new THREE.Euler().setFromQuaternion(camera.quaternion, "YXZ");
      yaw = euler.y;
      pitch = euler.x;
      camera.position.y = eyeHeight;
      rootElement.querySelector("[data-roam-status]").textContent = "第一人称漫游";
    }
  }

  function focusHotspot(hotspot, activate = true) {
    lastHotspot = hotspot.id;
    lastInteraction = Date.now();
    const position = new THREE.Vector3().fromArray(hotspot.position);
    if (roamEnabled) {
      // In walking mode a hotspot turns the view only; it must not teleport through walls.
      const direction = position.clone().sub(camera.position);
      if (direction.lengthSq() > 1e-8) {
        yaw = Math.atan2(-direction.x, -direction.z);
        pitch = THREE.MathUtils.clamp(Math.atan2(direction.y, Math.hypot(direction.x, direction.z)), -1.35, 1.35);
        camera.rotation.set(pitch, yaw, 0, "YXZ");
      }
    } else {
      // Keep camera position if a proposed orbit view intersects a collider.
      const direction = camera.position.clone().sub(position).normalize();
      const proposed = position.clone().addScaledVector(direction, 5).add(new THREE.Vector3(0, 1, 0));
      orbit.target.copy(position);
      if (!collidesAt(proposed)) camera.position.copy(proposed);
      orbit.update();
    }
    if (activate && !partySpace) {
      if (!hotspot.media_sequence) motion.triggerHotspot(hotspot);
      toast(hotspot.content || hotspot.label);
      if (!hotspot.media_event || hotspot.media_event === "click") showTeachingMedia(hotspot);
    }
  }

  const tour = mountGuideRoute(
    rootElement.querySelector("[data-guide-route]"),
    (definition.guide_route || []).map(id => definition.hotspots.find(item => item.id === id)).filter(Boolean),
    {
      focus: point => {
        const position = guideWalk?.position();
        focusHotspot(position ? {...point, position: [position.x, position.y + 1.45, position.z]} : point, false);
      },
      animate: point => {
        const objectId = guideWalk ? definition.guide_leader : point.owner_object_id;
        motion.triggerHotspot({...point, owner_object_id: objectId, animation_trigger: "play"});
        if (motion.active?.object === objectId && motion.active.meta.id === point.animation_id) {
          motion.active.tourControlled = true;
        }
      },
      pauseMotion: point => {
        if (isTourMotion(point) && motion.active.status === "playing") motion.pause();
      },
      resumeMotion: point => {
        if (isTourMotion(point) && motion.active.action.time < motion.active.clip.duration && !motion.paused) {
          motion.start(false);
        }
      },
      stopMotion: point => { if (isTourMotion(point)) motion.stop(false); },
      getWalk: () => guideWalk,
      walkingRequired: Boolean(definition.guide_leader),
      positionStudent(point) {
        if (collidesAt(point)) return false;
        camera.position.copy(point);
        setRoam(true);
        if (guideWalk) {
          const direction = guideWalk.position().clone().sub(camera.position);
          yaw = Math.atan2(-direction.x, -direction.z);
          pitch = 0;
          camera.rotation.set(pitch, yaw, 0, "YXZ");
        }
        return roamEnabled;
      },
      getCsrf: () => csrfToken,
    },
  );

  function isTourMotion(point) {
    return point && motion.active?.object === (guideWalk ? definition.guide_leader : point.owner_object_id)
      && motion.active.meta.id === point.animation_id && motion.active.tourControlled;
  }

  function hitHotspot(event) {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, displayCamera);
    const hit = raycaster.intersectObjects([...markers.values()], true)[0];
    if (!hit) return;
    let current = hit.object;
    while (current && !current.parent?.name?.startsWith("learn-hotspot-")) current = current.parent;
    const hotspot = hit.object.userData.hotspot;
    if (hotspot) {
      focusHotspot(hotspot);
      const index = definition.hotspots.findIndex((item) => item.id === hotspot.id);
      const content = hotspotList.querySelectorAll("p")[index];
      if (content) content.hidden = false;
    }
  }

  async function heartbeat() {
    if (document.hidden || Date.now() - lastInteraction > 5 * 60 * 1000) return;
    try {
      const response = await fetch(heartbeatUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify({
          session_key: learningSession,
          hotspot: lastHotspot,
          position: {
            x: Number(camera.position.x.toFixed(3)),
            y: Number(camera.position.y.toFixed(3)),
            z: Number(camera.position.z.toFixed(3)),
          },
        }),
      });
      const result = await response.json();
      if (response.ok && result.ok) {
        activeSeconds = result.active_seconds;
        timeLabel.textContent = `本次有效学习 ${Math.floor(activeSeconds / 60)} 分钟`;
      }
    } catch {
      // A transient heartbeat failure must not interrupt scene navigation.
    }
  }

  function setupEvidenceScreen() {
    let surface;
    galleryModel.getObjectByName("LH_007_evidence")?.traverse(node=>{
      if (node.isMesh && node.parent?.name.startsWith("ADV_EvidenceDisplay")) surface = node;
      if (node.isMesh && node.name.startsWith("ADV_EvidenceDisplay")) surface = node;
    });
    if (!surface) return null;
    const bounds = new THREE.Box3().setFromObject(surface,true);
    const size = bounds.getSize(new THREE.Vector3());
    const face = document.createElement("canvas");
    face.width = 1024;
    face.height = 428;
    const context = face.getContext("2d");
    if (!context) return null;
    const texture = new THREE.CanvasTexture(face);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = Math.min(8,renderer.capabilities.getMaxAnisotropy());
    const display = new THREE.Mesh(
      new THREE.PlaneGeometry(size.x*.96,size.y*.94),
      new THREE.MeshBasicMaterial({map:texture}),
    );
    bounds.getCenter(display.position);
    display.position.z = bounds.max.z + .008;
    display.visible = false;
    scene.add(display);
    let current;
    return lesson => {
      if (lesson === current) return;
      current = lesson;
      display.visible = Boolean(lesson);
      canvas.dataset.evidenceTitle = lesson?.title || "";
      if (!lesson) return;
      context.fillStyle = "#102839";
      context.fillRect(0,0,1024,428);
      context.fillStyle = "#cfb384";
      context.font = "32px sans-serif";
      context.fillText("民事教学模拟",52,66);
      context.fillStyle = "#f6f3eb";
      context.font = "bold 61px sans-serif";
      context.fillText(lesson.title,52,151);
      context.font = "35px sans-serif";
      const chars = [...lesson.text];
      for (let offset=0;offset<chars.length;offset+=24) {
        context.fillText(chars.slice(offset,offset+24).join(""),52,228+offset/24*53);
      }
      texture.needsUpdate = true;
    };
  }

  function roomUrl(code, action) {
    return `${roomRoot}${encodeURIComponent(code)}/${action}/`;
  }

  async function roomRequest(url, payload = {}) {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
      },
      body: JSON.stringify(payload),
    });
    if (response.redirected && new URL(response.url).pathname === "/accounts/login/") {
      throw new Error("登录已失效，请重新登录后再加入房间。");
    }
    const result = await response.json().catch(() => null);
    if (!response.ok || !result?.ok) {
      const statusMessages = {
        403: "当前请求未获授权。请刷新场馆页面，确认登录账号后重试。",
        404: "找不到教学房间或场馆。请确认师生打开同一个访问地址，并核对房间编号。",
        503: "教学房间服务暂时不可用，请稍后重试。",
      };
      throw new Error(result?.message || statusMessages[response.status] || "多人空间请求失败，请稍后重试。");
    }
    return result;
  }

  function renderRoomMembers(members) {
    const labels = {idle: "待机", walk: "行走", run: "跑步", jump: "跳跃",
      wave: "招手", like: "点赞", dance: "舞蹈"};
    roomMembers.replaceChildren(
      ...members.map((member) => {
        const li = document.createElement("li");
        li.textContent = member.name;
        const action = labels[member.actor_motion || "idle"];
        if (action) li.append(document.createTextNode(` · ${action}`));
        return li;
      }),
    );
    renderRemoteMembers(members);
  }

  function appendRoomMessage(message) {
    if (!message || !roomChatLog) return;
    const row = document.createElement("p");
    const author = document.createElement("strong");
    author.textContent = `${message.sender_name || "成员"}：`;
    row.append(author, document.createTextNode(message.content || ""));
    roomChatLog.append(row);
    while (roomChatLog.children.length > 50) {
      roomChatLog.firstElementChild?.remove();
    }
    roomChatLog.scrollTop = roomChatLog.scrollHeight;
  }

  function renderRoomMessages(messages) {
    if (!roomChatLog) return;
    roomChatLog.replaceChildren();
    (messages || []).forEach(appendRoomMessage);
  }

  function applyRoomState(result) {
    if (roomSceneReady) motion.receive(result.animation);
    else {
      pendingRoomState = result;
      rememberRoomAnimation(result.animation);
    }
    if (Array.isArray(result.members)) {
      if (localMemberId) result.members = result.members.map(member=>({
        ...member,is_self:String(member.member_id)===localMemberId,
      }));
      renderRoomMembers(result.members);
    }
    classroom?.sync(result,result.is_host ?? classroomHost);
    if (Array.isArray(result.messages)) renderRoomMessages(result.messages);
  }

  function rememberRoomAnimation(state) {
    if (state && state.version > (pendingRoomAnimation?.version ?? 0)) pendingRoomAnimation = state;
  }

  function loadRemoteAvatar() {
    if (!digitalHumanUrl) return Promise.reject(new Error("未配置数字人资产。"));
    if (!remoteAvatarPromise) {
      remoteAvatarPromise = loader.loadAsync(digitalHumanUrl).catch(error => {
        remoteAvatarPromise = null;
        throw error;
      });
    }
    return remoteAvatarPromise;
  }

  function makeAvatar(avatar) {
    const body = cloneSkeleton(avatar.scene);
    body.scale.setScalar(.86);
    const marker = new THREE.Group();
    marker.add(body);
    const clip = avatar.animations[0];
    const mixer = clip && new THREE.AnimationMixer(body);
    if (mixer) {
      marker.userData.actions = roomActions(body, mixer, clip);
      marker.userData.body = body;
      marker.userData.mixer = mixer;
    }
    return marker;
  }

  function animateAvatar(marker, action, delta) {
    const state = marker.userData;
    if (!state.mixer) return;
    if (!state.actions[action]) action = "idle";
    if (state.motion !== action) {
      state.actions[state.motion]?.fadeOut(.12);
      state.actions[action].reset().setEffectiveWeight(1).fadeIn(.12).play();
      state.motion = action;
    }
    state.mixer.update(delta);
    state.body.position.y = action === "jump" ? jumpHeight(state.actions.jump.time / gestures.jump) : 0;
  }

  function setThirdPerson(enabled) {
    thirdPerson = enabled;
    thirdPersonToggle?.setAttribute("aria-pressed", String(enabled));
    if (thirdPersonToggle) thirdPersonToggle.textContent = enabled ? "第一人称视角" : "第三人称视角";
    if (roamEnabled && thirdPersonToggle) {
      rootElement.querySelector("[data-roam-status]").textContent = enabled ? "第三人称漫游" : "第一人称漫游";
      rootElement.querySelector("[data-roam-toggle]").textContent = "退出漫游";
    }
    if (localAvatar) localAvatar.visible = enabled;
  }

  thirdPersonToggle?.addEventListener("click", async () => {
    if (thirdPerson) {
      setThirdPerson(false);
      return;
    }
    const room = activeRoom;
    if (!room) return;
    try {
      if (!localAvatar) {
        thirdPersonToggle.disabled = true;
        const asset = await loadRemoteAvatar();
        if (room !== activeRoom) return;
        localAvatar = makeAvatar(asset);
        localAvatar.name = "课堂本地角色";
        localAvatar.visible = false;
        scene.add(localAvatar);
      }
      if (!roamEnabled) setRoam(true);
      if (roamEnabled) setThirdPerson(true);
    } catch {
      toast("课堂角色暂未加载，请重试。");
    } finally {
      thirdPersonToggle.disabled = false;
    }
  });

  function currentPresence() {
    const direction = camera.getWorldDirection(new THREE.Vector3());
    return {
      position: {
        x: Number(camera.position.x.toFixed(3)),
        y: Number(camera.position.y.toFixed(3)),
        z: Number(camera.position.z.toFixed(3)),
      },
      heading: Number(Math.atan2(-direction.x, -direction.z).toFixed(3)),
      actor_motion: localMotion,
    };
  }

  function sendSocketPresence() {
    if (!roomSocket || roomSocket.readyState !== WebSocket.OPEN) return false;
    roomSocket.send(JSON.stringify({ type: "presence", ...currentPresence() }));
    return true;
  }

  const voice = setupRoomVoice(rootElement, payload => {
    if (roomSocket?.readyState !== WebSocket.OPEN) return false;
    roomSocket.send(JSON.stringify(payload));
    return true;
  }, () => activeRoom);

  function connectRoomSocket(code) {
    if (!window.WebSocket) return;
    voice.available();
    if (roomSocket) {
      roomSocket.onclose = null;
      roomSocket.close();
    }
    window.clearTimeout(roomSocketRetryTimer);
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(
      `${scheme}://${window.location.host}${roomWsRoot}${encodeURIComponent(code)}/`,
    );
    roomSocket = socket;
    socket.addEventListener("open", () => {
      if (roomSocket !== socket) return;
      roomState.textContent = "实时同步中";
      motion.roomAvailable(true);
      sendSocketPresence();
    });
    socket.addEventListener("message", (event) => {
      if (roomSocket !== socket) return;
      let result;
      try {
        result = JSON.parse(event.data);
      } catch {
        return;
      }
      if (result.type === "ready") {
        localMemberId = String(result.member_id);
        classroomHost = result.is_host;
        voice.available(localMemberId, result.voice_moderated, result.is_host);
      } else if (result.type === "voice") {
        voice.receive(result);
      } else if (result.type === "voice-error") {
        voice.reject(result.message);
      } else if (result.type === "classroom-result") {
        const pending = classroomPending.get(result.request_id);
        if (pending) {
          window.clearTimeout(pending.timer);
          classroomPending.delete(result.request_id);
          pending.resolve(result);
        }
      } else if (result.type === "members") {
        applyRoomState(result);
      } else if (result.type === "animation") {
        if (roomSceneReady) motion.receive(result.animation);
        else rememberRoomAnimation(result.animation);
      } else if (result.type === "chat") {
        appendRoomMessage(result.message);
      } else if (result.type === "error") {
        toast(result.message || "多人空间操作被拒绝。");
      }
    });
    socket.addEventListener("close", () => {
      if (roomSocket !== socket) return;
      roomSocket = null;
      voice.available();
      motion.roomAvailable(false);
      roomState.textContent = "实时通道已断开，使用兼容同步";
      roomSocketRetryTimer = window.setTimeout(
        () => activeRoom && connectRoomSocket(activeRoom),
        5000,
      );
    });
  }

  async function classroomRequest(payload) {
    if (!activeRoom) throw new Error("请先加入一个课堂房间。");
    if (roomSocket?.readyState !== WebSocket.OPEN) {
      const result = await roomRequest(roomUrl(activeRoom,"classroom"),payload);
      if (payload.action !== "leave") await syncRoom();
      return result;
    }
    const request_id = ++classroomRequestId;
    return new Promise((resolve,reject) => {
      const timer = window.setTimeout(() => {
        classroomPending.delete(request_id);
        reject(new Error("课堂同步超时，请重试。"));
      },5000);
      classroomPending.set(request_id,{resolve,timer});
      roomSocket.send(JSON.stringify({type:"classroom",request_id,...payload}));
    });
  }

  async function leaveClassroom() {
    if (!activeRoom) return;
    try {
      const result = await classroomRequest({action:"leave"});
      if (result.message) throw new Error(result.message);
      activeRoom = null;
      pendingRoomState = undefined;
      pendingRoomAnimation = undefined;
      gesture = undefined;
      running = false;
      runButton?.setAttribute("aria-pressed", "false");
      if (roomActionBar) roomActionBar.hidden = true;
      if (roomJoystick) roomJoystick.hidden = true;
      joystick.set(0, 0);
      localMemberId = undefined;
      classroomHost = undefined;
      window.clearInterval(roomSyncTimer);
      window.clearTimeout(roomSocketRetryTimer);
      const socket = roomSocket;
      voice.available();
      roomSocket = null;
      socket?.close();
      motion.roomAvailable(false);
      classroom?.room(false);
      leaveButton.hidden = true;
      setThirdPerson(false);
      if (thirdPersonToggle) thirdPersonToggle.hidden = true;
      if (roomCopy) roomCopy.hidden = true;
      renderRoomMembers([]);
      renderRoomMessages([]);
      roomState.textContent = "已退出课堂房间";
      roomCodeLabel.textContent = "";
      const url = new URL(window.location.href);
      url.searchParams.delete("room");
      window.history.replaceState({}, "", url);
    } catch (error) {
      toast(error.message);
    }
  }
  leaveButton?.addEventListener("click",leaveClassroom);

  async function createRoom() {
    try {
      const result = await roomRequest(createRoomUrl);
      await joinRoom(result.code);
    } catch (error) {
      toast(error.message);
    }
  }

  async function joinRoom(code) {
    const normalized = String(code || "").trim().toUpperCase();
    if (!/^[A-F0-9]{6}$/.test(normalized)) {
      toast("房间编号应为 6 位字母或数字。");
      return;
    }
    try {
      const sceneSlug = window.location.pathname.split("/").filter(Boolean).at(-1);
      const joined = await roomRequest(roomUrl(normalized, "join"), {scene_slug: sceneSlug});
      if (joined.scene_slug !== sceneSlug) {
        throw new Error("请进入该房间对应的场景后再加入。");
      }
      if (activeRoom !== normalized) {
        pendingRoomState = undefined;
        pendingRoomAnimation = undefined;
        renderRoomMembers([]);
        renderRoomMessages([]);
        motion.roomVersion = 0;
        localMemberId = undefined;
        classroomHost = undefined;
        classroom?.room(false);
        classroom?.room(true);
        if (leaveButton) leaveButton.hidden = false;
      }
      activeRoom = normalized;
      if (thirdPersonToggle) thirdPersonToggle.hidden = false;
      if (roomCopy) roomCopy.hidden = false;
      roomJoinForm.querySelector("input").value = normalized;
      if (roomActionBar) roomActionBar.hidden = false;
      if (roomJoystick) roomJoystick.hidden = false;
      roomState.textContent = "在线同步中";
      roomCodeLabel.textContent = `房间编号：${normalized}`;
      const url = new URL(window.location.href);
      url.searchParams.set("room", normalized);
      window.history.replaceState({}, "", url);
      connectRoomSocket(normalized);
      await syncRoom();
      if (roomSyncTimer) window.clearInterval(roomSyncTimer);
      roomSyncTimer = window.setInterval(syncRoom, 3000);
    } catch (error) {
      toast(error.message);
    }
  }

  async function syncRoom() {
    if (!activeRoom || roomSyncPending) return;
    roomSyncPending = true;
    const requestedRoom = activeRoom;
    try {
      if (sendSocketPresence()) {
        if (requestedRoom === activeRoom) roomState.textContent = "实时同步中";
        return;
      }
      const result = await roomRequest(roomUrl(requestedRoom, "sync"), currentPresence());
      if (requestedRoom !== activeRoom) return;
      roomState.textContent = "在线同步中";
      applyRoomState(result);
    } catch (error) {
      if (requestedRoom === activeRoom) roomState.textContent = "同步中断";
    } finally {
      roomSyncPending = false;
    }
  }

  async function renderRemoteMembers(members) {
    const snapshot = ++lastRemoteSnapshot;
    const memberKey = (member) => String(member.member_id ?? member.name);
    const currentNames = new Set(members.map(memberKey));
    for (const [name, marker] of [...remoteMarkers]) {
      if (!currentNames.has(name)) {
        scene.remove(marker);
        marker.userData.mixer?.stopAllAction();
        remoteMarkers.delete(name);
      }
    }
    for (const [index, member] of members.entries()) {
      if (!member.position || typeof member.position.x !== "number") continue;
      if (member.is_self === true || (member.is_self === undefined && member.name === currentDisplayName)) continue;
      const id = memberKey(member);
      let marker = remoteMarkers.get(id);
      if (!marker) {
        marker = new THREE.Group();
        try {
          const avatar = await loadRemoteAvatar();
          if (snapshot !== lastRemoteSnapshot) return;
          marker = makeAvatar(avatar);
        } catch {
          if (snapshot !== lastRemoteSnapshot) return;
          const body = new THREE.Mesh(
            new THREE.CapsuleGeometry(0.16, 0.7, 6, 12),
            new THREE.MeshStandardMaterial({
              color: index % 2 ? 0x5da7c5 : 0xc7a45d,
              emissive: 0x102a3a,
            }),
          );
          body.position.y = 0.55;
          marker.add(body);
        }
        if (remoteMarkers.has(id)) marker = remoteMarkers.get(id);
        else {
          remoteMarkers.set(id, marker);
          scene.add(marker);
        }
      }
      marker.position.set(
        member.position.x,
        Math.max(0, member.position.y - 1.7),
        member.position.z,
      );
      marker.rotation.y = Number(member.heading || 0);
      marker.userData.remoteMotion = member.actor_motion || "idle";
    }
  }

  canvas.addEventListener("pointerdown", event => {
    guidedRoute = null;
    lastInteraction = Date.now();
    pointerStart = [event.clientX,event.clientY];
    pointerDragged = false;
  });
  canvas.addEventListener("pointerdown", (event) => {
    if (!roamEnabled || (event.pointerType === "mouse" && event.button !== 0)) return;
    lookPointer = { x: event.clientX, y: event.clientY };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (pointerStart && Math.hypot(event.clientX-pointerStart[0],event.clientY-pointerStart[1])>6) pointerDragged=true;
    if (!roamEnabled || !lookPointer) return;
    const dx = event.clientX - lookPointer.x;
    const dy = event.clientY - lookPointer.y;
    lookPointer = { x: event.clientX, y: event.clientY };
    yaw -= dx * 0.0035;
    pitch = THREE.MathUtils.clamp(pitch - dy * 0.003, -1.35, 1.35);
    camera.rotation.set(pitch, yaw, 0, "YXZ");
  });
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
    canvas.addEventListener(type, () => { lookPointer = null; pointerStart = null; });
  }
  window.addEventListener("blur", () => { pressedMoves.clear(); joystick.set(0, 0); lookPointer = null; });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { pressedMoves.clear(); joystick.set(0, 0); lookPointer = null; }
  });
  roomActionBar?.addEventListener("click", event => {
    const name = event.target.closest("[data-room-action]")?.dataset.roomAction;
    if (!activeRoom || !name) return;
    if (name === "run") {
      running = !running;
      runButton.setAttribute("aria-pressed", String(running));
    } else if (Object.hasOwn(gestures, name) && gesture?.name !== name) {
      gesture = {name, started: performance.now()};
    }
  });
  let joystickOrigin;
  joystickPad?.addEventListener("pointerdown", event => {
    if (!roamEnabled || !activeRoom || joystickOrigin) return;
    joystickOrigin = {id: event.pointerId, x: event.clientX, y: event.clientY};
    joystickPad.setPointerCapture(event.pointerId);
  });
  joystickPad?.addEventListener("pointermove", event => {
    if (joystickOrigin?.id !== event.pointerId || !roamEnabled || !activeRoom) return;
    joystick.set((event.clientX - joystickOrigin.x) / 32, (event.clientY - joystickOrigin.y) / 32);
    if (joystick.length() < .15) joystick.set(0, 0);
    joystick.clampLength(0, 1);
  });
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
    joystickPad?.addEventListener(type, event => {
      if (joystickOrigin?.id !== event.pointerId) return;
      joystickOrigin = undefined;
      joystick.set(0, 0);
    });
  }
  canvas.addEventListener("click", event => {
    if (partySpace) {
      if (!pointerDragged) partySpace.click(event,canvas);
    } else hitHotspot(event);
  });
  rootElement.querySelector("[data-roam-toggle]").addEventListener("click", () => {
    setRoam(!roamEnabled);
  });
  rootElement.querySelectorAll("[data-move]").forEach((button) => {
    const start = (event) => {
      event.preventDefault();
      pressedMoves.add(button.dataset.move);
    };
    const stop = (event) => {
      event.preventDefault();
      pressedMoves.delete(button.dataset.move);
    };
    button.addEventListener("pointerdown", start);
    button.addEventListener("pointerup", stop);
    button.addEventListener("pointercancel", stop);
    button.addEventListener("pointerleave", stop);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key==="Escape" || (roamEnabled && "wasd".includes(event.key.toLowerCase()) && event.key.length===1)) guidedRoute=null;
    if (event.key==="Escape" && !rootElement.querySelector("[data-space-reader]")?.open) partySpace?.close();
    if (!roamEnabled || event.target?.closest?.("input, textarea, select, [contenteditable=true], [data-party-space]")) return;
    const key = event.key.toLowerCase();
    const map = { w: "forward", a: "left", s: "backward", d: "right" };
    if (map[key]) {
      event.preventDefault();
      pressedMoves.add(map[key]);
    }
  });
  document.addEventListener("keyup", (event) => {
    const key = event.key.toLowerCase();
    const map = { w: "forward", a: "left", s: "backward", d: "right" };
    if (map[key]) pressedMoves.delete(map[key]);
  });
  rootElement.querySelector("[data-create-room]")?.addEventListener("click", createRoom);
  roomJoinForm.addEventListener("submit", (event) => {
    event.preventDefault();
    joinRoom(roomJoinForm.querySelector("input").value);
  });
  roomCopy?.addEventListener("click", async () => {
    if (!activeRoom) return;
    const link = new URL(window.location.pathname, window.location.origin);
    link.searchParams.set("room", activeRoom);
    try {
      await navigator.clipboard.writeText(link.href);
      toast("已复制房间链接，请发送给本房间的参与者。");
    } catch {
      toast("无法自动复制，请复制浏览器地址栏中的房间链接。");
    }
  });
  roomChatForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    const input = roomChatForm.querySelector("input");
    const text = input.value.trim();
    if (!text) return;
    if (roomSocket?.readyState === WebSocket.OPEN) {
      roomSocket.send(JSON.stringify({ type: "chat", text }));
      input.value = "";
    } else {
      toast("实时通道尚未连接，消息未发送。");
    }
  });

  const observer = new ResizeObserver(() => {
    const rect = wrap.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    renderer.setSize(rect.width, rect.height, false);
    camera.aspect = rect.width / rect.height;
    camera.fov = camera.aspect < 1
      ? THREE.MathUtils.radToDeg(
        2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(25)) / camera.aspect),
      )
      : 50;
    camera.updateProjectionMatrix();
  });
  observer.observe(wrap);

  let measuredFrames = 0;
  let windowStarted = performance.now();
  let firstFrame = true;
  function samplePerformance(now) {
    if (firstFrame) {
      canvas.dataset.loadMs = Math.round(now - loadStarted);
      firstFrame = false;
    }
    measuredFrames++;
    if (now - windowStarted < 1000) return;
    canvas.dataset.fps = (measuredFrames * 1000 / (now - windowStarted)).toFixed(1);
    canvas.dataset.drawCalls = renderer.info.render.calls;
    canvas.dataset.triangles = renderer.info.render.triangles;
    canvas.dataset.textures = renderer.info.memory.textures;
    measuredFrames = 0;
    windowStarted = now;
  }

  let frameId = 0;
  function animate() {
    if (offlineExpired) {
      disposeViewer();
      return;
    }
    frameId = requestAnimationFrame(animate);
    const now = performance.now();
    const delta = Math.min((now - lastFrameTime) / 1000, .1);
    motion.update(delta);
    const doorOpening = updateEntryDoor(delta);
    if (guidedRoute) {
      const point=guidedRoute.points[guidedRoute.index];
      const direction=point.clone().sub(camera.position);
      const distance=direction.length();
      if(distance<.075){
        camera.position.copy(point);
        guidedRoute.index++;
        if(guidedRoute.index>=guidedRoute.points.length){
          const complete=guidedRoute.complete;
          guidedRoute=null;
          complete();
        }
      }else{
        const next=camera.position.clone().addScaledVector(direction,Math.min(1,4.5*Math.min(delta,.05)/distance));
        if (!collidesAt(next)) {
          camera.position.copy(next);
          const heading=Math.atan2(-direction.x,-direction.z);
          yaw+=.12*Math.atan2(Math.sin(heading-yaw),Math.cos(heading-yaw));
          camera.rotation.set(0,yaw,0,"YXZ");
          rootElement.querySelector("[data-roam-position]").textContent =
            `X ${camera.position.x.toFixed(1)} · Z ${camera.position.z.toFixed(1)}`;
        } else if (!doorOpening || collidesAt(next, true)) {
          guidedRoute=null;
          toast("通道暂时受阻，自动步行已停止。");
        }
      }
    } else updateRoam(Math.min(delta, .05));
    if (partyHistory && roamEnabled) partyHistory.track(camera.position);
    tour?.update(Math.min(delta, .05));
    if (!tour?.active()) checkMediaRules(now);
    lastFrameTime = now;
    if (!roamEnabled) orbit.update();
    const previousMotion = localMotion;
    const stepped = lastLocalPosition && camera.position.distanceToSquared(lastLocalPosition) > .000001;
    if (gesture && now - gesture.started >= gestures[gesture.name] * 1000) gesture = undefined;
    localMotion = (activeRoom && gesture?.name) || (roamEnabled && stepped
      ? activeRoom && running ? "run" : "walk"
      : "idle");
    (lastLocalPosition ??= new THREE.Vector3()).copy(camera.position);
    for (const avatar of remoteMarkers.values()) animateAvatar(avatar, avatar.userData.remoteMotion, delta);
    displayCamera.copy(camera, false);
    if (!thirdPerson && roamEnabled && gesture?.name === "jump") {
      const height = jumpHeight((now - gesture.started) / (gestures.jump * 1000));
      cameraProbe.copy(camera.position);
      cameraProbe.y += height;
      if (!collidesAt(cameraProbe)) displayCamera.position.y += height;
    }
    if (thirdPerson && localAvatar) {
      localAvatar.position.copy(camera.position);
      localAvatar.position.y -= eyeHeight;
      localAvatar.rotation.y = yaw;
      animateAvatar(localAvatar, localMotion, delta);
      thirdPersonTarget.copy(camera.position);
      thirdPersonTarget.y -= .35;
      thirdPersonOffset.set(.45, .61, 3.15).applyAxisAngle(THREE.Object3D.DEFAULT_UP, yaw);
      for (let scale = .1; scale <= 1.01; scale += .10) {
        cameraProbe.copy(camera.position).addScaledVector(thirdPersonOffset, scale);
        if (collidesAt(cameraProbe)) break;
        displayCamera.position.copy(cameraProbe);
      }
      displayCamera.lookAt(thirdPersonTarget);
    }
    displayCamera.updateMatrixWorld();
    for (const avatar of remoteMarkers.values()) {
      // Keep the character visible as soon as it clears the camera's near plane.
      avatar.visible = Math.hypot(avatar.position.x - displayCamera.position.x,
        avatar.position.z - displayCamera.position.z) > playerRadius;
    }
    if (activeRoom && (localMotion !== previousMotion || (stepped && now >= nextPositionUpdate))) {
      if (sendSocketPresence()) nextPositionUpdate = now + 350;
    }
    partySpace?.update(now);
    const interactionBlocksAuto = tour?.active() || !galleryPanel?.hidden || spaceReader?.open || motion.share?.checked
      || Boolean(activeRoom && motion.active?.roomControlled);
    proximity?.update(now, roamEnabled, interactionBlocksAuto,
      entryDoorTarget ? entryDoorId : undefined);
    markers.forEach((marker) => {
      marker.rotation.y += 0.004;
    });
    diagnostic?.beforeDraw();
    renderer.render(scene, displayCamera);
    diagnostic?.afterDraw(now, displayCamera, motion);
    samplePerformance(now);
  }

  function disposeViewer() {
    let error;
    try {
      proximity?.dispose();
      motion.dispose();
      renderer.dispose();
    } catch (cause) {
      error = String(cause.message || cause).slice(0, 180);
      throw cause;
    } finally {
      diagnostic?.record("objects-unloaded", {count: definition.objects.length});
      diagnostic?.dispose(error);
    }
  }

  window.addEventListener("pagehide", event => {
    tour?.dispose();
    cancelAnimationFrame(frameId);
    if (!event.persisted) {
      disposeViewer();
    }
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted && loading.hidden) {
      lastFrameTime = performance.now();
      animate();
    }
  });

  loading.querySelector("[data-loading-retry]").addEventListener("click", () => window.location.reload());
  const invitedRoom = new URLSearchParams(window.location.search).get("room");
  if (invitedRoom && rootElement.dataset.offlineScene !== "1") joinRoom(invitedRoom);

  loadObjects()
    .then(() => {
      if (leaderModel && navigationFloor) {
        const obstacles = scene.children.filter(object => object.isGroup && object.visible
          && object !== navigationFloor && object !== leaderModel.wrapper && !visitingActors.includes(object))
          .map(object => new THREE.Box3().setFromObject(object)).filter(box => !box.isEmpty());
        const hasFloor = walkingFloorColliders.length > 0 || collisionProxies.length > 0;
        guideWalk = makeGuideWalk({...leaderModel, floor: navigationFloor, floorColliders: hasFloor,
          obstacles: [...obstacles, ...walkingFloorColliders],
          actors: visitingActors.map(object => new THREE.Box3().setFromObject(object)).filter(box => !box.isEmpty()),
          playerPosition: () => camera.position, collidesAt});
      }
      const practiceClip = parseJSONScript("xr-practice-clip", "");
      motion.initialize({display: !practiceClip && !rootElement.querySelector("[data-offline-practice]")});
      if (gallery && galleryModel) {
        if (entryDoorButton && !practiceClip && !rootElement.querySelector("[data-offline-practice]")) {
          const restOpen = ["entrance_glass_door", "rv_door", "lh_door"].includes(entryDoorId);
          entryDoorTarget = motion.configureEntranceDoor(entryDoorId, restOpen);
          entryDoorButton.hidden = !entryDoorTarget;
        }
        function focusGallery(position,target,{seated=false}={}) {
          guidedRoute=null;
          const eye = new THREE.Vector3().fromArray(position);
          if (!seated && collidesAt(eye)) return false;
          if (roamEnabled) setRoam(false);
          camera.position.copy(eye);
          orbit.target.fromArray(target);
          orbit.update();
          return true;
        }
        const evidence = gallery.scene === "007" ? setupEvidenceScreen() : null;
        classroom = setupClassroom(rootElement,gallery,{focus:focusGallery,request:classroomRequest,evidence});
        partyHistory = mountPartyHistory(rootElement, gallery, {
          classroomArea(name) {
            rootElement.querySelector(`[data-classroom-${name}]`)?.scrollIntoView({block:"start"});
          },
          profile: rootElement.dataset.learningProfile,
          focus:focusGallery,
          exhibit(id) {
            const isNew = gallery.scene && !gallery.exhibits.find(item=>item.id===id)?.legacy;
            partySpace?.open((isNew ? (gallery.assetPrefix || "lh-") : "exhibit-")+id);
          },
          previewStep(clip,fraction) {
            if (!motion.selectById("base-scene",clip)) return;
            motion.focus();
            motion.seek(motion.active.clip.duration*fraction);
          },
          play(clip) {
            if (!motion.selectById("base-scene",clip)) return;
            motion.focus();
            motion.start(false);
          },
          toggle() {
            if (["party-history-guide","lh-guide","rv-guide","rv-tech","rv-resident"].includes(motion.active?.meta.asset_id)
              || (classroom && motion.active?.meta.asset_id==="DigitalStation")
              || (wing && motion.active?.meta.asset_id==="wg-guide")) motion.toggle();
          },
          quality(level) {
            const scale = level === "light" ? .85 : level === "sharp" ? 2 : mobileProfile ? 1.35 : 2;
            renderer.setPixelRatio(Math.min(window.devicePixelRatio,scale));
          },
          inspectExhibit,
          motion,
          model:galleryModel,
          navigate(destination, complete) {
            const points=localHistoryRoute(camera.position,destination,point=>collidesAt(point,true),gallery.routeBounds);
            if(!points.length)return false;
            if(!roamEnabled)setRoam(true);
            if(!roamEnabled)return false;
            guidedRoute={points,index:0,complete};
            return true;
          },
          stopNavigation() { guidedRoute=null; },
          lighting(night) {
            key.intensity=night ? .55 : 3.1;
            fill.intensity=night ? .40 : 1.2;
            scene.background.set(night ? 0x23354e : 0xbdd4dd);
            scene.fog.color.copy(scene.background);
          },
          tractorInput() { return tractorPractice(); },
          growLight(on) { if(growLamp)growLamp.intensity=on ? 14 : 0; },
        });
        partySpace = mountPartySpace(rootElement,gallery,definition.hotspots,displayCamera,galleryModel,motion,{
          onOpen(item) {
            pressedMoves.clear();
            lastHotspot=item.id;
            lastInteraction=Date.now();
          },
          preview:inspectExhibit,
          panel:partyHistory.openPanel,
          navigate:partyHistory.navigate,
          focus:focusGallery,
          classroomControls:classroom?.controls,
          focusHotspot,
        });
        proximity = new SceneProximity(camera, motion, partySpace, definition.environment?.proximity_playback);
      }
      renderHotspotNavigation();
      if (practiceClip && motion.selectById("base-scene", practiceClip)) {
        motion.focus();
        motion.loop.checked = false;
        if (document.getElementById("xr-practice-task")) connectPracticePlayer(motion);
      }
      const offlinePanel = rootElement.querySelector("[data-offline-practice]");
      if (offlinePanel) {
        mountOfflinePractice(offlinePanel, parseJSONScript("xr-offline-practice", {}), motion, trackPracticePlayer(motion));
      }
      const entryRule = mediaRules.find(item => item.media_event === "start");
      if (entryRule) showTeachingMedia(entryRule);
      checkCompletedPractices();
      window.addEventListener("focus", checkCompletedPractices);
      loading.hidden = true;
      animate();
      if (trackLearning) {
        heartbeat();
        setInterval(heartbeat, 30000);
      }
      roomSceneReady = true;
      if (activeRoom) classroom?.room(true);
      motion.receive(pendingRoomAnimation);
      if (pendingRoomState) applyRoomState(pendingRoomState);
      pendingRoomState = undefined;
      pendingRoomAnimation = undefined;
    })
    .catch(error => {
      diagnostic?.record("load-failed", {error: String(error.message || error).slice(0, 180)});
      loading.querySelector("[data-loading-title]").textContent = "场景暂时无法加载";
      loading.querySelector("[data-loading-detail]").textContent = "请检查网络连接和场景访问权限，然后重试。";
      loading.querySelector("[data-loading-retry]").hidden = false;
    });
}

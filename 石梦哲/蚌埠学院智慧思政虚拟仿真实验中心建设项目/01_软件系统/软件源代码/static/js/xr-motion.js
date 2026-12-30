import * as THREE from "three";

const option = (value, label) => new Option(label, value);

// The authored loops use matching poses except for the explicitly listed
// reversals. Keep visits, doors, lessons and choices under their existing controls.
const showcaseMotions = new Map(Object.entries({
  book_page_turn: "alternate", document_open: "alternate", printing_press: "repeat",
  archive_open: "alternate", wing_002_signals: "repeat",
  spirit_network: "alternate", wing_003_mountain: "repeat", wing_003_science: "alternate",
  bicycle_drive: "crank", machine_cycle: "repeat", wing_004_rail: "alternate",
  rail_motion: "alternate", robot_pick_place: "alternate", satellite_deploy: "alternate",
  solar_tracker: "repeat", wing_005_precision: "alternate", wing_005_manufacturing: "alternate",
  scroll_unroll: "alternate", wing_006_weaving: "alternate",
  law_book_turn: "alternate", justice_scales: "repeat",
  classroom_display: "alternate",
  farm_tractor_motion: "alternate", greenhouse_vent: "repeat", rv_water: "alternate",
  rv_belt: "alternate", rv_sort: "repeat", rv_pack: "repeat", rv_drone_patrol: "repeat",
  boat_route: "alternate", lh_train: "alternate", lh_bells: "repeat", lh_gong: "repeat",
  lh_page: "alternate", lh_folder: "alternate",
}));
const idleClip = id => /(?:^|_)idle$/.test(id);
const guideGesture = id => /^(?:(?:wing_\d+_|rv_)?guide|rv_tech|rv_resident)_(welcome|point|nod|speak|finish)$/.test(id)
  || id === "classroom_talk";
// The courtroom contains its own rig in addition to the foyer guide.
const venueCharacterMesh = /^(?:PHGuide(?:Tech|Resident)?|WingGuide\d{3}|ClassroomGuide|CourtRole)DH_/;

function guideBounds(mesh) {
  const {position, skinIndex, skinWeight} = mesh.geometry.attributes;
  const bones = mesh.skeleton.bones;
  const boxes = bones.map(() => new THREE.Box3());
  const vertex = new THREE.Vector3(), point = new THREE.Vector3();
  const indices = new THREE.Vector4(), weights = new THREE.Vector4();
  // Skinning is a weighted sum inside the union of the influenced bone bounds.
  // Build the local envelopes once, then update only the handful of used bones.
  for (let i = 0; i < position.count; i++) {
    vertex.fromBufferAttribute(position, i).applyMatrix4(mesh.bindMatrix);
    indices.fromBufferAttribute(skinIndex, i);
    weights.fromBufferAttribute(skinWeight, i);
    for (let axis = 0; axis < 4; axis++) {
      if (weights.getComponent(axis) <= 0) continue;
      const joint = indices.getComponent(axis);
      boxes[joint].expandByPoint(point.copy(vertex).applyMatrix4(mesh.skeleton.boneInverses[joint]));
    }
  }
  const used = boxes.map((box, index) => ({box, bone: bones[index]})).filter(({box}) => !box.isEmpty());
  const local = new THREE.Box3(), transformed = new THREE.Box3();
  const matrix = new THREE.Matrix4(), inverse = new THREE.Matrix4();
  mesh.boundingBox = local;
  mesh.boundingSphere = new THREE.Sphere();
  return () => {
    mesh.updateWorldMatrix(true, false);
    if (mesh.bindMode === THREE.AttachedBindMode) inverse.copy(mesh.matrixWorld).invert();
    else inverse.copy(mesh.bindMatrixInverse);
    local.makeEmpty();
    for (const {box, bone} of used) {
      matrix.multiplyMatrices(inverse, bone.matrixWorld);
      local.union(transformed.copy(box).applyMatrix4(matrix));
    }
    local.getBoundingSphere(mesh.boundingSphere);
  };
}

export class SceneMotion {
  constructor(panel, hooks = {}) {
    this.panel = panel;
    this.hooks = hooks;
    this.items = [];
    this.roomVersion = 0;
    this.active = null;
    this.mixers = new Map();
    this.displays = new Map();
    this.running = new Set();
    this.paused = false;
    this.finishedOverride = null;
    this.taskHolds = new Set();
    this.bounds = new THREE.Box3();
    this.global = hooks.global;
    this.global?.addEventListener("click", () => this.setGlobalPaused(!this.paused));
    this.part = panel.querySelector("[data-motion-part]");
    this.clip = panel.querySelector("[data-motion-clip]");
    this.playButton = panel.querySelector("[data-motion-play]");
    this.status = panel.querySelector("[data-motion-status]");
    this.description = panel.querySelector("[data-motion-description]");
    this.steps = panel.querySelector("[data-motion-steps]");
    this.slider = panel.querySelector("[data-motion-time]");
    this.timeLabel = panel.querySelector("[data-motion-time-label]");
    this.speed = panel.querySelector("[data-motion-speed]");
    this.loop = panel.querySelector("[data-motion-loop]");
    this.syncLabel = panel.querySelector("[data-motion-sync-label]");
    this.share = panel.querySelector("[data-motion-sync]");
    this.part.addEventListener("change", () => this.populateClips());
    this.clip.addEventListener("change", () => this.select(this.clip.value));
    this.playButton.addEventListener("click", () => this.toggle());
    panel.querySelector("[data-motion-stop]").addEventListener("click", () => this.stop());
    panel.querySelector("[data-motion-focus]").addEventListener("click", () => this.focus());
    this.slider.addEventListener("input", () => this.seek(Number(this.slider.value)));
    this.slider.addEventListener("change", () => this.changed());
    this.loop.addEventListener("change", () => this.setOptions());
    this.speed.addEventListener("change", () => this.setOptions());
    this.share?.addEventListener("change", () => {
      if (this.share.checked && this.active?.display) {
        const state = this.active;
        const time = state.action.time;
        this.select(state.key, "", false, true);
        this.speed.value = String(state.playbackSpeed);
        this.loop.checked = state.looping;
        if (state.status === "playing") this.start(false);
        if (state.status !== "stopped") this.seek(time % this.active.clip.duration, false);
      }
      this.changed();
    });
  }

  register(item, model, gltf, config = [], showcase = false) {
    if (!item.visible || !gltf.animations.length) return;
    const mixer = new THREE.AnimationMixer(model);
    const byName = new Map(config.map(value => [value.id, value]));
    const bounds = [], bones = new Set();
    if (showcase) model.traverse(node => {
      if (!node.isSkinnedMesh || !venueCharacterMesh.test(node.name)) return;
      bounds.push(guideBounds(node));
      for (const bone of node.skeleton.bones) bones.add(bone);
    });
    this.mixers.set(mixer, {model, bounds, bones});
    const configuredTakes = config.filter(value => Array.isArray(value.take_frames));
    const clips = gltf.animations.filter(clip => !configuredTakes.some(value => value.id === clip.name));
    clips.push(...configuredTakes.map(value => THREE.AnimationUtils.subclip(
      gltf.animations[0], value.id, ...value.take_frames,
    )));
    for (const clip of clips) {
      const meta = byName.get(clip.name);
      if (!meta) continue;
      const displayMode = showcase && !["classroom_walk", "classroom_talk"].includes(meta.id)
        ? showcaseMotions.get(meta.id) || (meta.loop ? "repeat" : null) : null;
      this.items.push({key: item.id + "/" + clip.name, object: item.id,
        part: item.id + "/" + meta.asset_id, partName: meta.asset_title || meta.title,
        clip, meta, mixer, model, displayMode, tracks: new Set(clip.tracks.map(track => track.name)),
        colliders: (meta.collision_nodes || []).map(name => model.getObjectByName(name)).filter(Boolean)});
    }
    mixer.addEventListener("finished", event => {
      if (this.active?.action !== event.action) {
        for (const state of this.displays.values()) {
          if (state.action === event.action) state.status = "paused";
        }
        return;
      }
      this.active.status = "paused";
      this.status.textContent = "演示完成。可复原后重新观察。";
      this.render();
      this.panel.dispatchEvent(new CustomEvent("xr-animation-finished", {
        bubbles: true,
        detail: {id: this.active.meta.id, objectId: this.active.object},
      }));
      if (!this.active.automatic) this.changed();
      if (this.active.releaseAtEnd || this.active.key === this.entranceDoor?.key
          || (this.exhibition && guideGesture(this.active.meta.id))) {
        this.finishedOverride = this.active;
      }
    });
  }

  initialize({display = true} = {}) {
    this.exhibition = display && this.items.some(entry => entry.displayMode);
    for (const entry of this.items) {
      if (!this.exhibition || !entry.displayMode) continue;
      const clip = entry.displayMode === "crank" ? this.crankCycle(entry.clip) : entry.clip;
      const action = entry.mixer.clipAction(clip);
      const state = {...entry, clip, action, status: "playing", display: true,
        looping: true, playbackSpeed: 1};
      this.displays.set(entry.key, state);
      this.configureAction(state);
      action.play();
    }
    if (this.global) {
      this.global.hidden = !this.displays.size;
      this.setGlobalPaused(false);
    }
    const parts = new Map(this.items.map(entry => [entry.part, entry.partName]));
    this.panel.hidden = !parts.size;
    if (!parts.size) return;
    this.part.replaceChildren(...[...parts].map(([key, label]) => option(key, label)));
    this.populateClips();
    this.update(0);
  }

  crankCycle(clip) {
    // The bicycle take ends at a half-turn. Continue the same rotation
    // for a second half instead of snapping the pedal assembly backwards.
    const tracks = clip.tracks.map(track => {
      if (!track.name.endsWith(".quaternion")) return track.clone();
      const {times, values} = track;
      const start = new THREE.Quaternion().fromArray(values);
      const halfTurn = new THREE.Quaternion().fromArray(values, values.length - 4).multiply(start.invert());
      const sample = new THREE.Quaternion();
      const result = Array.from(values);
      for (let index = 1; index < times.length; index++) {
        result.push(...sample.fromArray(values, index * 4).premultiply(halfTurn).toArray());
      }
      return new THREE.QuaternionKeyframeTrack(track.name,
        [...times, ...Array.from(times.slice(1), time => time + clip.duration)], result);
    });
    return new THREE.AnimationClip(clip.name + "/display", clip.duration * 2, tracks);
  }

  setGlobalPaused(value) {
    this.paused = value;
    if (!this.global) return;
    this.global.textContent = value ? "继续全部动画" : "暂停全部动画";
    this.global.setAttribute("aria-pressed", String(value));
    this.global.title = value ? "场馆动画已暂停" : "场馆动画播放中";
  }

  populateClips(preferred, note = "", task = false, room = false) {
    const values = this.items.filter(entry => entry.part === this.part.value);
    this.clip.replaceChildren(...values.map(entry => option(entry.key, entry.meta.title)));
    return this.select(preferred || this.clip.value, note, task, room);
  }

  select(key, note = "", task = false, room = false) {
    const entry = this.items.find(value => value.key === key);
    if (!entry) return false;
    if (this.active?.key === key && Boolean(this.active.task) === task
        && (this.active.display || this.active.task) && !room) {
      if (note) this.description.textContent = note;
      return true;
    }
    if (this.active && !this.active.display) this.releaseForeground();
    const display = this.displays.get(key);
    const override = (task || room) && display;
    if (override && !entry.overrideClip) entry.overrideClip = entry.clip.clone();
    this.active = (!task && !room && display) || {...entry, task,
      action: entry.mixer.clipAction(override ? entry.overrideClip : entry.clip),
      status: "stopped", playbackSpeed: 1, looping: Boolean(entry.meta.loop)
        && !(this.exhibition && guideGesture(entry.meta.id))};
    this.clip.value = key;
    this.description.textContent = note || entry.meta.teaching || "";
    this.steps.replaceChildren(...(entry.meta.steps || []).map(text => {
      const item = document.createElement("li");
      item.textContent = text;
      return item;
    }));
    this.speed.value = String(this.active.playbackSpeed);
    this.loop.checked = this.active.looping;
    this.slider.max = this.active.clip.duration;
    this.status.textContent = "";
    this.render();
    return true;
  }

  configureEntranceDoor(id, openAtStart) {
    const entry = this.items.find(item => item.object === "base-scene" && item.meta.id === id);
    if (!entry?.colliders.length || !entry.meta.focus?.target) return null;
    // Keep the entrance pose independent of the animation panel and its teaching clips.
    const action = entry.mixer.clipAction(entry.clip.clone());
    action.play();
    action.paused = true;
    const midpoint = entry.clip.duration / 2;
    this.entranceDoor = {...entry, action, openTime: openAtStart ? 0 : midpoint,
      closedTime: openAtStart ? midpoint : 0};
    return entry.meta.focus.target;
  }

  updateEntranceDoor(open, delta) {
    const door = this.entranceDoor;
    if (!door || this.paused || !door.action.enabled) return false;
    const target = open ? door.openTime : door.closedTime;
    const distance = target - door.action.time;
    if (!distance) return false;
    const step = delta * 1.6;
    door.action.time = Math.abs(distance) <= step ? target : door.action.time + Math.sign(distance) * step;
    this.stepMixer(door.mixer, 0);
    return open && door.action.time !== target;
  }

  setEntranceDemo(state, playing) {
    const door = this.entranceDoor;
    if (door?.key !== state.key) return;
    if (!playing && !door.action.enabled) {
      const time = state.action.time;
      door.action.time = Math.min(time, state.clip.duration - time);
    }
    door.action.enabled = !playing;
  }

  stateFor(objectId, id) {
    const key = objectId + "/" + id;
    return this.active?.key === key ? this.active : this.displays.get(key);
  }

  releaseForeground() {
    const {action, mixer} = this.active;
    this.setEntranceDemo(this.active, false);
    action.stop();
    for (const state of this.displays.values()) {
      state.foregroundHold = false;
      this.refreshDisplayHold(state);
    }
    this.stepMixer(mixer, 0);
  }

  refreshDisplayHold(state) {
    state.held = Boolean(state.foregroundHold || this.taskHolds.has(state.part));
    state.action.enabled = !state.held;
    state.action.paused = state.held || state.status !== "playing";
  }

  holdTaskPart(objectId, assetId) {
    const part = objectId + "/" + assetId;
    this.taskHolds.add(part);
    for (const state of this.displays.values()) this.refreshDisplayHold(state);
    return () => {
      this.taskHolds.delete(part);
      for (const state of this.displays.values()) this.refreshDisplayHold(state);
    };
  }

  endTask(waitForDemo = false) {
    if (!this.active?.task) return;
    if (waitForDemo && this.active.status === "playing" && !this.active.looping) this.active.releaseAtEnd = true;
    else this.stop(false);
  }

  holdConflictingDisplays(state) {
    if (state.display) return;
    for (const display of this.displays.values()) {
      if (display.mixer !== state.mixer || (display.part !== state.part
          && ![...state.tracks].some(track => display.tracks.has(track)))) continue;
      display.foregroundHold = true;
      this.refreshDisplayHold(display);
    }
  }

  selectById(objectId, id, note = "", task = false, room = false) {
    const entry = this.items.find(value => value.object === objectId && value.meta.id === id);
    if (!entry) return false;
    if (this.part.value !== entry.part) {
      this.part.value = entry.part;
      return this.populateClips(entry.key, note, task, room);
    }
    return this.select(entry.key, note, task, room);
  }

  triggerHotspot(hotspot) {
    if (!hotspot.animation_id) return;
    if (this.selectById(hotspot.owner_object_id, hotspot.animation_id, hotspot.animation_note)
        && hotspot.animation_trigger === "play") this.start(false);
  }

  playAutomatic(entry) {
    if (this.paused || this.displays.has(entry.key) || (this.active?.status === "playing" && !this.active.display)
        || !this.selectById(entry.object, entry.meta.id)) return false;
    this.active.automatic = true;
    this.start(false);
    return true;
  }

  pauseAutomatic() {
    if (!this.active?.automatic || this.active.status !== "playing") return;
    this.pause();
    if (this.exhibition && guideGesture(this.active.meta.id)) this.releaseForeground();
  }

  manualControl() {
    this.active.automatic = false;
    this.active.roomControlled = false;
    this.active.tourControlled = false;
    this.hooks.manual?.(this.active.key);
  }

  pause() {
    this.active.action.paused = true;
    this.active.status = "paused";
    this.render();
  }

  configureAction(state) {
    const {action, display, displayMode, looping, playbackSpeed} = state;
    action.clampWhenFinished = true;
    action.timeScale = playbackSpeed;
    const loopMode = display && displayMode === "alternate" ? THREE.LoopPingPong : THREE.LoopRepeat;
    action.setLoop(looping ? loopMode : THREE.LoopOnce, looping ? Infinity : 1);
  }

  applyOptions() {
    this.active.playbackSpeed = Number(this.speed.value);
    this.active.looping = this.loop.checked;
    this.configureAction(this.active);
  }

  setOptions() {
    if (!this.active) return;
    this.manualControl();
    this.applyOptions();
    this.changed();
  }

  start(notify = true) {
    const state = this.active;
    if (!state) return;
    if (state.status === "stopped" || state.action.time >= state.clip.duration) state.action.reset();
    this.setEntranceDemo(state, true);
    this.holdConflictingDisplays(state);
    this.applyOptions();
    state.action.play();
    state.action.paused = false;
    state.status = "playing";
    this.status.textContent = "";
    this.render();
    if (notify) this.changed();
  }

  toggle() {
    if (!this.active) return;
    this.manualControl();
    if (this.active.status !== "playing") {
      this.start();
      return;
    }
    this.pause();
    this.changed();
  }

  seek(time, manual = true) {
    const state = this.active;
    if (!state) return;
    if (manual) this.manualControl();
    if (state.status === "stopped") {
      this.setEntranceDemo(state, true);
      state.action.reset().play();
      this.holdConflictingDisplays(state);
      this.applyOptions();
      state.status = "paused";
    }
    state.action.paused = state.status !== "playing";
    state.action.time = THREE.MathUtils.clamp(time, 0, state.clip.duration);
    this.stepMixer(state.mixer, 0);
    this.render();
  }

  stop(notify = true) {
    if (!this.active) return;
    if (notify) this.manualControl();
    if (this.active.display) {
      this.active.action.stop();
      this.stepMixer(this.active.mixer, 0);
    } else this.releaseForeground();
    this.active.status = "stopped";
    this.status.textContent = "已复原";
    this.render();
    if (notify) this.changed();
  }

  update(delta) {
    if (this.paused) return;
    const running = this.running;
    running.clear();
    for (const state of this.displays.values()) {
      if (!state.held && state.status === "playing") running.add(state.mixer);
    }
    if (this.active?.status === "playing") running.add(this.active.mixer);
    if (delta === 0) for (const mixer of this.mixers.keys()) running.add(mixer);
    for (const mixer of running) this.stepMixer(mixer, delta);
    if (this.finishedOverride) {
      const state = this.finishedOverride;
      this.finishedOverride = null;
      if (state === this.active) this.releaseForeground();
    }
    if (this.active?.status === "playing" && !this.active.held) this.renderTime();
  }

  stepMixer(mixer, delta) {
    mixer.update(delta);
    const {bones, bounds} = this.mixers.get(mixer);
    for (const bone of bones) bone.updateWorldMatrix(true, false);
    for (const updateBound of bounds) updateBound();
  }

  dispose() {
    for (const [mixer, {model}] of this.mixers) {
      mixer.stopAllAction();
      mixer.uncacheRoot(model);
    }
    this.displays.clear();
    this.mixers.clear();
    this.running.clear();
    this.items.length = 0;
    this.active = null;
  }

  collidesAt(position, radius, eyeHeight, planning = false) {
    const door = this.entranceDoor;
    const overlaps = state => state.colliders.some(node => {
      const box = this.bounds.setFromObject(node);
      return box.max.y > .04 && box.min.y < eyeHeight + .08
        && position.x > box.min.x - radius && position.x < box.max.x + radius
        && position.z > box.min.z - radius && position.z < box.max.z + radius;
    });
    if (!planning && door && overlaps(door)) return true;
    const intersects = state => state && state.key !== door?.key && state.status !== "stopped"
      && !state.held && overlaps(state);
    if (intersects(this.active)) return true;
    for (const state of this.displays.values()) {
      if (state !== this.active && intersects(state)) return true;
    }
    return false;
  }

  focus() {
    const {meta, model} = this.active || {};
    if (!meta?.focus) return;
    const world = list => model.localToWorld(new THREE.Vector3(...list));
    this.hooks.focus?.(world(meta.focus.position), world(meta.focus.target));
  }

  roomAvailable(value) {
    this.inRoom = value;
    if (!value && this.share) this.share.checked = false;
    this.render();
  }

  changed() {
    const state = this.active;
    if (!state || state.automatic || !this.inRoom || !state.meta.shared || !this.share?.checked) return;
    this.hooks.send?.({type: "animation", object_id: state.object, clip_id: state.meta.id,
      status: state.status, time: state.action.time, speed: Number(this.speed.value), loop: this.loop.checked});
  }

  receive(state) {
    if (!state || state.version <= this.roomVersion) return;
    this.roomVersion = state.version;
    if (this.share?.checked && this.active?.meta.id === state.clip_id
        && this.active?.object === state.object_id && this.active.status === state.status) return;
    if (!this.selectById(state.object_id, state.clip_id, "", false, true)) return;
    this.active.roomControlled = true;
    this.speed.value = String(state.speed);
    this.loop.checked = Boolean(state.loop);
    if (state.status === "stopped") {
      this.stop(false);
      return;
    }
    const duration = this.active.clip.duration;
    const delay = state.status === "playing" ? Math.max(0, Date.now()/1000 - state.updated_at) : 0;
    const time = state.time + delay * state.speed;
    const position = state.loop ? time % duration : Math.min(time, duration);
    if (state.status === "playing" && (position < duration || state.loop)) this.start(false);
    this.seek(position, false);
    this.status.textContent = "已同步房间教学进度";
  }

  render() {
    const state = this.active;
    if (!state) return;
    this.playButton.textContent = state.status === "playing" ? "暂停" : "播放";
    if (this.syncLabel) this.syncLabel.hidden = !(state.meta.shared && this.inRoom);
    this.renderTime();
  }

  renderTime() {
    const state = this.active;
    const time = state.status === "stopped" ? 0 : state.action.time;
    this.slider.value = time;
    this.timeLabel.value = time.toFixed(1) + " / " + state.clip.duration.toFixed(1) + " 秒";
  }
}

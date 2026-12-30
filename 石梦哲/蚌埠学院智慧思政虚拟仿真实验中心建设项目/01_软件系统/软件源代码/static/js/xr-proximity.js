import * as THREE from "three";

const excludedClips = new Set(["rural_tree_wind"]);
const defaultRanges = {small: 2, exhibit: 3, large: 4.5, guide: 2.75};
const interval = 175;
const cooldown = 4000;
const exitMargin = .75;
const longDemoSeconds = 12;

export class SceneProximity {
  constructor(camera, motion, space, config = {}) {
    this.camera = camera;
    this.motion = motion;
    this.eye = new THREE.Vector3();
    this.point = new THREE.Vector3();
    this.projected = new THREE.Vector3();
    this.forward = new THREE.Vector3();
    this.nextCheck = 0;
    this.nextStart = 0;
    this.stations = new Map();
    this.stationByClip = new Map();
    this.automatic = null;
    this.shortlist = [];
    for (const entry of motion.items) {
      const {meta} = entry;
      const key = entry.object + "/" + meta.hotspot_id;
      const settings = config.hotspots?.[meta.hotspot_id];
      const override = config.clips?.[meta.id];
      if (!meta.hotspot_id || motion.displays.has(entry.key) || excludedClips.has(meta.id) || /(?:^|_)idle$/.test(meta.id)
          || settings === false || override === false) continue;
      const anchor = space.playbackAnchor(entry);
      if (!anchor) continue;
      const range = override ?? settings ?? config.ranges?.[anchor.kind] ?? defaultRanges[anchor.kind];
      const radius = Number.isFinite(range) && range > 0 ? range : defaultRanges[anchor.kind];
      if (!this.stations.has(key)) this.stations.set(key, {clips: [], cursor: 0, consumed: false});
      const station = this.stations.get(key);
      station.clips.push({entry, anchor, radius});
      this.stationByClip.set(entry.key, station);
    }
    for (const station of this.stations.values()) {
      station.clips.sort((a,b) => this.priority(b) - this.priority(a));
    }
  }

  priority({entry, anchor}) {
    const {id} = entry.meta;
    if (anchor.kind === "guide" && /_(?:speak|talk)$/.test(id)) return 3;
    if (anchor.primary === id && !entry.meta.loop) return 2;
    return entry.meta.loop ? 0 : 1;
  }

  manual(key) {
    this.nextStart = performance.now() + cooldown;
    this.automatic = null;
    const station = this.stationByClip.get(key);
    if (!station) return;
    this.camera.getWorldPosition(this.eye);
    if (station.clips.some(clip => this.distance(clip) <= clip.radius + exitMargin)) {
      station.consumed = true;
    }
  }

  distance({anchor}) {
    anchor.locate(this.point);
    return Math.abs(this.eye.y - this.point.y) <= 2.3 ? this.eye.distanceTo(this.point) : Infinity;
  }

  visible({anchor}) {
    anchor.locate(this.point);
    if (this.projected.copy(this.point).sub(this.eye).dot(this.forward) <= 0) return false;
    this.projected.copy(this.point).project(this.camera);
    return Math.abs(this.projected.x) <= 1 && Math.abs(this.projected.y) <= 1
      && Math.abs(this.projected.z) <= 1 && anchor.visible(this.eye, this.point);
  }

  update(now, roaming, blocked, guidedDoor) {
    if (now < this.nextCheck) return;
    this.nextCheck = now + interval;
    this.camera.updateMatrixWorld();
    this.camera.getWorldPosition(this.eye);
    this.camera.getWorldDirection(this.forward);

    const active = this.motion.active;
    const canStart = roaming && !blocked && !this.motion.paused && now >= this.nextStart
      && (active?.status !== "playing" || active.display);
    this.shortlist.length = 0;
    for (const station of this.stations.values()) {
      if (station.consumed) {
        if (station.clips.some(clip => this.distance(clip) <= clip.radius + exitMargin)) continue;
        station.consumed = false;
      }
      if (canStart) {
        for (let offset = 0; offset < station.clips.length; offset++) {
          const index = (station.cursor + offset) % station.clips.length;
          const clip = station.clips[index];
          if (clip.entry.meta.id === guidedDoor) continue;
          const distance = this.distance(clip);
          if (distance <= clip.radius) this.shortlist.push({station, clip, index, distance});
        }
      }
    }

    if (this.automatic) {
      const {clip, station} = this.automatic;
      const active = this.motion.active;
      if (active?.key !== clip.entry.key || active.status !== "playing") this.automatic = null;
      else if (!station.consumed || !roaming) {
        if (this.motion.loop.checked || active.clip.duration >= longDemoSeconds) {
          this.motion.pauseAutomatic();
          this.automatic = null;
        }
      }
    }
    // The shortlist follows each station's rotation order, so the first visible clip is its candidate.
    const available = new Map();
    for (const choice of this.shortlist) {
      if (!available.has(choice.station) && this.visible(choice.clip)) {
        available.set(choice.station, choice);
      }
    }
    const choices = [...available.values()].sort((a, b) => a.distance - b.distance);
    if (!choices.length) return;
    const winner = choices[0];
    if (!this.motion.playAutomatic(winner.clip.entry)) return;
    for (const {station} of choices) station.consumed = true;
    winner.station.cursor = (winner.index + 1) % winner.station.clips.length;
    this.nextStart = now + cooldown;
    this.automatic = winner;
  }

  dispose() {
    this.motion.pauseAutomatic();
    this.automatic = null;
    this.stations.clear();
    this.stationByClip.clear();
    this.shortlist.length = 0;
  }
}

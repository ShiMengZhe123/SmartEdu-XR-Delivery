import { AnimationUtils, Box3, MathUtils, Vector3 } from "three";
import { localHistoryRoute } from "./local-history-navigation.js";

const eyeHeight = 1.7;
const followDistance = 3.5;

export function makeGuideWalk({wrapper, mixer, take, floor, obstacles, actors, playerPosition, collidesAt, floorColliders}) {
  const original = wrapper.position.clone();
  const originalHeading = wrapper.rotation.y;
  const eye = original.clone().add(new Vector3(0, eyeHeight, 0));
  const bounds = new Box3().setFromObject(floor);
  const overlaps = (boxes, point) => boxes.some(box => point.x > box.min.x - .32 && point.x < box.max.x + .32
    && point.z > box.min.z - .32 && point.z < box.max.z + .32
    && point.y > box.min.y + .05 && point.y - eyeHeight < box.max.y - .05);
  const fixedObstacle = point => point.x < bounds.min.x + .35 || point.x > bounds.max.x - .35
    || point.z < bounds.min.z + .35 || point.z > bounds.max.z - .35
    || collidesAt(point) || overlaps(obstacles, point);
  const blocked = point => fixedObstacle(point) || overlaps(actors, point);
  const clip = AnimationUtils.subclip(take, "tour-walk", 50, 90, 24);
  const walk = mixer.clipAction(clip);
  let path = [];

  function reset() {
    walk.stop();
    path = [];
    wrapper.position.copy(original);
    wrapper.rotation.y = originalHeading;
  }

  function plan(point) {
    walk.stop();
    path = [];
    if (!floorColliders || Math.abs(point.position[1] - original.y - 1.45) > .75) return false;
    eye.copy(wrapper.position);
    eye.y += eyeHeight;
    const target = new Vector3(point.position[0], eye.y, point.position[2]);
    if (blocked(eye) || fixedObstacle(target)) return false;
    const candidates = [target];
    if (overlaps(actors, target)) {
      for (const [x, z] of [[-.85, 0], [.85, 0], [0, -.85], [0, .85]]) {
        const near = target.clone().add(new Vector3(x, 0, z));
        if (!blocked(near)) candidates.push(near);
      }
      candidates.shift();
    }
    const extents = [
      Math.max(bounds.min.x, Math.min(eye.x, target.x) - 12),
      Math.min(bounds.max.x, Math.max(eye.x, target.x) + 12),
      Math.max(bounds.min.z, Math.min(eye.z, target.z) - 12),
      Math.min(bounds.max.z, Math.max(eye.z, target.z) + 12),
    ];
    if (extents[1] - extents[0] > 100 || extents[3] - extents[2] > 100) return false;
    for (const candidate of candidates) {
      path = localHistoryRoute(eye, [candidate.x, candidate.z], blocked, extents, true);
      if (path.length) break;
    }
    return path.length > 0;
  }

  function canAttend() {
    const person = playerPosition();
    const foot = wrapper.position;
    if (Math.abs(person.y - foot.y - eyeHeight) > 1.3
      || Math.hypot(person.x - foot.x, person.z - foot.z) > followDistance) return false;
    const at = foot.clone().add(new Vector3(0, eyeHeight, 0));
    for (const amount of [.2, .4, .6, .8]) if (fixedObstacle(at.clone().lerp(person, amount))) return false;
    return true;
  }

  function step(delta, paused) {
    if (paused || !canAttend()) {
      walk.stop();
      return paused ? "paused" : "waiting";
    }
    let remaining = delta * 1.6;
    while (path.length && remaining > 0) {
      const target = path[0];
      const direction = target.clone().sub(eye);
      const distance = direction.length();
      const stride = Math.min(distance, remaining);
      const next = eye.clone().addScaledVector(direction, distance > 0 ? stride / distance : 0);
      if (blocked(next)) { walk.stop(); return "blocked"; }
      if (distance > .0001) {
        const heading = Math.atan2(-direction.x, -direction.z);
        const change = Math.atan2(Math.sin(heading - wrapper.rotation.y), Math.cos(heading - wrapper.rotation.y));
        wrapper.rotation.y += MathUtils.clamp(change, -delta * 8, delta * 8);
        if (!walk.isRunning()) walk.reset().play();
      }
      eye.copy(next);
      wrapper.position.set(eye.x, original.y, eye.z);
      remaining -= stride;
      if (stride >= distance) path.shift();
    }
    if (!path.length) { walk.stop(); return "arrived"; }
    mixer.update(delta);
    return "walking";
  }

  function entry() {
    for (const radius of [1.2, 1.8, 2.4]) {
      for (let angle = 0; angle < Math.PI * 2; angle += Math.PI / 4) {
        const point = original.clone().add(new Vector3(Math.sin(angle) * radius, eyeHeight, Math.cos(angle) * radius));
        if (!blocked(point)) {
          const view = original.clone().add(new Vector3(0, eyeHeight, 0));
          if ([.2, .4, .6, .8].every(t => !blocked(view.clone().lerp(point, t)))) return point;
        }
      }
    }
    return null;
  }

  return {plan, step, reset, entry, position: () => wrapper.position};
}

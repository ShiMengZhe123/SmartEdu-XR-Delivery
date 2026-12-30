import * as THREE from "three";

export const gestures = {jump: .85, wave: 1.7, like: 1.45, dance: 2.45};
const axis = {
  x: new THREE.Vector3(1, 0, 0),
  y: new THREE.Vector3(0, 1, 0),
  z: new THREE.Vector3(0, 0, 1),
};

function jointTrack(body, joint, direction, duration, angles) {
  const bone = body.getObjectByName("DH_" + joint);
  if (!bone) return null;
  const rotation = new THREE.Quaternion();
  const values = angles.flatMap(degrees => bone.quaternion.clone().multiply(
    rotation.setFromAxisAngle(axis[direction], THREE.MathUtils.degToRad(degrees)),
  ).toArray());
  return new THREE.QuaternionKeyframeTrack(bone.name + ".quaternion",
    angles.map((_, index) => duration * index / (angles.length - 1)), values);
}

export function roomActions(body, mixer, take) {
  const idle = THREE.AnimationUtils.subclip(take, "idle", 1, 40, 24);
  const walk = THREE.AnimationUtils.subclip(take, "walk", 50, 90, 24);
  const actions = {
    idle: mixer.clipAction(idle),
    walk: mixer.clipAction(walk),
    run: mixer.clipAction(walk.clone()).setEffectiveTimeScale(1.65),
  };
  const movements = {
    jump: [["hip_L", "x", [0, -22, -28, -20, 0]], ["hip_R", "x", [0, -22, -28, -20, 0]],
      ["knee_L", "x", [0, 34, 48, 34, 0]], ["knee_R", "x", [0, 34, 48, 34, 0]]],
    wave: [["shoulder_R", "z", [0, -110, -115, -110, 0]],
      ["elbow_R", "x", [0, -38, -75, -36, -74, -36, 0]], ["wrist_R", "y", [0, 0, 25, -25, 25, 0, 0]]],
    like: [["shoulder_R", "x", [0, -58, -62, -62, 0]],
      ["elbow_R", "x", [0, -86, -95, -95, 0]], ["wrist_R", "z", [0, 30, 45, 45, 0]]],
    dance: [["spine", "y", [0, -18, 22, -18, 20, 0]], ["shoulder_L", "z", [0, 40, 16, 62, 20, 0]],
      ["shoulder_R", "z", [0, -20, -65, -21, -50, 0]], ["knee_L", "x", [0, 30, 0, 30, 0, 0]],
      ["knee_R", "x", [0, 0, 30, 0, 30, 0]]],
  };
  for (const [name, tracks] of Object.entries(movements)) {
    const duration = gestures[name];
    const keys = tracks.map(track => jointTrack(body, track[0], track[1], duration, track[2])).filter(Boolean);
    actions[name] = mixer.clipAction(new THREE.AnimationClip(name, duration, keys)).setLoop(THREE.LoopOnce, 1);
  }
  return actions;
}

export function jumpHeight(progress) {
  return .46 * Math.sin(Math.PI * THREE.MathUtils.clamp(progress, 0, 1));
}

import assert from "node:assert/strict";
import * as THREE from "../../static/vendor/three/build/three.module.js";
import { createMaterialTinter } from "../../static/js/xr-material-utils.js";

const texture = new THREE.Texture();
const material = new THREE.MeshStandardMaterial({
  color: 0x8b2f36,
  map: texture,
});
const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), material);
const object = new THREE.Group();
object.add(mesh);
const tint = createMaterialTinter(THREE);

tint(object, "#ffffff");
assert.equal(mesh.material.color.getHex(), 0x8b2f36, "white keeps base color");
assert.equal(mesh.material.map, texture, "texture remains attached");

tint(object, "#00ff00");
assert.notEqual(mesh.material.color.getHex(), 0x8b2f36, "non-white tints material");
const tinted = mesh.material.color.clone();

tint(object, "#00ff00");
assert.equal(
  mesh.material.color.getHex(),
  tinted.getHex(),
  "repeated tint is not cumulative",
);

tint(object, "#ffffff");
assert.equal(mesh.material.color.getHex(), 0x8b2f36, "white restores base color");

const multi = new THREE.Mesh(
  new THREE.BoxGeometry(1, 1, 1),
  [
    new THREE.MeshStandardMaterial({ color: 0xff0000 }),
    new THREE.MeshStandardMaterial({ color: 0x0000ff }),
  ],
);
const multiRoot = new THREE.Group();
multiRoot.add(multi);
const multiTint = createMaterialTinter(THREE);
multiTint(multiRoot, "#ffffff");
assert.equal(multi.material[0].color.getHex(), 0xff0000);
assert.equal(multi.material[1].color.getHex(), 0x0000ff);

const first = new THREE.Group();
const second = new THREE.Group();
const firstMesh = new THREE.Mesh(
  new THREE.BoxGeometry(1, 1, 1),
  new THREE.MeshStandardMaterial({ color: 0x123456 }),
);
const secondMesh = new THREE.Mesh(
  new THREE.BoxGeometry(1, 1, 1),
  new THREE.MeshStandardMaterial({ color: 0xabcdef }),
);
first.add(firstMesh);
second.add(secondMesh);
const sharedTint = createMaterialTinter(THREE);
sharedTint(first, "#ff0000");
assert.equal(secondMesh.material.color.getHex(), 0xabcdef, "instances stay independent");

console.log("V2 material tint tests passed");

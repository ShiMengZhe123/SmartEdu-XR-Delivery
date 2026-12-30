import * as THREE from "three";
import {GLTFLoader} from "three/addons/loaders/GLTFLoader.js";

export async function loadVenue(canvas, asset) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: true});
  const camera = new THREE.PerspectiveCamera(52, 1, .1, 150);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x182637);
  scene.add(new THREE.HemisphereLight(0xd7e7f2, 0x392c23, 1.9));
  for (const [color, intensity, position] of [
    [0xfff0d8, 3.1, [8, 15, 10]],
    [0x8bb8d5, 1.2, [-12, 8, -8]],
  ]) {
    const light = new THREE.DirectionalLight(color, intensity);
    light.position.fromArray(position);
    scene.add(light);
  }
  renderer.setPixelRatio(Math.min(1.5, window.devicePixelRatio));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.1;
  let model;
  try {
    ({scene: model} = await new GLTFLoader().loadAsync(asset));
  } catch (error) {
    renderer.dispose();
    throw error;
  }
  const render = () => renderer.render(scene, camera);
  scene.add(model);
  const resize = () => {
    const {clientWidth: width, clientHeight: height} = canvas;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    render();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  const dispose = () => {
    observer.disconnect();
    const resources = new Set();
    model.traverse(node => {
      if (node.skeleton) resources.add(node.skeleton);
      if (!node.isMesh) return;
      resources.add(node.geometry);
      for (const material of [node.material].flat()) {
        resources.add(material);
        for (const value of Object.values(material)) if (value?.isTexture) resources.add(value);
      }
    });
    for (const value of resources) value.dispose();
    renderer.dispose();
  };
  window.addEventListener("pagehide", event => {
    if (!event.persisted) dispose();
  });
  return {camera, scene, model, resize, render};
}

import {OrbitControls} from "three/addons/controls/OrbitControls.js";
import {equipmentInput, lessonData} from "./xr-equipment-input.js";
import {loadVenue} from "./xr-equipment-venue.js";

const root = document.querySelector("[data-sand]");
const points = lessonData("equipment-sand-config");

async function setup() {
  const canvas = root.querySelector("canvas");
  const status = root.querySelector("[data-load-state]");
  const station = root.querySelector("[data-sand-station]");
  const form = root.querySelector("[data-marker-form]");
  const marker = root.querySelector("[data-marker]");
  let venue, controls;
  const select = code => {
    const normalized = typeof code === "string" ? code.trim().toUpperCase() : "";
    const point = points.find(item => item.code === normalized);
    if (!point) {
      status.textContent = "该令牌没有对应的教学点位。";
      return;
    }
    if (venue) {
      venue.camera.position.fromArray(point.position);
      controls.target.fromArray(point.target);
      controls.update();
      venue.render();
    }
    root.querySelector("[data-point-title]").textContent = point.title;
    root.querySelector("[data-point-instruction]").textContent = point.instruction;
    root.querySelector("[data-point-practice]").href = point.practice_url;
    for (const button of root.querySelectorAll("[data-point]")) {
      button.setAttribute("aria-pressed", String(button.dataset.point === point.code));
    }
    station.hidden = false;
    status.textContent = venue ? `已切换至${point.title}。` : `已选择${point.title}，三维沙盘当前不可用。`;
  };
  const scan = equipmentInput(root, "marker-code", "browser-simulation", select);
  root.querySelectorAll("[data-point]").forEach(button => {
    button.addEventListener("click", () => select(button.dataset.point));
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    scan(marker.value);
  });
  try {
    venue = await loadVenue(canvas, points[0].asset);
    controls = new OrbitControls(venue.camera, canvas);
    controls.minDistance = 2;
    controls.maxDistance = 32;
    controls.maxPolarAngle = Math.PI * .49;
    controls.addEventListener("change", venue.render);
    window.addEventListener("pagehide", event => { if (!event.persisted) controls.dispose(); });
    venue.resize();
  } catch {
    status.textContent = "三维沙盘加载失败。";
  }
  select(points[0].code);
}

if (points.length) setup();

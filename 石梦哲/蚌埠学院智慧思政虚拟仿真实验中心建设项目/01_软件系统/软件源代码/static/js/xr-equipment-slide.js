import {equipmentInput, lessonData} from "./xr-equipment-input.js";

const root = document.querySelector("[data-slide]");
const nodes = lessonData("equipment-slide-config");
const input = root.querySelector("[data-slide-position]");
const buttons = [...root.querySelectorAll("[data-slide-node]")];
const status = root.querySelector("[data-slide-state]");
const percent = root.querySelector("[data-slide-percent]");
const year = root.querySelector("[data-slide-year]");
const title = root.querySelector("[data-slide-title]");
const task = root.querySelector("[data-slide-task]");
let active = 0;

const position = equipmentInput(root, "slide-position", "browser-simulation", (value, source) => {
  if (!Number.isFinite(value) || value < 0 || value > 1) return;
  const index = Math.round(value * (nodes.length - 1));
  input.value = Math.round(value * 1000);
  percent.value = `${Math.round(value * 100)}%`;
  if (source !== "browser-simulation"
      && Math.abs(value * (nodes.length - 1) - active) < .6) return;
  if (index === active) return;
  buttons[active].setAttribute("aria-pressed", "false");
  buttons[index].setAttribute("aria-pressed", "true");
  active = index;
  const node = nodes[index];
  year.textContent = `${node.year} 年`;
  title.textContent = node.title;
  task.textContent = node.task;
});

input.addEventListener("input", () => position(Number(input.value) / 1000));
for (const [index, button] of buttons.entries()) {
  button.addEventListener("click", () => position(index / (nodes.length - 1)));
}
const fullscreen = root.querySelector("[data-fullscreen]");
fullscreen.addEventListener("click", async () => {
  try {
    if (document.fullscreenElement === root) await document.exitFullscreen();
    else await root.requestFullscreen();
    status.textContent = "";
  } catch {
    status.textContent = "当前浏览器无法进入全屏。";
  }
});
document.addEventListener("fullscreenchange", () => {
  fullscreen.textContent = document.fullscreenElement === root ? "退出全屏" : "全屏";
});

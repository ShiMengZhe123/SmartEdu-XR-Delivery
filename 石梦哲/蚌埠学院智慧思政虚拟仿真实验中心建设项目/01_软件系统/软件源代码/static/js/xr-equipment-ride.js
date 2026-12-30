import {Vector3} from "three";
import {equipmentInput, lessonData} from "./xr-equipment-input.js";
import {loadVenue} from "./xr-equipment-venue.js";

const root = document.querySelector("[data-ride]");
const config = lessonData("equipment-ride-config");
const status = root.querySelector("[data-load-state]");
const startButton = root.querySelector("[data-start]");
const restart = root.querySelector("[data-restart]");
const speedControl = root.querySelector("[data-speed]");
const speedLabel = root.querySelector("[data-speed-value]");
const distance = root.querySelector("[data-distance]");
const station = root.querySelector("[data-station]");
const speaker = root.querySelector("[data-narration]");
const audio = root.querySelector("[data-station-audio]");
const audioState = root.querySelector("[data-audio-state]");

function approach(destination, target, colliders, bounds) {
  const forward = destination.clone().sub(target);
  forward.y = 0;
  const heading = Math.atan2(forward.x, forward.z);
  const radius = .36;
  const clear = point => {
    if (bounds && (point.x < bounds[0] || point.x > bounds[1] || point.z < bounds[2] || point.z > bounds[3])) {
      return false;
    }
    return !colliders.some(({position, size}) =>
      position[1] - size[1] / 2 < 1.73 && position[1] + size[1] / 2 > .04 &&
      Math.abs(point.x - position[0]) < size[0] / 2 + radius &&
      Math.abs(point.z - position[2]) < size[2] / 2 + radius
    );
  };
  const point = new Vector3();
  for (const distance of [7, 5, 3, 2]) {
    const sampleCount = Math.ceil(distance * 8);
    for (const degrees of [0, 30, -30, 60, -60, 90, -90, 135, -135, 180]) {
      const angle = heading + degrees * Math.PI / 180;
      const start = destination.clone().add(new Vector3(Math.sin(angle) * distance, 0, Math.cos(angle) * distance));
      let open = true;
      for (let i = 0; i <= sampleCount; i++) {
        if (!clear(point.lerpVectors(start, destination, i / sampleCount))) {
          open = false;
          break;
        }
      }
      if (open) return start;
    }
  }
  return null;
}

async function setupRide() {
  const destination = new Vector3().fromArray(config.position);
  const target = new Vector3().fromArray(config.target);
  const origin = approach(destination, target, config.collision_proxies, config.route_bounds);
  if (!origin) {
    status.textContent = "当前展区配置未提供可通行的骑行接近段。";
    station.hidden = false;
    return;
  }
  const venue = await loadVenue(root.querySelector("canvas"), config.asset);
  let speed = Number(speedControl.value), travelled = 0, running = false;
  let frame = 0, lastTime = 0;
  let lastHardwareSample = null;
  const length = origin.distanceTo(destination);
  const setSpeed = equipmentInput(root, "cycling-speed-kmh", "browser-simulation", (value, source) => {
    if (!Number.isFinite(value) || value < 0 || value > 18) return;
    lastHardwareSample = source === "browser-simulation" ? null : performance.now();
    speed = value;
    speedLabel.value = `${speed} 公里/小时`;
    speedControl.value = speed;
  });

  const render = () => {
    venue.camera.position.lerpVectors(origin, destination, travelled / length);
    venue.camera.lookAt(target);
    venue.render();
    distance.value = travelled;
  };

  function stop() {
    running = false;
    cancelAnimationFrame(frame);
    startButton.textContent = "继续骑行";
  }

  function step(time) {
    if (lastHardwareSample !== null && time - lastHardwareSample > 2500) {
      speed = 0;
      speedControl.value = 0;
      speedLabel.value = "0 公里/小时";
      stop();
      status.textContent = "速度输入已中断，骑行已暂停。";
      return;
    }
    const elapsed = lastTime ? Math.min(.1, (time - lastTime) / 1000) : 0;
    lastTime = time;
    travelled = Math.min(length, travelled + elapsed * speed / 3.6);
    render();
    if (travelled >= length) {
      stop();
      status.textContent = `已到达${config.zone}，可以听取讲解并进入实训。`;
      startButton.textContent = "已到站";
      startButton.disabled = true;
      station.hidden = false;
    } else {
      const message = travelled >= length / 2 ? `接近${config.zone}，请关注前方展项。` : "正在前往教学点。";
      if (status.textContent !== message) status.textContent = message;
      frame = requestAnimationFrame(step);
    }
  }

  startButton.addEventListener("click", () => {
    if (running) {
      stop();
      status.textContent = "骑行已暂停。";
      return;
    }
    running = true;
    lastTime = 0;
    startButton.textContent = "暂停骑行";
    frame = requestAnimationFrame(step);
  });
  restart.addEventListener("click", () => {
    stop();
    travelled = 0;
    audio.pause();
    station.hidden = true;
    startButton.disabled = false;
    startButton.textContent = "开始骑行";
    status.textContent = "三维路线已准备。";
    render();
  });
  speedControl.addEventListener("input", () => setSpeed(Number(speedControl.value)));
  window.addEventListener("pagehide", stop);
  document.addEventListener("visibilitychange", () => { if (document.hidden && running) stop(); });
  distance.max = length;
  render();
  venue.resize();
  speedControl.disabled = startButton.disabled = restart.disabled = false;
  status.textContent = "三维路线已准备。";
}

speaker.addEventListener("click", async () => {
  speaker.disabled = true;
  audioState.textContent = "正在准备本机讲解语音。";
  try {
    audio.src = speaker.dataset.narration;
    await audio.play();
    audio.hidden = false;
    audioState.textContent = "";
  } catch {
    audioState.textContent = "本机语音当前无法播放，可以继续阅读讲稿。";
  } finally {
    speaker.disabled = false;
  }
});
setupRide().catch(() => {
  status.textContent = "三维路线加载失败，可以直接打开展项实训。";
  station.hidden = false;
});

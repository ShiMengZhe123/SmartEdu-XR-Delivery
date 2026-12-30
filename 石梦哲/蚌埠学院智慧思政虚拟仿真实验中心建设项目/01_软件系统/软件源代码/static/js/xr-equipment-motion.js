import {lessonData} from "./xr-equipment-input.js";

const root = document.querySelector("[data-motion-workspace]");
const lessons = lessonData("equipment-motion-config");
const chooser = root.querySelector("[data-motion-lesson]");
const result = root.querySelector("[data-motion-result]");
const cameraButton = root.querySelector("[data-camera]");
const cameraState = root.querySelector("[data-camera-state]");
const cameraMode = root.querySelector("[data-camera-mode]");
const cameraView = root.querySelector("[data-camera-stage-view]");
const video = root.querySelector("[data-camera-preview]");
const overlay = root.querySelector("[data-camera-overlay]");
const zones = [...root.querySelectorAll("[data-camera-zone]")];
const nextZone = root.querySelector("[data-camera-zone=next]");
const buttons = [...root.querySelectorAll("[data-answer]")];
let active, answered = false;

function display() {
  active = lessons[Number(chooser.value)];
  result.textContent = "";
  answered = false;
  nextZone.hidden = true;
  root.querySelector("[data-motion-title]").textContent = active.title;
  root.querySelector("[data-motion-purpose]").textContent = active.purpose;
  root.querySelector("[data-motion-question]").textContent = active.prompt;
  for (const button of buttons) {
    const key = button.dataset.answer;
    button.textContent = (key === "left" ? "左侧　" : "右侧　") + active[key];
  }
  const selected = root.querySelector("[data-motion-practice]");
  if (active.practice_url) selected.href = active.practice_url;
  else selected.removeAttribute("href");
  selected.hidden = !active.practice_url;
}

function respond(side) {
  answered = true;
  result.textContent = side === active.answer ? `回答正确。 ${active.rationale}` :
    "这项判断还有可复核的地方。请再次比较两个选项。";
  if (side !== active.answer) answered = false;
  nextZone.hidden = !answered || !tracker;
}

for (const button of buttons) button.addEventListener("click", () => respond(button.dataset.answer));
chooser.addEventListener("change", display);
function advance() {
  chooser.value = (Number(chooser.value) + 1) % lessons.length;
  display();
}
root.querySelector("[data-motion-next]").addEventListener("click", advance);
root.addEventListener("keydown", event => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.target.closest("select")) return;
  if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    event.preventDefault();
    respond(event.key === "ArrowLeft" ? "left" : "right");
  }
});

const pixels = document.createElement("canvas");
const width = pixels.width = 80;
const height = pixels.height = 45;
const sample = pixels.getContext("2d", {willReadFrequently: true});
let stream, timer, tracker, previous, lastZone, streak = 0, latched = false;
let cameraGeneration = 0;

function setZone(active) {
  for (const zone of zones) zone.classList.toggle("is-active", zone.dataset.cameraZone === active);
}

function resetInteraction() {
  clearInterval(timer);
  tracker?.close();
  tracker = null;
  // Resizing the overlay clears the preceding tracker frame without affecting the video.
  overlay.width = overlay.width;
  delete overlay.dataset.landmarks;
  nextZone.hidden = true;
  previous = lastZone = null;
  streak = 0;
  latched = false;
  setZone(null);
}

function stopCamera() {
  cameraGeneration++;
  resetInteraction();
  stream?.getTracks().forEach(track => track.stop());
  stream = null;
  video.srcObject = null;
  cameraView.hidden = true;
  cameraState.dataset.cameraStage = "closed";
  cameraButton.textContent = "开启普通摄像头";
  cameraState.textContent = "摄像头已关闭，仍可使用触控或键盘。";
}

function beforeDeadline(promise, stage, onLate) {
  let expired = false;
  let timeout;
  return Promise.race([
    promise.then(value => {
      if (expired) onLate?.(value);
      return value;
    }),
    new Promise((_, reject) => {
      timeout = setTimeout(() => {
        expired = true;
        reject(new Error(stage));
      }, stage === "permission" ? 12000 : 7000);
    }),
  ]).finally(() => clearTimeout(timeout));
}

function waitForFrame() {
  if (video.readyState >= 2 && video.videoWidth) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(new Error("frame")), 7000);
    function finish(error) {
      clearTimeout(timer);
      video.removeEventListener("loadeddata", loaded);
      video.removeEventListener("error", failed);
      if (error) reject(error);
      else resolve();
    }
    function loaded() { if (video.videoWidth) finish(); }
    function failed() { finish(new Error("frame")); }
    video.addEventListener("loadeddata", loaded);
    video.addEventListener("error", failed);
  });
}

function compare() {
  if (video.readyState < 2 || !sample) return;
  sample.drawImage(video, 0, 0, width, height);
  const current = sample.getImageData(0, 0, width, height).data;
  if (previous) {
    let left = 0, right = 0;
    for (let y = 5; y < height - 5; y++) {
      for (let x = 5; x < width - 5; x++) {
        if (Math.abs(x - width / 2) < 5) continue;
        const i = (y * width + x) * 4;
        const delta = Math.abs(current[i] - previous[i]) + Math.abs(current[i + 1] - previous[i + 1]) +
          Math.abs(current[i + 2] - previous[i + 2]);
        if (delta > 105) {
          // The camera preview is mirrored, as is the side the student selects.
          if (x > width / 2) left++;
          else right++;
        }
      }
    }
    const zone = left > 80 && left > right * 2.2 ? "left" :
      right > 80 && right > left * 2.2 ? "right" : null;
    streak = zone && zone === lastZone ? streak + 1 : 1;
    if (zone && streak === 3 && !latched && !answered) {
      latched = true;
      respond(zone);
    } else if (left < 45 && right < 45) {
      latched = false;
    }
    lastZone = zone;
  }
  previous = current;
}

async function configureCamera() {
  const generation = ++cameraGeneration;
  resetInteraction();
  const mode = cameraMode.value;
  if (mode === "motion") {
    cameraState.dataset.cameraStage = "streaming";
    cameraState.textContent = "左右区域运动已开启。在预览画面的左侧或右侧连续挥动以作答。";
    timer = setInterval(compare, 120);
    return;
  }
  cameraState.dataset.cameraStage = "loading-tracker";
  cameraState.textContent = "正在从本机站点加载识别组件。";
  try {
    const {createLandmarkTracker} = await import("./xr-equipment-landmarks.js");
    const active = await createLandmarkTracker(mode, video, overlay, side => {
      if (side === "next" && answered) advance();
      else if (side !== "next" && !answered) respond(side);
    }, setZone, () => answered);
    if (generation !== cameraGeneration) {
      active.close();
      return;
    }
    tracker = active;
    nextZone.hidden = !answered;
    cameraState.dataset.cameraStage = "streaming";
    cameraState.textContent = mode === "hand"
      ? "伸出食指，移向左侧或右侧并停留作答。答对后可指向中央进入下一题。"
      : "抬起手腕超过肩部，保持在左侧或右侧作答。答对后可保持在中央进入下一题。";
    timer = setInterval(() => {
      try { tracker.update(performance.now()); }
      catch {
        resetInteraction();
        cameraState.dataset.cameraStage = "tracker-error";
        cameraState.textContent = "识别中断。可切换左右区域运动、触控或键盘。";
      }
    }, mode === "hand" ? 100 : 125);
  } catch {
    if (generation !== cameraGeneration) return;
    cameraState.dataset.cameraStage = "tracker-error";
    cameraState.textContent = "本机识别组件无法启动。可切换左右区域运动、触控或键盘。";
  }
}

cameraMode.addEventListener("change", () => {
  if (stream && video.readyState >= 2) configureCamera();
});

cameraButton.addEventListener("click", async () => {
  if (stream) {
    stopCamera();
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia || !sample) {
    cameraState.textContent = "当前浏览器无法采集摄像头画面。请使用触控或键盘。";
    return;
  }
  cameraButton.disabled = true;
  cameraMode.disabled = true;
  const generation = ++cameraGeneration;
  cameraState.dataset.cameraStage = "request";
  cameraState.textContent = "正在请求普通摄像头权限。";
  try {
    const requested = await beforeDeadline(navigator.mediaDevices.getUserMedia({
      video: {width: {ideal: 640}, height: {ideal: 360}, facingMode: {ideal: "user"}}, audio: false,
    }), "permission", late => late.getTracks().forEach(track => track.stop()));
    if (generation !== cameraGeneration) {
      requested.getTracks().forEach(track => track.stop());
      return;
    }
    stream = requested;
    for (const track of stream.getTracks()) track.addEventListener("ended", stopCamera, {once: true});
    video.srcObject = stream;
    cameraView.hidden = false;
    cameraState.dataset.cameraStage = "waiting-frame";
    cameraState.textContent = "摄像头已授权，正在等待首帧。";
    await beforeDeadline(video.play(), "playback");
    await waitForFrame();
    if (generation !== cameraGeneration) return;
    cameraButton.textContent = "关闭普通摄像头";
    configureCamera();
  } catch (error) {
    if (generation !== cameraGeneration) return;
    stopCamera();
    const messages = {
      NotAllowedError: "浏览器或系统未允许摄像头访问。",
      NotFoundError: "浏览器未检测到摄像头设备。",
      NotReadableError: "系统无法读取摄像头，请检查物理遮挡或其他应用是否正在占用。",
      permission: "等待浏览器授权或设备响应超时。",
      playback: "摄像头访问已授权，但预览未开始播放。",
      frame: "摄像头已连接，浏览器未取得首帧。",
    };
    const cause = Object.hasOwn(messages, error.name) ? error.name : error.message;
    cameraState.dataset.cameraStage = Object.hasOwn(messages, cause) ? cause : "error";
    cameraState.textContent = (messages[cause] || "未能开启普通摄像头。") + " 仍可使用触控或键盘。";
  } finally {
    cameraButton.disabled = false;
    cameraMode.disabled = false;
  }
});
window.addEventListener("pagehide", stopCamera);
display();

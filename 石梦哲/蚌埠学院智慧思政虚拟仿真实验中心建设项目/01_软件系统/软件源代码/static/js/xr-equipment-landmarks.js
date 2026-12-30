import {FilesetResolver, HandLandmarker, PoseLandmarker} from "../vendor/mediapipe/vision_bundle.js";

const assets = new URL("../vendor/mediapipe/", import.meta.url);
const models = {
  hand: {type: HandLandmarker, file: "hand_landmarker.task", counts: {numHands: 1},
    connections: HandLandmarker.HAND_CONNECTIONS},
  pose: {type: PoseLandmarker, file: "pose_landmarker_lite.task", counts: {numPoses: 1},
    connections: PoseLandmarker.POSE_CONNECTIONS},
};
const HAND_DWELL_MS = 720;
const POSE_DWELL_MS = 800;

const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const zoneOf = (point, canAdvance) => point.x > .55 ? "left" : point.x < .45 ? "right" : canAdvance ? "next" : null;
const present = point => point && (point.visibility ?? 1) >= .55;

function handInput(points) {
  const pointer = points[8];
  const palm = distance(points[0], points[9]);
  const extended = palm > .015 && distance(points[0], pointer) > distance(points[0], points[6]) + palm * .2;
  return extended ? pointer : null;
}

function poseInput(points) {
  // Raise the wrist above its own shoulder to exclude ordinary standing or walking.
  const candidates = [[15, 11], [16, 12]].filter(([wrist, shoulder]) =>
    present(points[wrist]) && present(points[shoulder]) && points[wrist].y < points[shoulder].y - .04);
  const wrist = candidates.sort(([a], [b]) => points[a].y - points[b].y)[0]?.[0];
  return wrist === undefined ? null : points[wrist];
}

function paint(context, canvas, points, connections, pointer) {
  const x = point => (1 - point.x) * canvas.width;
  const y = point => point.y * canvas.height;
  context.clearRect(0, 0, canvas.width, canvas.height);
  if (!points) return;
  context.strokeStyle = "#59f2d8";
  context.lineWidth = 2;
  context.beginPath();
  for (const {start, end} of connections) {
    if (!present(points[start]) || !present(points[end])) continue;
    context.moveTo(x(points[start]), y(points[start]));
    context.lineTo(x(points[end]), y(points[end]));
  }
  context.stroke();
  if (!pointer) return;
  context.fillStyle = "#ffde6b";
  context.beginPath();
  context.arc(x(pointer), y(pointer), 5, 0, 2 * Math.PI);
  context.fill();
}

export async function createLandmarkTracker(mode, video, canvas, activate, setZone, canAdvance) {
  const model = models[mode];
  const context = canvas.getContext("2d");
  if (!context) throw Error("overlay_unavailable");
  if (!await FilesetResolver.isSimdSupported()) throw Error("wasm_simd_unavailable");
  const files = {
    wasmLoaderPath: new URL("./wasm/vision_wasm_internal.js", assets).href,
    wasmBinaryPath: new URL("./wasm/vision_wasm_internal.wasm", assets).href,
  };
  const detector = await model.type.createFromOptions(files, {
    baseOptions: {modelAssetPath: new URL("./models/" + model.file, assets).href, delegate: "CPU"},
    runningMode: "VIDEO",
    minTrackingConfidence: .55,
    ...model.counts,
  });

  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  let target = null;
  let targetSince = 0;
  let latched = false;
  let previousFrame = -1;

  function update(now) {
    if (video.readyState < 2 || video.currentTime === previousFrame) return;
    previousFrame = video.currentTime;
    const points = detector.detectForVideo(video, now).landmarks[0];
    const pointer = points && (mode === "hand" ? handInput(points) : poseInput(points));
    const zone = pointer ? zoneOf(pointer, canAdvance()) : null;
    canvas.dataset.landmarks = String(points?.length ?? 0);
    paint(context, canvas, points, model.connections, pointer);
    if (!zone) {
      target = null;
      latched = false;
      setZone(null);
      return;
    }
    if (target !== zone) {
      target = zone;
      targetSince = now;
      latched = false;
    }
    setZone(zone);
    const dwell = zone === "next" ? 1250 : mode === "hand" ? HAND_DWELL_MS : POSE_DWELL_MS;
    const ready = now - targetSince >= dwell;
    if (ready && !latched) {
      latched = true;
      activate(zone);
    }
  }

  return {update, close: () => detector.close()};
}

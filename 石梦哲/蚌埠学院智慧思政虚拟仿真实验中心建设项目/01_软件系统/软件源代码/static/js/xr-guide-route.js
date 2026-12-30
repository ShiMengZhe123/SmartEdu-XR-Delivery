export function mountGuideRoute(panel, stops, {focus, animate, pauseMotion, resumeMotion, stopMotion, getCsrf,
  getWalk, positionStudent, walkingRequired}) {
  if (!panel || !stops.length) return null;
  const status = panel.querySelector("[data-guide-status]");
  const transcript = panel.querySelector("[data-guide-text]");
  const play = panel.querySelector("[data-guide-play]");
  const skip = panel.querySelector("[data-guide-skip]");
  const stop = panel.querySelector("[data-guide-stop]");
  const entry = panel.querySelector("[data-guide-entry]");
  const audio = new Audio();
  let index = 0;
  let running = false;
  let paused = false;
  let current;
  let loading = false;
  let url;
  let travelling = false;
  let blocked = false;
  let label;

  function clearAudio() {
    current?.abort();
    current = null;
    loading = false;
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    if (url) URL.revokeObjectURL(url);
    url = null;
  }

  function controls() {
    play.textContent = running ? (paused ? "继续讲解" : "暂停讲解") : "开始讲解";
    skip.disabled = stop.disabled = !running;
    if (entry) entry.disabled = running && index > 0;
  }

  function finish(message) {
    clearAudio();
    stopMotion(stops[index]);
    getWalk()?.reset();
    running = paused = false;
    travelling = false;
    status.textContent = message;
    controls();
  }

  function enter() {
    clearAudio();
    if (index >= stops.length) {
      finish("讲解路线已完成。");
      return;
    }
    const point = stops[index];
    controls();
    label = `${index + 1} / ${stops.length} · ${point.label}`;
    status.textContent = label;
    transcript.textContent = point.content;
    const walk = getWalk();
    if (walkingRequired && !walk) {
      finish("带路角色尚不可用，请等待加载或检查场景配置。");
      return;
    }
    travelling = Boolean(walk);
    blocked = false;
    if (walk) {
      if (!walk.plan(point)) {
        blocked = true;
        status.textContent = label + " · 点位无法通行，请跳过或停止。";
        return;
      }
      status.textContent = label + " · 请跟随讲解员。";
    } else speak(point);
  }

  async function speak(point) {
    const request = new AbortController();
    current = request;
    loading = true;
    focus(point);
    animate(point);
    try {
      const response = await fetch(panel.dataset.guideVoice, {
        method: "POST",
        headers: {"X-CSRFToken": getCsrf()},
        body: new URLSearchParams({guide_stop: point.id}),
        signal: request.signal,
      });
      if (!response.ok) throw new Error("speech_unavailable");
      const blob = await response.blob();
      if (current !== request) return;
      url = URL.createObjectURL(blob);
      loading = false;
      audio.src = url;
      if (!paused) await playAudio();
    } catch {
      if (current !== request) return;
      loading = false;
      paused = true;
      pauseMotion(point);
      status.textContent = label + " · 语音暂不可用，可阅读讲稿、重试或跳过。";
      controls();
    }
  }

  function playAudio() {
    for (const source of document.querySelectorAll("[data-teaching-media] audio, [data-teaching-media] video, [data-scene-study-playback]")) {
      if (!source.paused) source.pause();
    }
    return audio.play();
  }

  function pause() {
    paused = true;
    audio.pause();
    pauseMotion(stops[index]);
    if (travelling && !blocked) status.textContent = label + " · 导览已暂停。";
  }

  document.addEventListener("play", event => {
    if (running && !paused && event.target.closest?.("[data-teaching-media], [data-scene-study]")) {
      pause();
      controls();
    }
  }, true);

  audio.addEventListener("ended", () => {
    if (!running || paused) return;
    stopMotion(stops[index]);
    index++;
    enter();
  });
  play.addEventListener("click", () => {
    if (!running) {
      running = true;
      index = 0;
      enter();
    } else if (!paused) {
      pause();
    } else {
      paused = false;
      resumeMotion(stops[index]);
      if (travelling) {
        if (!blocked) status.textContent = label + " · 请跟随讲解员。";
      }
      else if (url) playAudio().catch(() => {
        paused = true;
        status.textContent = "浏览器未能开始语音，请重试或跳过。";
        controls();
      });
      else if (!loading) speak(stops[index]);
    }
    controls();
  });
  skip.addEventListener("click", () => {
    paused = false;
    stopMotion(stops[index]);
    index++;
    enter();
    controls();
  });
  stop.addEventListener("click", () => finish("讲解路线已停止。"));
  entry?.addEventListener("click", () => {
    const point = getWalk()?.entry();
    if (!point || !positionStudent(point)) status.textContent = "起点附近无安全落脚点，请自行进入场馆。";
    else if (!running) status.textContent = "已到达导览起点，可以开始讲解。";
  });
  controls();
  return {
    active: () => running,
    update(delta) {
      if (!running || !travelling || blocked || paused) {
        if (travelling && paused) getWalk()?.step(0, true);
        return;
      }
      const phase = getWalk().step(delta, false);
      if (phase === "arrived") {
        travelling = false;
        status.textContent = label + " · 已到达，正在讲解。";
        speak(stops[index]);
      } else if (phase === "blocked") {
        blocked = true;
        status.textContent = label + " · 通道受阻，请跳过或停止。";
      } else {
        const message = label + (phase === "waiting" ? " · 讲解员在等你跟上。" : " · 请跟随讲解员。");
        if (status.textContent !== message) status.textContent = message;
      }
    },
    dispose: () => finish("讲解路线已停止。"),
  };
}

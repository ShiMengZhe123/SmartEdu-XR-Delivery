(() => {
  const panel = document.querySelector("[data-voice-sample]");
  if (!panel) return;
  const get = key => panel.querySelector(`[data-sample-${key}]`);
  const consent = get("consent"), file = get("file"), record = get("record");
  const clear = get("clear"), status = get("status"), audio = get("playback");
  let recorder, stream, timer, url, generation = 0;

  function clearSample() {
    generation++;
    clearTimeout(timer);
    if (recorder?.state === "recording") recorder.stop();
    stream?.getTracks().forEach(track => track.stop());
    stream = recorder = null;
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    audio.hidden = true;
    if (url) URL.revokeObjectURL(url);
    url = null;
    file.value = "";
    record.textContent = "开始录音";
    clear.disabled = true;
    status.textContent = "";
  }

  function preview(blob) {
    clearSample();
    url = URL.createObjectURL(blob);
    audio.src = url;
    audio.hidden = false;
    clear.disabled = false;
    status.textContent = "试听样本已就绪。";
  }

  consent.addEventListener("change", () => {
    file.disabled = record.disabled = !consent.checked;
    if (!consent.checked) clearSample();
  });
  clear.addEventListener("click", clearSample);
  audio.addEventListener("error", () => {
    if (url) status.textContent = "浏览器无法播放此文件，请选用 WAV、MP3 或支持的音频格式。";
  });
  file.addEventListener("change", () => {
    const selected = file.files[0];
    if (!consent.checked || !selected) return;
    if (!selected.type.startsWith("audio/") || selected.size > 10 * 1024 * 1024) {
      status.textContent = "请选择 10 MB 以内的音频文件。";
      return;
    }
    preview(selected);
  });
  record.addEventListener("click", async () => {
    if (!consent.checked) return;
    if (recorder?.state === "recording") { recorder.stop(); return; }
    clearSample();
    const attempt = generation;
    record.disabled = true;
    try {
      const input = await navigator.mediaDevices.getUserMedia({audio: true});
      if (attempt !== generation) { input.getTracks().forEach(track => track.stop()); return; }
      stream = input;
      recorder = new MediaRecorder(input);
      const pieces = [];
      recorder.addEventListener("dataavailable", event => {
        if (event.data.size) pieces.push(event.data);
      });
      recorder.addEventListener("stop", () => {
        clearTimeout(timer);
        input.getTracks().forEach(track => track.stop());
        if (generation === attempt && pieces.length) preview(new Blob(pieces, {type: pieces[0].type}));
      });
      recorder.start();
      timer = setTimeout(() => { if (recorder?.state === "recording") recorder.stop(); }, 30000);
      record.textContent = "停止录音";
      clear.disabled = false;
      status.textContent = "录音中，最长 30 秒。";
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      stream = recorder = null;
      status.textContent = "麦克风不可用，可以选择已获许可的音频文件试听。";
    } finally { record.disabled = !consent.checked; }
  });
  window.addEventListener("pagehide", clearSample);
})();

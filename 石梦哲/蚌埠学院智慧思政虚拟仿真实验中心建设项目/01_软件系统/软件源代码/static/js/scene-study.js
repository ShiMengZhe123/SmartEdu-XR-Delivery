const dialog = document.querySelector("[data-scene-study]");

if (dialog) {
  const get = name => dialog.querySelector(`[data-scene-study-${name}]`);
  const form = get("form"), scope = get("scope"), reply = get("reply"), status = get("status");
  const send = get("send"), cancel = get("cancel"), listen = get("listen"), save = get("save");
  const audio = get("playback"), recording = get("record");
  const sources = get("sources");
  const csrf = form.elements.csrfmiddlewaretoken.value;
  const mode = form.elements.mode, message = form.elements.message;
  const conversations = new Map();
  const originalScope = scope.textContent;
  let hotspot = "", pending, invocation, audioURL, microphone, recordingTimer;

  function resetAudio() {
    audio.pause();
    audio.removeAttribute("src");
    audio.hidden = true;
    if (audioURL) URL.revokeObjectURL(audioURL);
    audioURL = undefined;
  }

  document.addEventListener("click", event => {
    if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest("[data-scene-ai-open], [data-space-card] a");
    if (!link) return;
    const url = new URL(link.href);
    if (url.origin !== location.origin || url.pathname !== "/ai/" || !url.searchParams.has("scene")) return;
    event.preventDefault();
    hotspot = url.searchParams.get("hotspot") || "";
    const title = link.closest("[data-space-card]")?.querySelector("h2")?.textContent;
    scope.textContent = title ? `${originalScope} / ${title}` : originalScope;
    message.value = "";
    reply.textContent = "";
    status.textContent = "";
    listen.hidden = save.hidden = true;
    sources.hidden = true;
    if (!dialog.open) dialog.showModal();
  });

  mode.addEventListener("change", () => {
    message.maxLength = mode.value === "minutes" ? 3400 : 800;
    get("input-label").textContent = mode.value === "minutes" ? "已校对的研讨转写（每段上传录音最多 32 秒）" : "输入问题或补充要求";
  });

  async function failure(response) {
    try { return (await response.json()).error || "操作未能完成。"; }
    catch { return "操作未能完成，请检查访问权限和本机服务。"; }
  }

  async function stop() {
    const controller = pending;
    controller?.abort();
    if (invocation) {
      await fetch(`/ai/invocations/${invocation}/stop/`, {
        method: "POST", headers: {"X-CSRFToken": csrf},
      }).catch(() => {});
    }
  }

  cancel.addEventListener("click", stop);
  dialog.addEventListener("close", () => {
    stop();
    resetAudio();
    if (microphone?.state === "recording") microphone.stop();
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (pending) return;
    resetAudio();
    const data = new FormData(form);
    const key = JSON.stringify([mode.value, hotspot]);
    if (conversations.has(key)) data.set("conversation", conversations.get(key));
    data.set("hotspot", hotspot);
    listen.hidden = save.hidden = true;
    sources.hidden = true;
    send.disabled = true;
    cancel.hidden = false;
    status.textContent = "等待本机教学模型…";
    reply.textContent = "";
    pending = new AbortController();
    invocation = undefined;
    try {
      const response = await fetch(dialog.dataset.answer, {method: "POST", body: data, signal: pending.signal});
      if (!response.ok) throw new Error(await failure(response));
      conversations.set(key, response.headers.get("X-Scene-Conversation"));
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "", completed = false;
      try {
        for (;;) {
          const {value, done} = await reader.read();
          if (done) break;
          buffer += value;
          const lines = buffer.split("\n");
          buffer = lines.pop();
          for (const line of lines) {
            if (!line) continue;
            const frame = JSON.parse(line);
            if (frame.invocation) invocation = frame.invocation;
            if (frame.sources) {
              const list = sources.querySelector("ol");
              list.replaceChildren(...frame.sources.map(title => {
                const item = document.createElement("li");
                item.textContent = title;
                return item;
              }));
              sources.hidden = false;
            }
            if (frame.chunk) {
              if (!reply.textContent && data.get("mode") === "role") reply.append("以下为历史教学情境演绎。\n\n");
              if (!reply.textContent && data.get("mode") === "lesson") reply.append("以下为课前备课稿，请教师核对。\n\n");
              reply.append(document.createTextNode(frame.chunk));
            }
            if (frame.error) throw new Error(frame.error);
            if (frame.stopped) throw new DOMException("已停止", "AbortError");
            if (frame.done) completed = true;
          }
        }
      } finally { await reader.cancel().catch(() => {}); }
      if (!completed) throw new Error("连接提前结束，请重试。");
      status.textContent = "已保存到会话归档。";
      listen.hidden = save.hidden = false;
    } catch (error) {
      status.textContent = error.name === "AbortError" ? "已停止生成。" : error.message;
    } finally {
      send.disabled = false;
      cancel.hidden = true;
      pending = invocation = undefined;
    }
  });

  async function transcribe(file) {
    recording.disabled = true;
    const purpose = mode.value;
    status.textContent = "正在使用本机语音识别…";
    try {
      const data = new FormData();
      data.append("audio", file, "recording.wav");
      data.set("mode", purpose);
      const response = await fetch(dialog.dataset.voice, {method: "POST", body: data, headers: {"X-CSRFToken": csrf}});
      if (!response.ok) throw new Error(await failure(response));
      const {text} = await response.json();
      if (!dialog.open || mode.value !== purpose) return;
      message.value = [message.value, text].filter(Boolean).join("\n").slice(0, message.maxLength);
      status.textContent = "已填入转写，请核对文字后发送。";
      message.focus();
    } catch (error) { status.textContent = error.message; }
    finally { recording.disabled = false; }
  }

  get("audio").addEventListener("change", event => {
    const [file] = event.target.files;
    if (file) transcribe(file);
    event.target.value = "";
  });

  async function convertWav(chunks) {
    const context = new AudioContext();
    try {
      const decoded = await context.decodeAudioData(await new Blob(chunks).arrayBuffer());
      const rate = 16000;
      const resample = new OfflineAudioContext(1, Math.ceil(decoded.duration * rate), rate);
      const input = resample.createBufferSource();
      input.buffer = decoded;
      input.connect(resample.destination);
      input.start();
      const samples = (await resample.startRendering()).getChannelData(0);
      const output = new DataView(new ArrayBuffer(44 + samples.length * 2));
      for (const [offset, label] of [[0, "RIFF"], [8, "WAVEfmt "], [36, "data"]]) {
        Array.from(label).forEach((value, index) => output.setUint8(offset + index, value.charCodeAt(0)));
      }
      for (const [offset, value] of [[4, output.byteLength - 8], [16, 16], [24, rate], [28, rate * 2], [40, samples.length * 2]]) {
        output.setUint32(offset, value, true);
      }
      for (const [offset, value] of [[20, 1], [22, 1], [32, 2], [34, 16]]) output.setUint16(offset, value, true);
      samples.forEach((value, index) => output.setInt16(44 + index * 2, Math.max(-1, Math.min(1, value)) * 32767, true));
      return new Blob([output], {type: "audio/wav"});
    } finally { await context.close(); }
  }

  recording.addEventListener("click", async () => {
    if (microphone?.state === "recording") { microphone.stop(); return; }
    let stream;
    try {
      recording.disabled = true;
      stream = await navigator.mediaDevices.getUserMedia({audio: true});
      if (!dialog.open) { stream.getTracks().forEach(track => track.stop()); return; }
      const chunks = [];
      microphone = new MediaRecorder(stream);
      microphone.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      microphone.onstop = async () => {
        clearTimeout(recordingTimer);
        stream.getTracks().forEach(track => track.stop());
        recording.textContent = "录音";
        if (!dialog.open || !chunks.length) return;
        try { await transcribe(await convertWav(chunks)); }
        catch { status.textContent = "无法处理录音，请上传 WAV 或输入文字。"; }
      };
      microphone.start();
      recordingTimer = setTimeout(() => { if (microphone.state === "recording") microphone.stop(); }, 12000);
      recording.textContent = "结束录音";
      status.textContent = "录音中，最多 12 秒。";
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      status.textContent = "麦克风不可用，请上传 WAV 或输入文字。";
    } finally { recording.disabled = false; }
  });

  listen.addEventListener("click", async () => {
    listen.disabled = true;
    try {
      const formData = new URLSearchParams({text: reply.textContent.slice(0, 1200)});
      const response = await fetch(dialog.dataset.voice, {method: "POST", body: formData, headers: {"X-CSRFToken": csrf}});
      if (!response.ok) throw new Error(await failure(response));
      if (!dialog.open) return;
      resetAudio();
      audioURL = URL.createObjectURL(await response.blob());
      audio.src = audioURL;
      audio.hidden = false;
      await audio.play().catch(() => {});
      if (reply.textContent.length > 1200) status.textContent = "已朗读前 1200 字。";
    } catch (error) { status.textContent = error.message; }
    finally { listen.disabled = false; }
  });

  save.addEventListener("click", () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([reply.textContent], {type: "text/plain;charset=utf-8"}));
    link.download = "场馆学习文稿.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
}

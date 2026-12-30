const SAMPLE_RATE = 16000;
const MAX_SEGMENT = 112000;
const MIN_VOICE = 4;
const SILENCE_END = 8;
const PRE_ROLL = 3;
const MAX_QUEUE = 10;

function wav(blocks) {
  const samples = blocks.reduce((count, block) => count + block.length, 0);
  const data = new DataView(new ArrayBuffer(44 + samples * 2));
  for (const [offset, label] of [[0, "RIFF"], [8, "WAVEfmt "], [36, "data"]]) {
    Array.from(label).forEach((value, index) => data.setUint8(offset + index, value.charCodeAt(0)));
  }
  for (const [offset, value] of [[4, data.byteLength - 8], [16, 16], [24, SAMPLE_RATE],
    [28, SAMPLE_RATE * 2], [40, samples * 2]]) data.setUint32(offset, value, true);
  for (const [offset, value] of [[20, 1], [22, 1], [32, 2], [34, 16]]) data.setUint16(offset, value, true);
  let offset = 44;
  for (const block of blocks) for (const value of block) {
    data.setInt16(offset, Math.round(Math.max(-1, Math.min(1, value)) * 32767), true);
    offset += 2;
  }
  return new Blob([data.buffer], {type: "audio/wav"});
}

export function setupRoomDiscussion(root, roomCode, currentStream) {
  const panel = root.querySelector("[data-room-discussion]");
  if (!panel) return {available() {}, stop() {}, soundChanged() {}};
  const get = name => panel.querySelector(`[data-discussion-${name}]`);
  const heading = get("status");
  const timeline = get("timeline");
  const draft = get("draft");
  const picker = get("archives");
  const clock = new Intl.DateTimeFormat("zh-CN", {hour:"2-digit", minute:"2-digit", second:"2-digit", hour12:false});
  let current = {}, generation = 0, poller, composing, consentBusy, dirty, armed = false;
  let cursor = 0, context, input, worklet, blocks = [], prefix = [], queue = [];
  let voiced = 0, silence = 0, count = 0, starts = 0, sending = false, captureError = "";
  let needsPause = true, quietBlocks = 0;

  const endpoint = () => panel.dataset.endpoint.replace("ROOM", encodeURIComponent(roomCode()));
  const pause = milliseconds => new Promise(resolve => window.setTimeout(resolve, milliseconds));

  function message(error) { heading.textContent = error; }

  async function call(action, values = {}, method = "POST") {
    const key = roomCode();
    if (!key) throw new Error("请先加入房间。");
    const address = new URL(endpoint(), location.origin);
    let response;
    if (method === "GET") {
      address.search = new URLSearchParams(values);
      response = await fetch(address, {cache:"no-store"});
    } else {
      const body = new FormData();
      body.set("action", action);
      for (const [name, value] of Object.entries(values)) body.set(name, value);
      const token = document.cookie.split("; ").find(row => row.startsWith("csrftoken="))?.split("=")[1]
        || document.querySelector("input[name=csrfmiddlewaretoken]")?.value || "";
      response = await fetch(address, {method, body, headers:{"X-CSRFToken":token}});
    }
    if (key !== roomCode()) throw new Error("已切换房间。");
    if (!response.ok) {
      let details = context ? "研讨请求未成功，请重新尝试。" : "研讨请求未成功。";
      try { details = (await response.json()).message || details; } catch {}
      throw Object.assign(new Error(details), {status:response.status});
    }
    return response.json();
  }

  function resetSegment() {
    blocks = [];
    prefix = [];
    count = voiced = silence = starts = 0;
  }

  function flush() {
    if (voiced >= MIN_VOICE && current.discussion && armed) {
      if (queue.length < MAX_QUEUE) {
        queue.push({
          discussion:current.discussion, nonce:crypto.randomUUID(),
          audio:wav(blocks), starts, generation,
        });
        void sendNext();
      } else {
        captureError = "部分发言未上传，转写队列已满。请短句发言或减少同时发言人数。";
        message(captureError);
      }
    }
    resetSegment();
  }

  function stopAudio({finish = false} = {}) {
    if (finish) flush();
    else { resetSegment(); queue = []; }
    armed = false;
    input?.disconnect();
    worklet?.disconnect();
    if (worklet) worklet.port.onmessage = null;
    context?.close().catch(() => {});
    context = input = worklet = undefined;
  }

  function soundChanged() {
    if (!currentStream()?.getAudioTracks()[0]?.enabled) {
      resetSegment();
      queue = [];
      needsPause = true;
      quietBlocks = 0;
    }
  }

  async function sendNext() {
    if (sending) return;
    sending = true;
    try {
      while (queue.length) {
        const chunk = queue.shift();
        for (let attempt = 0; attempt < 5 && chunk.generation === generation; attempt++) {
          try {
            await call("chunk", {discussion:chunk.discussion, nonce:chunk.nonce, audio:chunk.audio,
              age_ms:Math.max(0, Date.now() - chunk.starts)});
            captureError = "";
            break;
          } catch (error) {
            if (![503, undefined].includes(error.status) || attempt === 4) {
              if (error.status !== 403) {
                captureError = error.message;
                message(captureError);
              }
              break;
            }
            await pause(450 + attempt * 200);
            if ((!armed && current.status !== "draining")
                || !currentStream()?.getAudioTracks()[0]?.enabled
                || chunk.discussion !== current.discussion) break;
          }
        }
      }
    } finally { sending = false; }
  }

  function accumulate(event) {
    if (!armed || current.status !== "active" || !currentStream()?.getAudioTracks()[0]?.enabled) return;
    const block = event.data;
    const power = block.reduce((total, value) => total + value * value, 0) / block.length;
    const voice = power > .000045;
    if (needsPause) {
      quietBlocks = voice ? 0 : quietBlocks + 1;
      if (quietBlocks < PRE_ROLL) return;
      needsPause = false;
    }
    if (!blocks.length && !voice) {
      prefix.push(block);
      if (prefix.length > PRE_ROLL) prefix.shift();
      return;
    }
    if (!blocks.length) {
      blocks = prefix;
      prefix = [];
      count = blocks.length * block.length;
      starts = Date.now() - (blocks.length + 1) * block.length / SAMPLE_RATE * 1000;
    }
    blocks.push(block);
    count += block.length;
    if (voice) { voiced++; silence = 0; }
    else silence++;
    if (silence >= SILENCE_END || count >= MAX_SEGMENT) flush();
  }

  async function enableCapture() {
    if (!currentStream()) throw new Error("请先加入语音并允许浏览器访问麦克风。");
    const selected = current.discussion;
    const request = generation;
    const audioContext = new AudioContext();
    context = audioContext;
    try {
      await audioContext.resume();
      await audioContext.audioWorklet.addModule(panel.dataset.worklet);
      if (request !== generation || selected !== current.discussion || !currentStream() || audioContext !== context) {
        throw new Error("房间或麦克风状态已改变。");
      }
      input = audioContext.createMediaStreamSource(currentStream());
      worklet = new AudioWorkletNode(audioContext, "discussion-pcm", {channelCount:1, channelCountMode:"explicit"});
      worklet.port.onmessage = accumulate;
      input.connect(worklet).connect(audioContext.destination);
      const state = await call("consent", {discussion:selected, enabled:"1"});
      if (request !== generation || audioContext !== context) return;
      armed = true;
      needsPause = true;
      quietBlocks = 0;
      render(state);
    } catch (error) {
      if (audioContext === context) stopAudio();
      throw error;
    }
  }

  function downloadLink() {
    const download = get("archive-download");
    if (picker.value && roomCode()) {
      download.href = `${endpoint()}?action=download&discussion=${encodeURIComponent(picker.value)}`;
      download.hidden = false;
    } else download.hidden = true;
  }

  function render(incoming) {
    const old = current;
    if (incoming.discussion !== old.discussion) {
      stopAudio();
      timeline.replaceChildren();
      cursor = 0;
      dirty = false;
      captureError = "";
    }
    if (incoming.status === "draining" && old.status === "active") stopAudio({finish:true});
    if (incoming.status === "active" && !incoming.consent && armed && !consentBusy) stopAudio();
    current = incoming;
    for (const row of incoming.timeline || []) {
      if (timeline.querySelector(`[data-transcript-id="${row.id}"]`)) continue;
      const line = document.createElement("li");
      line.dataset.transcriptId = row.id;
      line.dataset.at = row.at;
      line.dataset.speakerId = row.speaker_id || "";
      line.textContent = `${clock.format(new Date(row.at))} ${row.speaker}：${row.text}`;
      const after = [...timeline.children].find(node => new Date(node.dataset.at) > new Date(row.at));
      timeline.insertBefore(line, after || null);
      cursor = Math.max(cursor, row.id);
    }
    const active = incoming.status === "active";
    const draining = incoming.status === "draining";
    get("host").hidden = !incoming.host;
    get("live").hidden = !active && !draining;
    get("topic").textContent = incoming.title || "";
    get("start").hidden = active || draining || incoming.status === "review";
    get("title").disabled = active || draining || incoming.status === "review";
    get("finish").hidden = !active;
    get("review").hidden = !incoming.host || incoming.status !== "review";
    get("consent").hidden = !active;
    get("consent").textContent = armed ? "停止记录我的发言" : "同意并记录我的发言";
    if (!dirty && (old.revision !== incoming.revision || old.discussion !== incoming.discussion)) draft.value = incoming.draft || "";
    const previous = picker.value;
    const archives = incoming.archives || [];
    picker.replaceChildren(...archives.map(item => new Option(item.title, item.id)));
    if (archives.some(item => String(item.id) === previous)) picker.value = previous;
    get("archive-picker").hidden = !archives.length;
    downloadLink();
    const state = {
      active: armed ? "正在记录未静音的发言。" : "研讨进行中，可自行选择是否提供本机发言。",
      draining: "正在收齐结尾片段。", review: "请校对纪要草稿。",
      archived: "纪要已归档，可下载。",
    };
    if (!composing) message(captureError || state[incoming.status] || "本房间暂无正在进行的语音研讨。");
    if (draining && incoming.host && incoming.drain_remaining <= 0 && !composing) void compose(false);
  }

  async function poll() {
    if (!roomCode()) return;
    const started = current.discussion;
    const request = generation;
    try {
      const next = await call("", {after:cursor}, "GET");
      if (generation !== request || started !== current.discussion) return;
      if (started !== next.discussion && cursor > 0) {
        render(await call("", {}, "GET"));
      } else render(next);
    } catch (error) {
      if (generation === request) message(error.message);
    }
  }

  async function compose(regenerate) {
    if (composing) return;
    const request = generation;
    const selected = current.discussion;
    composing = true;
    get("compose").disabled = true;
    message("正在用本机模型生成研讨纪要。");
    try {
      const next = await call("compose", {discussion:selected, regenerate:regenerate ? "1" : "0"});
      if (generation !== request || current.discussion !== selected) return;
      dirty = false;
      render(next);
    } catch (error) {
      if (generation === request) { await poll(); message(error.message); }
    } finally {
      composing = false;
      get("compose").disabled = false;
    }
  }

  async function hostAction(button, action, values) {
    const request = generation;
    button.disabled = true;
    try {
      const next = await call(action, values);
      if (request !== generation) return;
      dirty = false;
      render(next);
    } catch (error) {
      if (request === generation) message(error.message);
    } finally { button.disabled = false; }
  }

  get("start").addEventListener("click", event => hostAction(event.currentTarget, "start", {title:get("title").value}));
  get("finish").addEventListener("click", event => hostAction(event.currentTarget, "finish", {discussion:current.discussion}));
  get("consent").addEventListener("click", async event => {
    const button = event.currentTarget;
    button.disabled = consentBusy = true;
    try {
      if (armed) {
        stopAudio();
        render(await call("consent", {discussion:current.discussion, enabled:"0"}));
      } else await enableCapture();
    } catch (error) { message(error.message); }
    finally { button.disabled = consentBusy = false; }
  });
  draft.addEventListener("input", () => { dirty = true; });
  picker.addEventListener("change", downloadLink);
  get("compose").addEventListener("click", () => compose(true));
  for (const action of ["save", "archive"]) {
    get(action).addEventListener("click", event => hostAction(event.currentTarget, action, {
      discussion:current.discussion, draft:draft.value, revision:current.revision,
    }));
  }

  return {
    available(connected) {
      generation++;
      stopAudio();
      window.clearInterval(poller);
      render({});
      if (connected) {
        poller = window.setInterval(poll, 1500);
        void poll();
      } else message("加入房间后可参与研讨。");
    },
    stop() {
      stopAudio();
      get("consent").textContent = "同意并记录我的发言";
    },
    soundChanged,
  };
}

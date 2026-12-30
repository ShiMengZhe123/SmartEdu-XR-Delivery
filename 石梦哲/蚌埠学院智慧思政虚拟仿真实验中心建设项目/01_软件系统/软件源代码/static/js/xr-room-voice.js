import { setupRoomDiscussion } from "./xr-room-discussion.js?v=2";

export function setupRoomVoice(root, transmit, roomCode = () => "") {
  const panel = root.querySelector("[data-room-voice]");
  const join = panel.querySelector("[data-voice-join]");
  const mute = panel.querySelector("[data-voice-mute]");
  const state = panel.querySelector("[data-voice-state]");
  const devices = panel.querySelector("[data-voice-device]");
  const entries = panel.querySelector("[data-voice-members]");
  const floor = panel.querySelector("[data-voice-floor]");
  const requestFloor = panel.querySelector("[data-voice-request]");
  const muteClass = panel.querySelector("[data-voice-mute-class]");
  const peers = new Map();
  let localId = "";
  let stream;
  let connected = false;
  let generation = 0;
  let moderated = false;
  let host = false;
  let roster = [];
  let restricted = false;
  let awaitingFloor = false;
  let speakerTimer;
  let speakerName = "";
  const speaker = panel.querySelector("[data-voice-speaker]");
  const discussion = setupRoomDiscussion(root, roomCode, () => stream);

  async function updateSpeaker() {
    const current = generation;
    let loudest = 0.0001;
    let name = "";
    for (const [id, peer] of peers) {
      if (peer.muted || roster.some(member => member.id === id && member.restricted)) continue;
      try {
        const stats = await peer.connection.getStats();
        const source = [...stats.values()].find(row => row.type === "inbound-rtp" && row.kind === "audio");
        const energy = source?.totalAudioEnergy;
        if (typeof energy !== "number") continue;
        const delta = energy - (peer.lastEnergy ?? energy);
        peer.lastEnergy = energy;
        if (delta > loudest) {
          loudest = delta;
          name = peer.name;
        }
      } catch {
        // A peer can leave while its statistics are being collected.
      }
    }
    if (current === generation && speakerName !== name) {
      speakerName = name;
      speaker.textContent = name ? "正在发言 · " + name : "";
    }
  }

  function floorButton(label, kind, target) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button-secondary";
    button.textContent = label;
    button.addEventListener("click", () => send(kind, target));
    return button;
  }

  function render() {
    join.textContent = stream ? "退出语音" : "加入语音";
    join.disabled = !connected;
    mute.disabled = !stream || restricted || awaitingFloor;
    mute.textContent = stream?.getAudioTracks()[0]?.enabled ? "静音" : "解除静音";
    devices.disabled = Boolean(stream);
    if (floor) {
      requestFloor.hidden = !moderated || host || !stream;
      requestFloor.disabled = roster.some(member => member.id === localId && member.requesting);
      muteClass.hidden = !moderated || !host || !stream;
      floor.replaceChildren(...(host ? roster.filter(member => member.student).map(member => {
        const item = document.createElement("li");
        item.textContent = member.name + " · " + (member.requesting ? "申请发言" : member.restricted
          ? "发言受限" : member.muted ? "麦克风已静音" : "可发言");
        item.append(" ", member.restricted || member.requesting
          ? floorButton("允许发言", "allow-floor", member.id)
          : floorButton("禁言", "revoke-floor", member.id));
        return item;
      }) : []));
    }
    entries.replaceChildren(...[...peers.values()].map(peer => {
      const item = document.createElement("li");
      const label = {connected: "已连通", connecting: "连接中", failed: "连接失败"};
      item.textContent = peer.name + " · " + (peer.muted ? "麦克风已静音"
        : label[peer.connection.connectionState] ?? "等待连接");
      return item;
    }));
  }

  function send(kind, target = "", extra = {}) {
    return transmit({type: "voice", kind, target, ...extra});
  }

  function closePeer(id) {
    const peer = peers.get(id);
    if (!peer) return;
    peers.delete(id);
    peer.connection.onconnectionstatechange = null;
    peer.connection.onicecandidate = null;
    peer.connection.ontrack = null;
    peer.connection.close();
    peer.audio.srcObject = null;
    peer.audio.remove();
    render();
  }

  function close(announce) {
    discussion.stop();
    generation++;
    window.clearInterval(speakerTimer);
    speakerName = "";
    if (speaker) speaker.textContent = "";
    if (announce && stream) send("leave");
    for (const id of peers.keys()) closePeer(id);
    stream?.getTracks().forEach(track => track.stop());
    stream = undefined;
    roster = [];
    restricted = false;
    awaitingFloor = false;
    render();
  }

  function available(id, hasModeration = false, isHost = false) {
    close(false);
    localId = String(id || "");
    connected = Boolean(id);
    moderated = hasModeration;
    host = isHost;
    discussion.available(connected);
    state.textContent = connected ? "语音尚未加入。" : "加入课堂房间后可使用语音。";
    render();
  }

  function peerFor(message) {
    const id = message.from;
    if (peers.has(id)) return peers.get(id);
    const rtc = new RTCPeerConnection({iceServers: []});
    const audio = document.createElement("audio");
    audio.autoplay = true;
    audio.controls = true;
    audio.muted = roster.some(member => member.id === id && member.restricted);
    audio.setAttribute("aria-label", message.name + "的语音");
    panel.append(audio);
    const peer = {name: message.name, connection: rtc, audio, pending: [], makingOffer: false,
      muted: Boolean(message.muted)};
    peers.set(id, peer);
    stream.getAudioTracks().forEach(track => rtc.addTrack(track, stream));
    rtc.ontrack = event => {
      audio.srcObject = event.streams[0] ?? new MediaStream([event.track]);
      audio.play().catch(() => { state.textContent = "浏览器等待播放授权，可使用下方语音播放控件。"; });
    };
    rtc.onicecandidate = ({candidate}) => {
      if (candidate) send("candidate", id, {candidate: candidate.toJSON()});
    };
    rtc.onconnectionstatechange = render;
    render();
    return peer;
  }

  async function receive(message) {
    if (message.kind === "floor-state" && moderated && stream) {
      roster = message.roster;
      const previous = restricted;
      restricted = roster.some(member => member.id === localId && member.restricted);
      if (restricted) {
        const track = stream.getAudioTracks()[0];
        if (track) track.enabled = false;
        if (!previous) send("mute", "", {muted: true});
        state.textContent = "主持人已限制发言。";
      } else if (previous) {
        state.textContent = "主持人已允许发言。可自行解除静音。";
      } else if (awaitingFloor) {
        stream.getAudioTracks().forEach(track => { track.enabled = true; });
      }
      awaitingFloor = false;
      discussion.soundChanged();
      for (const [id, peer] of peers) {
        peer.audio.muted = roster.some(member => member.id === id && member.restricted);
      }
      render();
      return;
    }
    if (!stream || message.from === localId || (message.target && message.target !== localId)) return;
    const id = message.from;
    if (message.kind === "leave") {
      closePeer(id);
      return;
    }
    if (message.kind === "mute") {
      const known = peers.get(id);
      if (known) {
        known.muted = message.muted;
        render();
      }
      return;
    }
    const peer = peerFor(message);
    const rtc = peer.connection;
    const muted = !stream.getAudioTracks()[0].enabled;
    try {
      if (message.kind === "join") send("present", id, {muted});
      if (["join", "present"].includes(message.kind) && Number(localId) < Number(id)
          && !rtc.localDescription && !peer.makingOffer) {
        peer.makingOffer = true;
        try {
          await rtc.setLocalDescription(await rtc.createOffer());
          send("offer", id, {description: rtc.localDescription.toJSON()});
        } finally { peer.makingOffer = false; }
      } else if (message.kind === "offer" || message.kind === "answer") {
        await rtc.setRemoteDescription(message.description);
        for (const candidate of peer.pending.splice(0)) await rtc.addIceCandidate(candidate);
        if (message.kind === "offer") {
          await rtc.setLocalDescription(await rtc.createAnswer());
          send("answer", id, {description: rtc.localDescription.toJSON()});
        }
      } else if (message.kind === "candidate") {
        if (rtc.remoteDescription) await rtc.addIceCandidate(message.candidate);
        else peer.pending.push(message.candidate);
      }
    } catch (error) {
      if (rtc.signalingState !== "closed") state.textContent = "语音无法建立连接，请重新加入语音。";
    }
  }

  join.addEventListener("click", async () => {
    if (stream) {
      close(true);
      state.textContent = "已退出语音。";
      return;
    }
    const request = ++generation;
    join.disabled = true;
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error("当前地址无法访问麦克风，请通过安全地址打开。");
      const deviceId = devices.value;
      const captured = await navigator.mediaDevices.getUserMedia({
        video: false, audio: deviceId ? {deviceId: {exact: deviceId}} : true,
      });
      if (request !== generation || !connected) {
        captured.getTracks().forEach(track => track.stop());
        return;
      }
      stream = captured;
      awaitingFloor = moderated;
      if (awaitingFloor) captured.getAudioTracks().forEach(track => { track.enabled = false; });
      const choices = await navigator.mediaDevices.enumerateDevices();
      if (request !== generation || stream !== captured) return;
      devices.replaceChildren(new Option("系统默认麦克风", ""),
        ...choices.filter(device => device.kind === "audioinput" && device.deviceId)
          .map(device => new Option(device.label || "麦克风", device.deviceId)));
      devices.value = deviceId;
      if (!send("join", "", {muted: false})) {
        close(false);
        state.textContent = "课堂连接已中断，暂时无法加入语音。";
        return;
      }
      state.textContent = "已开启麦克风，等待其他成员加入。";
      if (speaker) speakerTimer = window.setInterval(updateSpeaker, 900);
    } catch (error) {
      if (request === generation) {
        close(false);
        state.textContent = "无法开启麦克风，请检查设备和浏览器权限。";
      }
    } finally { render(); }
  });

  mute.addEventListener("click", () => {
    const track = stream?.getAudioTracks()[0];
    if (!track || restricted) return;
    track.enabled = !track.enabled;
    send("mute", "", {muted: !track.enabled});
    discussion.soundChanged();
    render();
  });
  requestFloor?.addEventListener("click", () => send("request-floor"));
  muteClass?.addEventListener("click", () => send("mute-class"));
  window.addEventListener("pagehide", () => { discussion.available(false); close(true); });
  function reject(message) {
    close(false);
    state.textContent = message;
  }

  return {available, receive, reject};
}

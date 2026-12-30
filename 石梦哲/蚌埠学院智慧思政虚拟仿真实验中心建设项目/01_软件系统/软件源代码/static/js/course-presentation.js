const jobForm = document.querySelector("[data-presentation-job]");
if (jobForm) {
  const label = document.querySelector("[data-job-label]");
  const error = document.querySelector("[data-job-error]");
  const running = new Set(["parsing", "generating"]);
  let timer;
  async function status() {
    try {
      const response = await fetch(jobForm.action, {cache: "no-store"});
      if (!response.ok) return;
      const detail = await response.json();
      label.textContent = detail.label;
      error.textContent = detail.error;
      if (!running.has(detail.status)) {
        clearInterval(timer);
        if (running.has(jobForm.dataset.status)) location.reload();
      }
    } catch {
      error.textContent = "暂时无法读取运行状态。";
    }
  }
  if (running.has(jobForm.dataset.status)) timer = setInterval(status, 1500);
  jobForm.addEventListener("submit", async event => {
    event.preventDefault();
    const kind = event.submitter.value;
    const data = new FormData(jobForm);
    data.set("job", kind);
    jobForm.dataset.status = kind === "parse" ? "parsing" : "generating";
    label.textContent = kind === "parse" ? "正在解析" : "正在使用本机 Qwen 生成讲稿";
    for (const button of jobForm.querySelectorAll("button")) button.disabled = true;
    timer = setInterval(status, 1500);
    try {
      const response = await fetch(jobForm.action, {method: "POST", body: data});
      if (!response.ok) throw new Error((await response.json()).error);
      location.reload();
    } catch (failure) {
      error.textContent = failure.message || "课件任务请求失败。";
      clearInterval(timer);
      for (const button of jobForm.querySelectorAll("button")) button.disabled = false;
    }
  });
}

const player = document.querySelector("[data-presentation-player]");
if (player) startPlayer(player);

async function startPlayer(root) {
  const get = name => root.querySelector("[data-lesson-" + name + "]");
  const preview = root.dataset.preview === "1";
  const select = get("pages");
  const image = get("image");
  const transcript = get("text");
  const caption = get("caption");
  const avatar = get("avatar");
  const audio = get("audio");
  const checkpoint = get("checkpoint");
  const controls = get("answers");
  const playButton = get("play");
  const nextButton = get("next");
  const seek = get("seek");
  const status = get("status");
  const csrf = get("ask").elements.csrfmiddlewaretoken.value;
  let state;
  let page;
  let elapsed = 0;
  let timer;
  let pending = false;
  let completed = false;
  const favorite = get("favorite");
  const sharing = get("sharing");

  function showTime() {
    seek.value = elapsed;
    get("time").textContent = Math.floor(elapsed) + " / " + page.seconds + " 秒";
    nextButton.disabled = pending || elapsed < page.seconds || !page.passed || completed;
    nextButton.textContent = state.position === state.pages.length - 1 ? "完成课程" : "下一页";
  }

  function draw() {
    page = state.available.find(item => item.position === state.position);
    if (!page) return;
    elapsed = state.offset;
    const src = page.audio ? root.dataset.audio.replace(/\/0\/$/, "/" + page.number + "/") : "";
    if (src && audio.getAttribute("src") !== src) audio.src = src;
    if (!src && audio.hasAttribute("src")) { audio.removeAttribute("src"); audio.load(); }
    completed = state.completed;
    showFavorite();
    select.replaceChildren(...state.pages.map((item, index) => {
      const option = new Option((item.chapter ? item.chapter + " · " : "") + item.title, index);
      option.disabled = !state.available.some(available => available.position === index);
      return option;
    }));
    select.value = state.position;
    get("title").textContent = page.title;
    get("progress").textContent = completed ? "已完成" : (state.position + 1) + " / " + state.pages.length + " 页";
    image.hidden = !page.image;
    if (page.image) {
      image.src = root.dataset.image.replace(/\/0\/$/, "/" + page.number + "/");
      image.alt = "原文第 " + page.number + " 页";
    }
    transcript.hidden = page.image;
    transcript.textContent = page.text;
    caption.textContent = page.narration;
    seek.max = page.seconds;
    controls.replaceChildren();
    const question = page.checkpoint;
    get("stem").textContent = question.stem || "";
    for (const option of question.options || []) {
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.name = "answer";
      input.type = question.question_type === "multiple_choice" ? "checkbox" : "radio";
      input.value = option.key;
      label.append(input, " " + option.key + " · " + option.text);
      controls.append(label);
    }
    if (question.question_type === "true_false" && !controls.childElementCount) {
      for (const [value, label] of [["TRUE", "正确"], ["FALSE", "错误"]]) {
        const choice = document.createElement("label");
        const input = document.createElement("input");
        input.type = "radio";
        input.name = "answer";
        input.value = value;
        choice.append(input, " " + label);
        controls.append(choice);
      }
    }
    if (question.stem && !controls.childElementCount) {
      const input = document.createElement("textarea");
      input.name = "answer";
      input.required = true;
      input.maxLength = 4000;
      input.setAttribute("aria-label", "课堂答案");
      controls.append(input);
    }
    checkpoint.hidden = preview || !question.stem || page.passed || elapsed < page.seconds;
    showTime();
  }

  async function post(action, values = {}, answers = []) {
    const data = new URLSearchParams({action, position: state.position, offset: Math.floor(elapsed), ...values});
    for (const answer of answers) data.append("answer", answer);
    const response = await fetch(root.dataset.state, {method: "POST", headers: {"X-CSRFToken": csrf}, body: data});
    const updated = await response.json();
    if (!response.ok) throw new Error(updated.error || "请求失败。");
    return updated;
  }

  function pause() {
    clearInterval(timer);
    timer = undefined;
    playButton.textContent = "开始播放";
    audio.pause();
    avatar.contentWindow?.postMessage({type: "course-narration", playing: false}, location.origin);
  }

  async function transition(action, values = {}, answers = []) {
    if (!page || pending) return false;
    pause();
    pending = true;
    let success = false;
    try {
      if (preview && action === "next") {
        if (state.position < state.pages.length - 1) { state.position++; state.offset = 0; }
        else { state.completed = true; state.offset = page.seconds; }
      } else if (preview && action === "seek") {
        state.position = Number(values.position);
        state.offset = Number(values.offset);
      } else if (!preview) {
        state = await post(action, values, answers);
      }
      status.textContent = state.feedback || (state.completed ? "课程学习已完成。" : "");
      success = true;
    } catch (failure) {
      status.textContent = failure.message;
    } finally {
      pending = false;
      draw();
    }
    return success;
  }

  playButton.addEventListener("click", async () => {
    if (!page || completed || pending) return;
    if (timer) {
      await transition("pause");
      return;
    }
    if (elapsed >= page.seconds) return;
    playButton.textContent = "暂停";
    let last = performance.now();
    if (page.audio) {
      audio.currentTime = Math.min(elapsed, Number.isFinite(audio.duration) ? audio.duration : elapsed);
      if (!audio.ended) {
        try { await audio.play(); }
        catch { status.textContent = "讲解音频暂时无法播放，可以继续使用字幕。"; }
      }
    }
    if (!preview) {
      pending = true;
      try { await post("tick"); }
      catch (failure) { status.textContent = failure.message; pause(); return; }
      finally { pending = false; }
    }
    if (!audio.paused) tellAvatar(true);
    let lastSync = elapsed;
    timer = setInterval(async () => {
      const now = performance.now();
      const clock = page.audio && !audio.paused && !audio.ended ? audio.currentTime : elapsed + Math.min(1, (now - last) / 1000);
      elapsed = Math.min(page.seconds, clock);
      last = now;
      showTime();
      if (elapsed >= page.seconds && !pending) {
        pause();
        if (!preview) await transition("pause");
        if (!preview && page.checkpoint.stem && !page.passed) {
          checkpoint.hidden = false;
          status.textContent = "请先完成课堂答题。";
        } else {
          const continuePlayback = await transition("next");
          if (continuePlayback && !completed) playButton.click();
        }
      } else if (!preview && !pending && elapsed - lastSync >= 4) {
        pending = true;
        lastSync = elapsed;
        try { await post("tick"); }
        catch (failure) { status.textContent = failure.message; pause(); }
        finally { pending = false; }
      }
    }, 180);
  });
  nextButton.addEventListener("click", () => transition("next"));
  select.addEventListener("change", () => transition("seek", {position: select.value, offset: 0}));
  seek.addEventListener("change", () => transition("seek", {position: state.position, offset: seek.value}));
  checkpoint.addEventListener("submit", event => {
    event.preventDefault();
    transition("answer", {}, new FormData(checkpoint).getAll("answer"));
  });
  get("subtitles").addEventListener("change", event => { caption.hidden = !event.target.checked; });
  const avatarToggle = get("avatar-toggle");
  function showAvatar() {
    avatar.hidden = !avatarToggle.checked;
    if (avatarToggle.checked && !avatar.hasAttribute("src")) avatar.src = avatar.dataset.src;
  }
  avatarToggle.addEventListener("change", showAvatar);
  const tellAvatar = playing => avatar.contentWindow?.postMessage({type: "course-narration", playing}, location.origin);
  audio.addEventListener("ended", () => tellAvatar(false));
  window.addEventListener("message", event => {
    if (event.origin === location.origin && event.source === avatar.contentWindow && event.data?.type === "course-avatar-ready") {
      tellAvatar(!audio.paused && !audio.ended);
    }
  });
  showAvatar();

  function showFavorite() {
    if (!favorite) return;
    favorite.disabled = false;
    favorite.textContent = state.favorite ? "取消收藏" : "收藏课程";
    favorite.setAttribute("aria-pressed", String(state.favorite));
  }

  favorite?.addEventListener("click", async () => {
    favorite.disabled = true;
    try {
      const response = await fetch(root.dataset.favorite, {method: "POST", headers: {"X-CSRFToken": csrf},
        body: new URLSearchParams({favorite: state.favorite ? "0" : "1"})});
      if (!response.ok) throw new Error("暂时无法保存收藏。");
      state.favorite = (await response.json()).favorite;
      sharing.textContent = state.favorite ? "已收藏课程。" : "已取消收藏。";
    } catch (failure) {
      sharing.textContent = failure.message;
    } finally {
      showFavorite();
    }
  });

  get("share").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(location.origin + location.pathname);
      sharing.textContent = "已复制课程链接。";
    } catch {
      sharing.textContent = location.origin + location.pathname;
    }
  });

  get("transcribe").addEventListener("submit", async event => {
    event.preventDefault();
    const button = event.submitter;
    const feedback = get("transcript-status");
    button.disabled = true;
    feedback.textContent = "正在本机识别…";
    try {
      const response = await fetch(root.dataset.transcribe, {method: "POST",
        body: new FormData(event.target), headers: {"X-CSRFToken": csrf}});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      if (!result.text) throw new Error("未识别出有效语句，请重录或输入文字。");
      get("ask").elements.question.value = result.text.slice(0, 1000);
      feedback.textContent = result.notice;
    } catch (failure) {
      feedback.textContent = failure.message || "当前录音无法转写。";
    } finally { button.disabled = false; }
  });

  get("ask").addEventListener("submit", async event => {
    event.preventDefault();
    const button = event.submitter;
    button.disabled = true;
    get("answer").textContent = "正在检索课程资料并等待本机 Qwen。";
    get("citations").replaceChildren();
    try {
      const response = await fetch(root.dataset.ask, {method: "POST", body: new FormData(event.target)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "课程问答失败。");
      get("answer").textContent = result.answer;
      for (const reference of result.references) {
        const item = document.createElement("li");
        item.textContent = result.source + " · 第 " + reference.page + " 页 · " + reference.quote;
        get("citations").append(item);
      }
    } catch (failure) {
      get("answer").textContent = failure.message;
    } finally {
      button.disabled = false;
    }
  });

  window.addEventListener("pagehide", () => {
    if (preview || !timer || !page) return;
    pause();
    fetch(root.dataset.state, {method: "POST", keepalive: true, headers: {"X-CSRFToken": csrf},
      body: new URLSearchParams({action: "pause", position: state.position, offset: Math.floor(elapsed)})});
  });
  try {
    const response = await fetch(root.dataset.state, {cache: "no-store"});
    if (!response.ok) throw new Error("暂时无法加载课程。");
    state = await response.json();
    draw();
  } catch (failure) {
    status.textContent = failure.message;
    playButton.disabled = true;
    nextButton.disabled = true;
  }
}

const form = document.querySelector("[data-ai-chat]");
const settings = document.querySelector("#ai-models");
if (settings) {
  document.querySelector("[data-open-models]").addEventListener("click", () => settings.showModal());
  settings.querySelector("[data-close-models]").addEventListener("click", () => settings.close());
  if (settings.hasAttribute("data-show")) settings.showModal();
  const provider = settings.querySelector("[name=provider]");
  const endpoint = settings.querySelector("[name=endpoint]");
  const bases = JSON.parse(document.querySelector("#ai-provider-bases").textContent);
  provider.addEventListener("change", () => { endpoint.value = bases[provider.value] || ""; });
}
for (const button of document.querySelectorAll("[data-copy-answer]")) {
  button.addEventListener("click", async () => {
    const text = button.closest("article").querySelector("[data-answer-text]").textContent;
    await navigator.clipboard.writeText(text);
    button.textContent = "已复制";
  });
}

if (form) {
  const list = document.querySelector(".ai-message-list");
  const state = form.querySelector("[role=status]");
  const stop = form.querySelector("[data-stop]");
  const send = form.querySelector("[data-send]");
  const regenerate = form.querySelector("[data-regenerate]");
  const csrf = form.elements.csrfmiddlewaretoken.value;
  let controller;
  let invocation;
  stop.addEventListener("click", async () => {
    if (invocation) {
      try {
        await fetch("/ai/invocations/" + invocation + "/stop/", {
          method: "POST", headers: {"X-CSRFToken": csrf},
        });
      } finally { controller?.abort(); }
    } else controller?.abort();
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (controller) return;
    const data = new FormData(form);
    if (event.submitter === regenerate) data.set("regenerate", "1");
    if (form.elements.confirm && !form.elements.confirm.checked) {
      state.textContent = "请先确认本次个人在线请求。";
      return;
    }
    controller = new AbortController();
    invocation = undefined;
    send.disabled = true;
    if (regenerate) regenerate.disabled = true;
    stop.hidden = false;
    state.textContent = "等待模型响应…";
    const preview = document.createElement("article");
    preview.className = "ai-message ai-message-assistant";
    const content = document.createElement("div");
    content.className = "ai-stream-text";
    preview.append(content);
    list.append(preview);
    try {
      const response = await fetch(form.action, {method:"POST", body:data, signal:controller.signal});
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error);
      }
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      let complete = false;
      try {
        for (;;) {
          const {done, value} = await reader.read();
          if (done) break;
          buffer += value;
          const lines = buffer.split("\n");
          buffer = lines.pop();
          for (const line of lines) {
            if (!line.trim()) continue;
            const frame = JSON.parse(line);
            if (frame.invocation) invocation = frame.invocation;
            if (frame.chunk) {
              state.textContent = "正在生成…";
              content.append(document.createTextNode(frame.chunk));
              list.scrollTop = list.scrollHeight;
            }
            if (frame.error) throw new Error(frame.error);
            if (frame.stopped) throw new DOMException("Stopped", "AbortError");
            if (frame.done) complete = true;
          }
        }
      } finally { await reader.cancel().catch(() => {}); }
      if (!complete) throw new Error("连接提前结束，请重试。");
      location.reload();
    } catch (error) {
      state.textContent = error.name === "AbortError" ? "已停止生成。" : (error.message || "模型请求失败。");
      if (!content.textContent) preview.remove();
    } finally {
      controller = undefined;
      invocation = undefined;
      stop.hidden = true;
      send.disabled = false;
      if (regenerate) regenerate.disabled = false;
    }
  });
}

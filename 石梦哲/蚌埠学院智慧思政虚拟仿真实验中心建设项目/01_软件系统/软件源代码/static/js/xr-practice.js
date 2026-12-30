const task = document.querySelector("[data-practice-task]");
const frame = task.querySelector("[data-practice-frame]");
const form = task.querySelector("[data-practice-step]");
const check = form?.querySelector("[data-check-operation]");
const status = form?.querySelector("[data-practice-status]");

if (check) {
  let timer;
  let pending = false;
  const enable = () => {
    check.disabled = false;
    status.textContent = "";
  };
  window.addEventListener("message", event => {
    if (event.origin !== location.origin || event.source !== frame.contentWindow) return;
    if (event.data?.type === "practice-ready") {
      enable();
      return;
    }
    if (!pending || event.data?.type !== "practice-snapshot") return;
    clearTimeout(timer);
    pending = false;
    for (const input of form.querySelectorAll("input[type=hidden][data-snapshot-field]")) {
      input.value = event.data[input.name] ?? "";
    }
    HTMLFormElement.prototype.submit.call(form);
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (pending) return;
    pending = true;
    check.disabled = true;
    status.textContent = "正在核对当前动画状态。";
    frame.contentWindow.postMessage({type: "practice-snapshot-request"}, location.origin);
    timer = setTimeout(() => {
      pending = false;
      check.disabled = false;
      status.textContent = "暂时无法读取播放器。请在场景加载后重试。";
    }, 5000);
  });
  frame.addEventListener("load", () => {
    frame.contentWindow.postMessage({type: "practice-ready-request"}, location.origin);
  });
}

import {practiceOutbox, resumePracticeOutbox} from "./xr-practice-outbox.js";

const resume = document.querySelector("[data-practice-resume]");
if (resume) {
  resumePracticeOutbox(resume.dataset.student, resume.dataset.sync, (item, message) => {
    resume.textContent = message || item.message;
  });
}

const panel = document.querySelector("[data-browser-offline]");
if (panel && "serviceWorker" in navigator && "caches" in window) {
  const save = panel.querySelector("button");
  const link = panel.querySelector("a");
  const status = panel.querySelector("p");
  const key = "smartedu.offline-gallery." + panel.dataset.scope;
  const prefix = "smartedu-xr-offline-";
  practiceOutbox(panel.dataset.scope, panel.dataset.sync, (item, message) => {
    status.textContent = message || item.message;
  });
  const show = path => {
    link.href = path;
    link.hidden = false;
  };
  save.disabled = false;
  function savedGallery() {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  }
  {
    const prior = savedGallery();
    if (prior?.expires > Date.now() && typeof prior.path === "string"
        && prior.path.startsWith(new URL(".", new URL(panel.dataset.worker, location.href)).pathname)) show(prior.path);
  }
  async function download(path) {
    const response = await fetch(path, {cache: "no-store", redirect: "error"});
    if (!response.ok) throw new Error("无法读取场馆文件");
    return response;
  }
  save.addEventListener("click", async () => {
    const id = crypto.randomUUID();
    const cacheName = prefix + id;
    save.disabled = true;
    status.textContent = "正在保存场馆和练习文件。";
    try {
      const worker = await navigator.serviceWorker.register(panel.dataset.worker);
      const active = worker.installing || worker.waiting;
      if (!worker.active && active) {
        await new Promise((resolve, reject) => {
          function check() {
            if (active.state === "activated") resolve();
            if (active.state === "redundant") reject(new Error("离线服务安装失败"));
          }
          active.addEventListener("statechange", check);
          check();
        });
      }
      const info = await (await download(panel.dataset.manifest)).json();
      if (info.scope !== panel.dataset.scope) throw new Error("请重新登录");
      const root = new URL(worker.scope).pathname + id + "/";
      const response = await download(info.page);
      const expires = Number(response.headers.get("X-XR-Offline-Until")) * 1000;
      if (expires <= Date.now()) throw new Error("保存期限无效");
      const cache = await caches.open(cacheName);
      for (const [target, source] of Object.entries(info.files)) {
        await cache.put(root + target, await download(source));
      }
      await cache.put(root + "index.html", response);
      const previous = savedGallery();
      const path = root + "index.html";
      localStorage.setItem(key, JSON.stringify({id, path, expires}));
      show(path);
      status.textContent = "离线场馆已保存，保存打开链接可在断网时使用。";
      if (previous?.id) await caches.delete(prefix + previous.id);
    } catch {
      await caches.delete(cacheName);
      status.textContent = "保存失败。请检查网络或浏览器存储空间后重试。";
    } finally {
      save.disabled = false;
    }
  });
}

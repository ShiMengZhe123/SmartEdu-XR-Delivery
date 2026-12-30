export function practiceOutbox(scope, url, onUpdate = () => {}) {
  const prefix = "smartedu.practice.outbox." + scope + ".";
  const storage = localStorage;
  let running = false;
  let timer;
  let backoff = 5000;

  function read() {
    const records = [];
    for (const key of Object.keys(storage)) {
      if (!key.startsWith(prefix)) continue;
      try {
        const item = JSON.parse(storage.getItem(key));
        if (item && typeof item.id === "string") records.push(item);
      } catch {}
    }
    return records;
  }

  function keyFor(item) { return prefix + item.id; }
  function put(item) { storage.setItem(keyFor(item), JSON.stringify(item)); }
  function retry() {
    timer = setTimeout(flush, backoff);
    backoff = Math.min(backoff * 2, 60000);
  }

  async function flush() {
    if (!url || running || !navigator.onLine) return;
    clearTimeout(timer);
    const pending = read().filter(item => item.state === "pending");
    if (!pending.length) return;
    running = true;
    try {
      const session = await fetch(url, {cache: "no-store", redirect: "error"});
      if ([401, 403].includes(session.status)) {
        onUpdate(null, "登录原学生账号后将继续同步。");
        retry();
        return;
      }
      if (!session.ok) throw new Error();
      const {csrf, student} = await session.json();
      if (String(student) !== scope.split(":")[0]) {
        onUpdate(null, "请切换至下载练习的学生账号。");
        retry();
        return;
      }
      for (const item of pending) {
        const response = await fetch(url, {
          method: "POST", cache: "no-store", redirect: "error",
          headers: {"X-CSRFToken": csrf},
          body: new URLSearchParams({record: item.record}),
        });
        if (response.ok || response.status === 422) {
          const result = await response.json();
          item.state = result.saved ? "saved" : "rejected";
          item.message = (result.saved ? (result.passed ? "已同步并通过。" : "已同步，尚未通过。") : "同步被拒绝。") + result.text;
          if (result.saved) delete item.record;
          put(item);
          onUpdate(item);
        } else {
          throw new Error();
        }
      }
      backoff = 5000;
      if (read().some(item => item.state === "pending")) timer = setTimeout(flush, 0);
    } catch {
      onUpdate(null, "同步暂未完成，记录保留并将重试。");
      retry();
    } finally { running = false; }
  }

  if (url) {
    window.addEventListener("online", () => { backoff = 5000; flush(); });
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) flush();
    });
    flush();
  }
  return {
    get(id) {
      try { return JSON.parse(storage.getItem(prefix + id)); } catch { return null; }
    },
    queue(raw) {
      const record = JSON.parse(raw);
      if (!storage.getItem(prefix + record.id)) put({
        id: record.id, record: raw, state: "pending", message: "待联网同步。",
      });
      flush();
    },
    flush,
  };
}

export function resumePracticeOutbox(student, url, onUpdate) {
  const prefix = "smartedu.practice.outbox." + student + ":";
  const scopes = new Set();
  for (const key of Object.keys(localStorage)) {
    if (key.startsWith(prefix)) {
      scopes.add(student + ":" + key.slice(prefix.length).split(".")[0]);
    }
  }
  for (const scope of scopes) practiceOutbox(scope, url, onUpdate);
}

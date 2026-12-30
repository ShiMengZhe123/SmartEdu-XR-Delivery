(() => {
  const csrfToken = () =>
    document.querySelector("[name='csrfmiddlewaretoken']")?.value || "";

  const learningWidget = document.querySelector("[data-learning-widget]");
  if (learningWidget) {
    const state = document.querySelector("[data-learning-heartbeat-state]");
    const progress = document.querySelector("[data-learning-progress]");
    let heartbeatUrl = "";
    let pauseUrl = "";
    let heartbeatTimer = null;
    let running = false;

    const setState = (message, active = false) => {
      if (!state) return;
      state.textContent = message;
      state.classList.toggle("is-active", active);
    };

    const pause = () => {
      window.clearInterval(heartbeatTimer);
      heartbeatTimer = null;
      if (!running || !pauseUrl) return;
      running = false;
      fetch(pauseUrl, {
        method: "POST",
        keepalive: true,
        credentials: "same-origin",
        headers: {
          "X-CSRFToken": csrfToken(),
          "X-Requested-With": "XMLHttpRequest",
        },
      }).catch(() => {});
    };

    const heartbeat = async () => {
      if (!running || !heartbeatUrl) return;
      try {
        const response = await fetch(heartbeatUrl, {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "X-CSRFToken": csrfToken(),
            "X-Requested-With": "XMLHttpRequest",
          },
        });
        const result = await response.json();
        if (!response.ok || !result.ok) throw new Error(result.message || "心跳失败");
        setState("正在记录有效学习时长", true);
      } catch {
        setState("学习计时暂时中断，将不记录异常时间");
      }
    };

    const start = async () => {
      if (running) return;
      setState("正在建立学习会话…");
      const formData = new FormData();
      formData.append("csrfmiddlewaretoken", csrfToken());
      if (learningWidget.dataset.chapterId) {
        formData.append("chapter_id", learningWidget.dataset.chapterId);
      }
      try {
        const response = await fetch(learningWidget.dataset.startUrl, {
          method: "POST",
          body: formData,
          credentials: "same-origin",
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        const result = await response.json();
        if (!response.ok || !result.ok) throw new Error(result.message || "无法开始学习");
        heartbeatUrl = result.heartbeat_url;
        pauseUrl = result.pause_url;
        running = true;
        setState("正在记录有效学习时长", true);
        heartbeatTimer = window.setInterval(heartbeat, 20000);
      } catch (error) {
        setState(error.message || "学习记录暂时不可用");
      }
    };

    document.addEventListener("visibilitychange", () => {
      if (document.hidden) pause();
      else start();
    });
    window.addEventListener("pagehide", pause);
    start();

    document.querySelectorAll("[data-complete-chapter]").forEach((button) => {
      button.addEventListener("click", async () => {
        button.disabled = true;
        try {
          const response = await fetch(button.dataset.url, {
            method: "POST",
            credentials: "same-origin",
            headers: {
              "X-CSRFToken": csrfToken(),
              "X-Requested-With": "XMLHttpRequest",
            },
          });
          const result = await response.json();
          if (!response.ok || !result.ok) throw new Error(result.message || "操作失败");
          button.textContent = "本章已完成";
          button.classList.remove("button-secondary");
          button.classList.add("button-primary");
          if (progress) progress.textContent = `${result.progress_percent}%`;
        } catch (error) {
          button.disabled = false;
          window.alert(error.message || "暂时无法完成章节，请重试。");
        }
      });
    });
  }

  document.querySelectorAll("[data-line-chart]").forEach((container) => {
    const source = document.getElementById(container.dataset.lineChart);
    const svg = container.querySelector("svg");
    if (!source || !svg) return;
    const data = JSON.parse(source.textContent);
    if (!data.length) return;
    const width = 700;
    const height = 240;
    const padding = { left: 42, right: 18, top: 20, bottom: 34 };
    const innerWidth = width - padding.left - padding.right;
    const innerHeight = height - padding.top - padding.bottom;
    const observedMaximum = Math.max(0, ...data.map((item) => Number(item.minutes)));
    const safeMaximum = Math.max(0.1, observedMaximum);
    const rawStep = safeMaximum / 4;
    const magnitude = 10 ** Math.floor(Math.log10(rawStep));
    const normalizedStep = rawStep / magnitude;
    const niceStep =
      (normalizedStep <= 1 ? 1 : normalizedStep <= 2 ? 2 : normalizedStep <= 5 ? 5 : 10) *
      magnitude;
    const chartMaximum = niceStep * 4;
    const formatTick = (value) =>
      niceStep < 1
        ? value.toFixed(1).replace(/\.0$/, "")
        : String(Math.round(value));
    const points = data.map((item, index) => {
      const x =
        padding.left +
        (data.length === 1 ? innerWidth / 2 : (index / (data.length - 1)) * innerWidth);
      const y =
        padding.top +
        innerHeight -
        (Number(item.minutes) / chartMaximum) * innerHeight;
      return { x, y, ...item };
    });
    const namespace = "http://www.w3.org/2000/svg";
    const append = (tag, attributes, text = "") => {
      const node = document.createElementNS(namespace, tag);
      Object.entries(attributes).forEach(([key, value]) =>
        node.setAttribute(key, value),
      );
      if (text) node.textContent = text;
      svg.appendChild(node);
      return node;
    };
    for (let line = 0; line <= 4; line += 1) {
      const y = padding.top + (innerHeight / 4) * line;
      append("line", {
        x1: padding.left,
        x2: width - padding.right,
        y1: y,
        y2: y,
        class: "chart-grid",
      });
      append(
        "text",
        { x: 5, y: y + 4 },
        formatTick(chartMaximum - niceStep * line),
      );
    }
    const linePoints = points.map((point) => `${point.x},${point.y}`).join(" ");
    append("polyline", { points: linePoints, class: "chart-line" });
    points.forEach((point) => {
      append("circle", {
        cx: point.x,
        cy: point.y,
        r: 5,
        class: "chart-point",
      });
      const label = new Date(`${point.date}T00:00:00`).toLocaleDateString("zh-CN", {
        month: "numeric",
        day: "numeric",
      });
      append(
        "text",
        {
          x: point.x,
          y: height - 10,
          "text-anchor": "middle",
        },
        label,
      );
      append(
        "text",
        {
          x: point.x,
          y: point.y - 13,
          "text-anchor": "middle",
        },
        `${point.minutes}`,
      );
    });
  });
})();

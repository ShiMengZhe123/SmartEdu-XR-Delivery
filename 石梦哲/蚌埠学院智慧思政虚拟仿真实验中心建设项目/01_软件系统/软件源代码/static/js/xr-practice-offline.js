import { practiceOutbox } from "./xr-practice-outbox.js";

const fields = ["object", "clip", "seconds", "duration", "status", "speed", "played", "finished", "restored",
  "continuous"];

export function mountOfflinePractice(panel, data, motion, snapshot) {
  if (!panel || !data?.items?.length) return;
  const selector = panel.querySelector("[data-offline-task]");
  const steps = panel.querySelector("[data-offline-steps]");
  const feedback = panel.querySelector("[data-offline-feedback]");
  const key = "smartedu.offline.practice." + data.scope;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(key)) || {}; } catch {}
  const outbox = practiceOutbox(data.scope, data.sync_url, (item, message) => {
    if (!item || saved[selector.value]?.recordId === item.id) feedback.textContent = message || item.message;
  });
  selector.replaceChildren(...data.items.map(task => new Option(task.title, task.id)));

  function add(tag, text, parent = steps) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    parent.append(node);
    return node;
  }

  function button(label, action) {
    const node = add("button", label);
    node.type = "button";
    node.className = "button button-secondary";
    node.addEventListener("click", action);
    return node;
  }

  function persist(text) {
    try {
      localStorage.setItem(key, JSON.stringify(saved));
      feedback.textContent = text;
    } catch {
      feedback.textContent = "设备未能保存进度。请复制记录并在退出前妥善保存。";
    }
  }

  function compact(sample) {
    return Object.fromEntries(fields.map(field => [field, String(sample[field] ?? "")]));
  }

  function open(chooseClip = true) {
    const task = data.items.find(item => item.id === selector.value);
    if (!task) return;
    const draft = saved[task.id] ||= {};
    steps.replaceChildren();
    feedback.textContent = outbox.get(draft.recordId)?.message || "";
    add("p", task.goal);
    add("p", task.observe);
    button("重置本地练习", () => {
      delete saved[task.id];
      open();
      persist("本地练习已重置。");
    });

    if (task.clip) {
      function locate() {
        if (motion.selectById("base-scene", task.clip)) {
          motion.focus();
          motion.loop.checked = false;
        }
      }
      if (chooseClip) locate();
      button("定位本项动画", locate);
      function capture(step) {
        const sample = snapshot();
        if (!sample || sample.clip !== task.clip || sample.object !== "base-scene") {
          feedback.textContent = "请在动态教学演示中选择本项动画。";
          return;
        }
        if (step === "observe" && task.objective) {
          if (!sample.played) {
            feedback.textContent = "请实际播放本展项，再按观察步骤操作。";
            return;
          }
          if (["end", "slow"].includes(task.mode) && !sample.continuous) {
            feedback.textContent = "请从起始位置连续播放，不要用时间轴跳过动作。";
            return;
          }
        }
        const fraction = sample.duration > 0 ? sample.seconds / sample.duration : 0;
        const checked = step === "restore" ? sample.restored && sample.seconds === 0 :
          task.mode === "mid" ? sample.status === "paused" && fraction >= .35 && fraction <= .65 :
          task.mode === "slow" ? sample.played && sample.speed === .5 && fraction >= .2 :
          task.mode === "end" ? sample.finished && fraction >= .98 : sample.played && fraction >= .15;
        if (!checked) {
          feedback.textContent = step === "restore" ? "先在播放器中停止并复原。" : "尚未达到观察条件，请按练习提示操作。";
          return;
        }
        draft[step] = compact(sample);
        delete draft.exportRecord;
        open(false);
        persist("操作步骤已保存在本机。");
      }
      if (!draft.observe) button("记录当前观察", () => capture("observe"));
      else add("p", "已记录观察。");
      if (!draft.observe) return;
      if (!draft.restore) button("记录模型复原", () => capture("restore"));
      else add("p", "已记录复原。");
    } else {
      const available = new Set(draft.read || []);
      const selects = [];
      for (const source of task.sources) {
        const detail = add("details");
        add("summary", source.name, detail);
        add("p", source.text, detail);
        const makeAvailable = () => {
          if (!detail.open || (image && !image.naturalWidth)) return;
          available.add(source.id);
          draft.read = [...available];
          for (const select of selects) {
            for (const option of select.options) {
              if (Number(option.value) === source.id) option.disabled = false;
            }
          }
          persist("材料查阅进度已保存。");
        };
        const image = source.image ? add("img", "", detail) : null;
        if (image) {
          image.alt = source.name;
          image.width = 280;
          image.loading = "lazy";
          image.src = source.image;
          image.addEventListener("load", makeAvailable);
        }
        detail.addEventListener("toggle", makeAvailable);
      }
      if (task.ordered) add("p", "请按题目要求的顺序登记。");
      for (const name of ["source_first", "source_second"]) {
        const label = add("label", name === "source_first" ? "材料 1 " : "材料 2 ");
        const select = add("select", "", label);
        selects.push(select);
        select.add(new Option("查阅后选择", ""));
        for (const source of task.sources) {
          const option = new Option(source.name, source.id);
          option.disabled = !available.has(source.id);
          select.add(option);
        }
        select.value = draft[name] || "";
        select.addEventListener("change", () => {
          draft[name] = select.value;
          delete draft.exportRecord;
          delete draft.recordId;
          persist("材料选择已保存。");
          if (data.sync_url && saveRecord()) renderExport();
        });
      }
    }

    add("p", task.question);
    const choice = add("select");
    choice.setAttribute("aria-label", "请选择答案");
    choice.add(new Option("请选择答案", ""));
    task.options.forEach((value, index) => choice.add(new Option(value, index)));
    choice.value = draft.answer ?? "";
    choice.addEventListener("change", () => {
      draft.answer = choice.value;
      delete draft.exportRecord;
      delete draft.recordId;
      persist("答案已保存在本机。");
      if (data.sync_url && saveRecord()) renderExport();
    });

    function saveRecord() {
      const sourceSelection = draft.source_first && draft.source_second && draft.source_first !== draft.source_second;
      if (draft.answer === undefined || draft.answer === "" || !(task.clip ? draft.restore : sourceSelection)) {
        return false;
      }
      const {read, exportRecord, recordId, ...operations} = draft;
      draft.exportRecord ||= JSON.stringify({task: task.id, operations, grant: data.grant, id: crypto.randomUUID()});
      draft.recordId = JSON.parse(draft.exportRecord).id;
      try { if (data.sync_url) outbox.queue(draft.exportRecord); }
      catch {
        persist("浏览器未能写入同步队列。请复制记录备用。");
        return true;
      }
      persist(data.sync_url ? (outbox.get(draft.recordId)?.message || "待联网同步。") : "记录已生成，恢复网络后可提交判分。");
      return true;
    }
    button("生成待同步记录", () => {
      if (!saveRecord()) {
        feedback.textContent = "请先完成操作步骤并选择答案。";
        return;
      }
      renderExport();
    });
    if (data.sync_url) {
      button("立即重试同步", outbox.flush);
      if (draft.exportRecord || saveRecord()) {
        feedback.textContent = outbox.get(draft.recordId)?.message || feedback.textContent;
      }
    }
    const backup = add("div");
    function renderExport() {
      backup.replaceChildren();
      if (!draft.exportRecord) return;
      const label = add("label", "待同步记录", backup);
      const output = add("textarea", "", label);
      output.readOnly = true;
      output.rows = 5;
      output.value = draft.exportRecord;
      const copy = button("复制待同步记录", async () => {
        try {
          await navigator.clipboard.writeText(output.value);
          feedback.textContent = "已复制。联网后进入三维实训目录的「同步离线实训」。";
        } catch {
          output.select();
          feedback.textContent = "可手动复制选中的记录。";
        }
      });
      backup.append(copy);
    }
    renderExport();
  }

  selector.addEventListener("change", () => open());
  open(false);
}

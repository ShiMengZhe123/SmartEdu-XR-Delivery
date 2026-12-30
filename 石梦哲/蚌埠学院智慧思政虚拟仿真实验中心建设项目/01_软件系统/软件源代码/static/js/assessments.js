(() => {
  const questionForm = document.querySelector("[data-question-form]");
  if (questionForm) {
    const type = questionForm.querySelector("#id_question_type");
    const optionsRow = questionForm.querySelector("#id_options_text")?.closest(".form-row");
    const answerInput = questionForm.querySelector("#id_correct_answer_text");
    const updateQuestionFields = () => {
      const current = type?.value;
      const usesOptions = ["single_choice", "multiple_choice"].includes(current);
      if (optionsRow) optionsRow.hidden = !usesOptions;
      if (answerInput) {
        answerInput.placeholder =
          current === "true_false"
            ? "填写“正确”或“错误”"
            : current === "fill_blank"
              ? "多个可接受答案使用 | 分隔"
              : current === "short_answer"
                ? "填写参考要点，供教师批阅"
                : "例如：A 或 A,B";
      }
    };
    type?.addEventListener("change", updateQuestionFields);
    updateQuestionFields();
  }

  const answerForm = document.querySelector("#assessment-answer-form");
  if (!answerForm) return;

  const saveUrl = answerForm.dataset.saveUrl;
  const autosaveState = document.querySelector("[data-autosave-state]");
  const progress = document.querySelector("[data-answer-progress]");
  const navLinks = Array.from(document.querySelectorAll("[data-answer-nav]"));
  const questionBlocks = Array.from(document.querySelectorAll("[data-answer-question]"));
  const timers = new Map();
  let saveQueue = Promise.resolve();
  const dirtyBlocks = new Set();
  const failedBlocks = new Set();
  let submitted = false;
  let submitting = false;

  const questionHasAnswer = (block) => {
    return Array.from(block.querySelectorAll("[name^='item_']")).some((field) => {
      if (field.type === "checkbox" || field.type === "radio") return field.checked;
      return field.value.trim() !== "";
    });
  };

  const updateProgress = () => {
    let answered = 0;
    for (const block of questionBlocks) {
      const hasAnswer = questionHasAnswer(block);
      if (hasAnswer) answered += 1;
      document
        .querySelector(`[data-answer-nav="${block.dataset.itemId}"]`)
        ?.classList.toggle("is-answered", hasAnswer);
    }
    if (progress) progress.textContent = `${answered} / ${questionBlocks.length}`;
  };

  const wait = (milliseconds) =>
    new Promise((resolve) => window.setTimeout(resolve, milliseconds));

  const saveQuestion = async (block) => {
    if (submitted) return false;
    const formData = new FormData();
    const csrf = answerForm.querySelector("[name='csrfmiddlewaretoken']")?.value;
    formData.append("csrfmiddlewaretoken", csrf);
    formData.append("item_id", block.dataset.itemId);
    const fields = Array.from(block.querySelectorAll("[name^='item_']"));
    const values = fields.filter((field) => {
      if (field.type === "checkbox" || field.type === "radio") return field.checked;
      return true;
    });
    values.forEach((field) => formData.append("answer", field.value));
    if (autosaveState) autosaveState.textContent = "正在保存…";
    failedBlocks.delete(block.dataset.itemId);
    for (let attempt = 0; attempt < 3; attempt += 1) {
      try {
        const response = await fetch(saveUrl, {
          method: "POST",
          body: formData,
          credentials: "same-origin",
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        const result = await response.json();
        if (result.closed) {
          if (autosaveState) autosaveState.textContent = result.message;
          window.location.href = result.result_url;
          return false;
        }
        if (!response.ok || !result.ok) {
          throw new Error(result.message || "保存失败");
        }
        dirtyBlocks.delete(block.dataset.itemId);
        if (autosaveState) autosaveState.textContent = `已自动保存 ${result.saved_at}`;
        return true;
      } catch (error) {
        if (attempt < 2) {
          if (autosaveState) {
            autosaveState.textContent = `保存未完成，正在进行第 ${attempt + 2} 次尝试…`;
          }
          await wait(700 * (attempt + 1));
          continue;
        }
        failedBlocks.add(block.dataset.itemId);
        if (autosaveState) {
          autosaveState.textContent =
            error.message || "自动保存失败，提交前请确认网络连接";
        }
      }
    }
    return false;
  };

  const scheduleSave = (block) => {
    window.clearTimeout(timers.get(block.dataset.itemId));
    dirtyBlocks.add(block.dataset.itemId);
    timers.set(block.dataset.itemId, window.setTimeout(() => {
      saveQueue = saveQueue
        .then(() => saveQuestion(block))
        .catch(() => {});
    }, 600));
  };

  for (const block of questionBlocks) {
    block.querySelectorAll("input, textarea").forEach((field) => {
      field.addEventListener("input", () => updateProgress());
      field.addEventListener("change", () => {
        updateProgress();
        scheduleSave(block);
      });
    });
  }

  const timer = document.querySelector("[data-exam-timer]");
  let remaining = Number(timer?.dataset.remaining || 0);
  const timerValue = document.querySelector("[data-timer-value]");
  const renderTimer = () => {
    if (!timerValue) return;
    const safe = Math.max(0, remaining);
    const hours = Math.floor(safe / 3600);
    const minutes = Math.floor((safe % 3600) / 60);
    const seconds = safe % 60;
    timerValue.textContent = [hours, minutes, seconds]
      .map((value) => String(value).padStart(2, "0"))
      .join(":");
    timer?.classList.toggle("is-urgent", safe <= 300);
  };
  renderTimer();
  const countdown = window.setInterval(() => {
    remaining -= 1;
    renderTimer();
    if (remaining <= 0) {
      window.clearInterval(countdown);
      if (!submitted) {
        submitted = true;
        const autoField = document.createElement("input");
        autoField.type = "hidden";
        autoField.name = "auto";
        autoField.value = "1";
        answerForm.appendChild(autoField);
        answerForm.submit();
      }
    }
  }, 1000);

  answerForm.addEventListener("submit", async (event) => {
    if (submitted || submitting) {
      event.preventDefault();
      return;
    }
    event.preventDefault();
    const message = answerForm.dataset.submitConfirm;
    if (message && !window.confirm(message)) {
      return;
    }
    submitting = true;
    const button = answerForm.querySelector("button[type='submit']");
    if (button) {
      button.disabled = true;
      button.textContent = "正在保存答案…";
    }
    for (const timerId of timers.values()) window.clearTimeout(timerId);
    timers.clear();
    for (const block of questionBlocks) {
      if (dirtyBlocks.has(block.dataset.itemId)) {
        saveQueue = saveQueue.then(() => saveQuestion(block));
      }
    }
    await saveQueue;
    if (failedBlocks.size > 0) {
      submitting = false;
      if (button) {
        button.disabled = false;
        button.textContent = "确认提交";
      }
      window.alert("仍有答案未能保存，请检查网络后重试。系统不会丢弃已填写的答案。");
      return;
    }
    submitted = true;
    submitting = false;
    window.clearInterval(countdown);
    if (button) button.textContent = "正在提交…";
    answerForm.submit();
  });
  updateProgress();
})();

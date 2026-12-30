(() => {
  const form = document.querySelector(".category-form[data-slug-url]");
  if (!form) return;

  const nameInput = form.querySelector("#id_name");
  const slugInput = form.querySelector("[data-slug-input]");
  const feedback = form.querySelector("#slug-feedback");
  const excludeId = form.dataset.excludeId || "";
  let debounceTimer = null;
  let requestSequence = 0;

  function setFeedback(message, state) {
    feedback.textContent = message;
    feedback.dataset.state = state;
  }

  function validateName() {
    if (!nameInput.value.trim()) {
      nameInput.setAttribute("aria-invalid", "true");
    } else {
      nameInput.removeAttribute("aria-invalid");
    }
  }

  async function validateSlug() {
    const slug = slugInput.value.trim();
    const sequence = ++requestSequence;

    if (!slug) {
      slugInput.setAttribute("aria-invalid", "true");
      setFeedback("请输入栏目标识。", "error");
      return false;
    }
    if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) {
      slugInput.setAttribute("aria-invalid", "true");
      setFeedback("只能使用小写字母、数字和单连字符。", "error");
      return false;
    }

    const url = new URL(form.dataset.slugUrl, window.location.origin);
    url.searchParams.set("slug", slug);
    if (excludeId) url.searchParams.set("exclude", excludeId);

    try {
      const response = await fetch(url, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error("validation request failed");
      const result = await response.json();
      if (sequence !== requestSequence) return false;
      slugInput.setAttribute("aria-invalid", result.valid ? "false" : "true");
      setFeedback(result.message, result.valid ? "success" : "error");
      return result.valid;
    } catch {
      if (sequence !== requestSequence) return false;
      setFeedback("暂时无法校验栏目标识，保存时仍会进行服务端检查。", "neutral");
      return true;
    }
  }

  nameInput?.addEventListener("input", validateName);
  slugInput?.addEventListener("input", () => {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(validateSlug, 280);
  });
  slugInput?.addEventListener("blur", validateSlug);

  form.addEventListener("submit", (event) => {
    validateName();
    if (nameInput?.getAttribute("aria-invalid") === "true") {
      event.preventDefault();
      nameInput.focus();
      return;
    }
    if (slugInput && !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slugInput.value.trim())) {
      event.preventDefault();
      setFeedback("请先修正栏目标识。", "error");
      slugInput.focus();
    }
  });
})();

(() => {
  document.querySelectorAll(".course-validated-form").forEach((form) => {
    const fields = form.querySelectorAll("input, select, textarea");
    const validateField = (field) => {
      const valid = field.checkValidity();
      field.setAttribute("aria-invalid", valid ? "false" : "true");
    };

    fields.forEach((field) => {
      field.addEventListener("blur", () => validateField(field));
      field.addEventListener("input", () => {
        if (field.getAttribute("aria-invalid") === "true") {
          validateField(field);
        }
      });
    });

    form.addEventListener("submit", (event) => {
      fields.forEach(validateField);
      if (!form.checkValidity()) {
        event.preventDefault();
        const firstInvalid = form.querySelector('[aria-invalid="true"]');
        firstInvalid?.focus();
      }
    });
  });

  document.querySelectorAll("form[data-progress-upload]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const fileInput = form.querySelector('input[type="file"]');
      if (!fileInput?.files?.length || !window.XMLHttpRequest) return;

      event.preventDefault();
      const progress = form.querySelector(".upload-progress");
      const bar = progress?.querySelector("span");
      const label = progress?.querySelector("p");
      const submit = form.querySelector('button[type="submit"]');
      if (!progress || !bar || !label || !submit) return;

      progress.hidden = false;
      submit.disabled = true;
      submit.textContent = "正在上传…";

      const request = new XMLHttpRequest();
      request.open("POST", form.action);
      request.withCredentials = true;
      request.upload.addEventListener("progress", (progressEvent) => {
        if (!progressEvent.lengthComputable) return;
        const percent = Math.round((progressEvent.loaded / progressEvent.total) * 100);
        bar.style.width = `${percent}%`;
        label.textContent = `正在上传：${percent}%`;
      });
      request.addEventListener("load", () => {
        if (request.status >= 200 && request.status < 400) {
          bar.style.width = "100%";
          label.textContent = "上传完成，正在刷新页面…";
          window.location.reload();
          return;
        }
        progress.hidden = true;
        submit.disabled = false;
        submit.textContent = "上传教学资源";
        window.alert("上传未完成，请检查文件类型、大小或登录状态后重试。");
      });
      request.addEventListener("error", () => {
        progress.hidden = true;
        submit.disabled = false;
        submit.textContent = "上传教学资源";
        window.alert("网络连接中断，上传未完成。");
      });
      request.send(new FormData(form));
    });
  });
})();

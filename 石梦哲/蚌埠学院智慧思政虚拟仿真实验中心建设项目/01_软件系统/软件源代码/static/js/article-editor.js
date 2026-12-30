(() => {
  const form = document.getElementById("article-form");
  if (!form) return;
  const hidden = form.querySelector("#id_content_html");
  const surface = form.querySelector("[data-editor-surface]");
  const toolbar = form.querySelector(".article-editor-toolbar");
  if (!hidden || !surface || !toolbar) return;

  surface.innerHTML = hidden.value || "<p></p>";
  const sync = () => {
    hidden.value = surface.innerHTML;
  };
  surface.addEventListener("input", sync);
  surface.addEventListener("blur", sync);

  toolbar.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-command]");
    if (!button) return;
    surface.focus();
    const command = button.dataset.command;
    if (command === "createLink") {
      const href = window.prompt("请输入 http(s) 或 mailto 链接地址");
      if (!href) return;
      document.execCommand("createLink", false, href);
    } else {
      document.execCommand(command, false, button.dataset.value || null);
    }
    sync();
  });

  form.addEventListener("submit", (event) => {
    sync();
    if (!surface.textContent.trim()) {
      event.preventDefault();
      window.alert("正文内容不能为空。");
      surface.focus();
    }
  });
})();

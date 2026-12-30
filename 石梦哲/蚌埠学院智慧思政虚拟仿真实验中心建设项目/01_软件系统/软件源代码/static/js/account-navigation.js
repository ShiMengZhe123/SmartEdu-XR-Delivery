(() => {
  const button = document.querySelector("[data-account-nav-toggle]");
  const sidebar = document.getElementById("account-sidebar");
  if (!button || !sidebar) return;
  const label = button.querySelector("[data-account-nav-label]");

  const setOpen = (open) => {
    sidebar.classList.toggle("is-open", open);
    button.setAttribute("aria-expanded", String(open));
    if (label) {
      label.textContent = open ? "收起账户与功能菜单" : "展开账户与功能菜单";
    }
  };

  button.addEventListener("click", () => {
    setOpen(button.getAttribute("aria-expanded") !== "true");
  });

  sidebar.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => {
      if (window.matchMedia("(max-width: 700px)").matches) setOpen(false);
    });
  });
})();

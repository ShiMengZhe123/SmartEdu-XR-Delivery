const accounts = document.querySelector("[data-demo-accounts]");
if (accounts) {
  const form = document.querySelector(".account-form");
  const username = form.elements.namedItem("username");
  const password = form.elements.namedItem("password");
  for (const button of accounts.querySelectorAll("[data-demo-account]")) {
    button.addEventListener("click", () => {
      username.value = button.dataset.demoAccount;
      password.value = accounts.querySelector("[data-demo-password]").textContent.trim();
      form.querySelector('button[type="submit"]').focus();
    });
  }
}

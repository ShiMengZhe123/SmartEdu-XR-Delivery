const section = document.querySelector("[data-practice-evidence]");
for (const detail of section.querySelectorAll("[data-study-source]")) {
  const image = detail.querySelector("img");
  const enable = () => {
    if (!detail.open || (image && !image.naturalWidth)) return;
    for (const select of section.querySelectorAll("form[data-practice-step] select")) {
      select.querySelector(`option[value="${detail.dataset.studySource}"]`).disabled = false;
    }
  };
  detail.addEventListener("toggle", enable);
  image?.addEventListener("load", enable);
}

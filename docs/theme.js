(() => {
  const key = "scoreboard-theme";
  const system = matchMedia("(prefers-color-scheme: dark)");
  let choice;
  try { choice = localStorage.getItem(key); } catch {}

  function apply() {
    const dark = choice === "dark" || (choice !== "light" && system.matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    for (const button of document.querySelectorAll(".theme-switch")) {
      button.setAttribute("aria-pressed", String(dark));
    }
    window.dispatchEvent(new Event("themechange"));
  }

  apply();
  system.addEventListener("change", apply);
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) { choice = event.newValue; apply(); }
  });
  document.addEventListener("DOMContentLoaded", () => {
    for (const button of document.querySelectorAll(".theme-switch")) {
      button.onclick = () => {
        choice = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
        try { localStorage.setItem(key, choice); } catch {}
        apply();
      };
    }
    apply();
  });
})();

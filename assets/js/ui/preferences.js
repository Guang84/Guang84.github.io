import { getPref, setPref } from "../core/storage.js";

const SIZES = ["small", "medium", "large"];
const THEMES = ["system", "light", "dark"];

function applySize(root, size) {
  const safe = SIZES.includes(size) ? size : "medium";
  root.dataset.fontSize = safe;
  setPref("glab-font-size", safe);
  document.querySelectorAll("[data-font-step]").forEach((button) => {
    const step = Number(button.dataset.fontStep || 0);
    const index = SIZES.indexOf(safe);
    const disabled =
      (step < 0 && index === 0) || (step > 0 && index === SIZES.length - 1);
    button.disabled = disabled;
    button.setAttribute("aria-disabled", String(disabled));
  });
}

function systemTheme() {
  return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function effectiveTheme(root) {
  if (root.dataset.theme === "dark" || root.dataset.theme === "light")
    return root.dataset.theme;
  return systemTheme();
}

function storedTheme() {
  const value = getPref("glab-theme", "system");
  return THEMES.includes(value) ? value : "system";
}

function applyTheme(root, preference) {
  const safe = THEMES.includes(preference) ? preference : "system";
  if (safe === "system") root.removeAttribute("data-theme");
  else root.dataset.theme = safe;
  setPref("glab-theme", safe);
  return effectiveTheme(root);
}

function updateThemeColor() {
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta)
    meta.content = getComputedStyle(document.documentElement)
      .getPropertyValue("--bg")
      .trim();
}

function updateThemeButton(button, root, preference) {
  const effective = effectiveTheme(root);
  const next = preference === "system"
    ? (effective === "dark" ? "light" : "dark")
    : preference === "light" ? "dark" : "system";
  const labels = {
    system: "Use system theme",
    light: "Use light theme",
    dark: "Use dark theme",
  };
  button.setAttribute("aria-label", labels[next]);
  button.setAttribute("title", labels[next]);
  button.setAttribute("aria-pressed", String(effective === "dark"));
  button.dataset.themePreference = preference;
  const icon = button.querySelector("[data-theme-icon]");
  if (icon) icon.textContent = effective === "dark" ? "☀" : "☾";
  updateThemeColor();
}

export function initPreferences() {
  const root = document.documentElement;
  // Keep GLab's forest accent palette while allowing surfaces and text to follow
  // the system preference unless the visitor has chosen a persistent override.
  root.dataset.palette = "forest";
  setPref("glab-palette", "forest");

  const storedSize = getPref("glab-font-size", "medium");
  applySize(root, storedSize);

  document.querySelectorAll("[data-font-step]").forEach((button) => {
    button.addEventListener("click", () => {
      const step = Number(button.dataset.fontStep || 0);
      const current = SIZES.includes(root.dataset.fontSize)
        ? root.dataset.fontSize
        : "medium";
      const index = SIZES.indexOf(current);
      const next = SIZES[Math.min(SIZES.length - 1, Math.max(0, index + step))];
      applySize(root, next);
    });
  });

  const themeButton = document.querySelector("[data-theme-toggle]");
  const media = matchMedia("(prefers-color-scheme: dark)");
  let preference = storedTheme();
  applyTheme(root, preference);

  if (themeButton) {
    updateThemeButton(themeButton, root, preference);
    themeButton.addEventListener("click", () => {
      // Cycle System -> explicit opposite -> other explicit theme -> System.
      const next = preference === "system"
        ? (effectiveTheme(root) === "dark" ? "light" : "dark")
        : preference === "light" ? "dark" : "system";
      preference = next;
      applyTheme(root, preference);
      updateThemeButton(themeButton, root, preference);
    });
  }

  const handleSystemChange = () => {
    if (preference !== "system") return;
    root.removeAttribute("data-theme");
    if (themeButton) updateThemeButton(themeButton, root, preference);
    else updateThemeColor();
  };
  if (typeof media.addEventListener === "function")
    media.addEventListener("change", handleSystemChange);
  else
    media.addListener?.(handleSystemChange);
}

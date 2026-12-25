import { el } from "../core/dom.js";
import { getPref } from "../core/storage.js";
import { safeUrl } from "./content.js";

const isExternal = (url) => /^https?:\/\//.test(url);

const MATRIX_RAIN_WINDOW_MS = 7000;
const MATRIX_STREAM_START_SPREAD_MS = 650;
const MATRIX_GLYPHS = Array.from(
  "アイウエオカキクケコサシスセソタチツテトナニヌネノ0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ<>+-*/=%",
);

function renderMatrixRain(card) {
  if (!card) return;

  const rain = el("div", {
    className: "home-matrix-rain",
    "aria-hidden": "true",
  });
  rain.style.setProperty("--matrix-window", `${MATRIX_RAIN_WINDOW_MS}ms`);
  const width = card.getBoundingClientRect().width || window.innerWidth || 360;
  const streamCount = Math.max(18, Math.min(40, Math.ceil(width / 26)));
  const streams = Array.from({ length: streamCount }, (_, index) => {
    const stream = el("span", { className: "home-matrix-stream" });
    const glyphCount = 13 + Math.floor(Math.random() * 6);
    const glyphs = Array.from({ length: glyphCount }, () =>
      el("span", {
        className: "home-matrix-glyph",
        text: MATRIX_GLYPHS[Math.floor(Math.random() * MATRIX_GLYPHS.length)],
      }),
    );

    stream.replaceChildren(...glyphs);
    const streamDurationSeconds = Number((1.85 + Math.random() * 1.05).toFixed(2));
    const streamDelayMs = Math.round(
      Math.random() * MATRIX_STREAM_START_SPREAD_MS,
    );
    stream.style.setProperty(
      "--matrix-x",
      `${((index + 0.5) / streamCount) * 100}%`,
    );
    stream.style.setProperty(
      "--matrix-duration",
      `${streamDurationSeconds.toFixed(2)}s`,
    );
    stream.style.setProperty(
      "--matrix-delay",
      `${streamDelayMs}ms`,
    );
    stream.style.setProperty(
      "--matrix-opacity",
      (0.48 + Math.random() * 0.2).toFixed(2),
    );
    stream.style.setProperty(
      "--matrix-size",
      `${(0.78 + Math.random() * 0.22).toFixed(2)}rem`,
    );
    return stream;
  });

  rain.replaceChildren(...streams);
  card.querySelector(".home-matrix-rain")?.remove();
  card.prepend(rain);
}

function renderImportantLinks(links = []) {
  const root = document.querySelector("[data-site-important-links]");
  if (!root || !Array.isArray(links)) return;
  const cards = links
    .map((link) => {
      const href = safeUrl(link?.url);
      if (!href || !link?.label) return null;
      return el(
        "a",
        {
          className: "important-link-card",
          href,
          ...(isExternal(href)
            ? { target: "_blank", rel: "noopener noreferrer" }
            : {}),
        },
        [
          el("span", { className: "link-kind", text: link.kind || "Link" }),
          el("strong", { text: link.label }),
          link.description ? el("p", { text: link.description }) : null,
          el("span", {
            className: "link-arrow",
            "aria-hidden": "true",
            text: isExternal(href) ? " ↗" : " →",
          }),
        ],
      );
    })
    .filter(Boolean);
  if (cards.length) root.replaceChildren(...cards);
}

function renderProfile(profile = {}) {
  const heading = document.querySelector("[data-site-greeting]");
  if (heading && profile.greeting) {
    const greeting = String(profile.greeting);
    heading.setAttribute("aria-label", greeting);
    heading.dataset.typingComplete = "false";
    heading.classList.remove("is-typing", "is-typed");
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      heading.textContent = greeting;
      heading.dataset.typingComplete = "true";
    } else {
      heading.textContent = "";
      heading.classList.add("is-typing");
      let position = 0;
      const typeNext = () => {
        position += 1;
        heading.textContent = greeting.slice(0, position);
        if (position < greeting.length) {
          window.setTimeout(typeNext, 142);
        } else {
          heading.classList.remove("is-typing");
          heading.classList.add("is-typed");
          heading.dataset.typingComplete = "true";
        }
      };
      window.setTimeout(typeNext, 220);
    }
  }

  const roles = document.querySelector("[data-site-roles]");
  if (roles && Array.isArray(profile.roles)) {
    const wordStartDelays = [1000, 2850, 5150];
    const letterStagger = 110;
    roles.replaceChildren(
      ...profile.roles
        .flatMap((role, index) => {
          const word = el("span", {
            className: "home-role-word",
            role: "group",
            "aria-label": String(role),
            "data-role-order": String(index + 1),
          });
          const wordStart = wordStartDelays[index] ?? 1000 + index * 1800;
          const letters = Array.from(String(role), (character, characterIndex) => {
            const letter = el("span", {
              className: "home-role-letter",
              "aria-hidden": "true",
              text: character,
            });
            letter.style.setProperty(
              "--drop-delay",
              `${wordStart + characterIndex * letterStagger}ms`,
            );
            return letter;
          });
          word.replaceChildren(...letters);
          return [
            index
              ? el("i", {
                  className: "home-role-separator",
                  "aria-hidden": "true",
                  "data-role-order": String(index),
                  text: "•",
                })
              : null,
            word,
          ];
        })
        .filter(Boolean),
    );

    const card = roles.closest(".home-identity-card");
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      card?.querySelector(".home-matrix-rain")?.remove();
    } else {
      renderMatrixRain(card);
    }
  }

  const intro = document.querySelector("[data-site-intro]");
  if (intro && Array.isArray(profile.intro)) {
    const paragraphs = profile.intro
      .filter(Boolean)
      .map((text) => el("p", { text }));
    if (paragraphs.length) intro.replaceChildren(...paragraphs);
  }

  const workLine = document.querySelector("[data-site-work-line]");
  if (workLine && profile.workLine) workLine.textContent = profile.workLine;


}

export async function initSiteConfig() {
  const response = await fetch("/data/config/site.json", {
    cache: "no-cache",
    credentials: "same-origin",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) return;
  const site = await response.json();
  const palette = site.appearance?.palette;
  if (
    ["cobalt", "forest", "terracotta", "sage", "ocean", "orchid", "ember"].includes(palette) &&
    !getPref("glab-palette", "")
  ) {
    document.documentElement.dataset.palette = palette;
    document.dispatchEvent(new CustomEvent("glab:appearance-updated"));
  }
  renderImportantLinks(site.importantLinks);
  renderProfile(site.profile);
}

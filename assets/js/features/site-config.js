import { el } from "../core/dom.js";
import { getPref } from "../core/storage.js";
import { safeUrl } from "./content.js";

const isExternal = (url) => /^https?:\/\//.test(url);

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
    let phraseLetterIndex = 0;
    roles.replaceChildren(
      ...profile.roles
        .flatMap((role, index) => {
          const word = el("span", {
            className: "home-role-word",
            role: "group",
            "aria-label": String(role),
            "data-role-order": String(index + 1),
          });
          const letters = Array.from(String(role), (character) => {
            const letterIndex = phraseLetterIndex++;
            const letter = el("span", {
              className: "home-role-letter",
              "aria-hidden": "true",
              text: character,
            });
            letter.style.setProperty(
              "--drop-delay",
              `${900 + letterIndex * 46 + index * 180}ms`,
            );
            letter.style.setProperty(
              "--wave-delay",
              `${3800 + letterIndex * 48}ms`,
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

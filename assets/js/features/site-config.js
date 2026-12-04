import { el } from "../core/dom.js";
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
  if (heading && profile.greeting) heading.textContent = profile.greeting;

  const roles = document.querySelector("[data-site-roles]");
  if (roles && Array.isArray(profile.roles)) {
    roles.replaceChildren(
      ...profile.roles
        .flatMap((role, index) => [
          index ? el("i", { "aria-hidden": "true", text: "•" }) : null,
          el("span", { text: role }),
        ])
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
  const needsConfig = document.querySelector(
    "[data-site-important-links], [data-site-greeting]",
  );
  if (!needsConfig) return;
  const response = await fetch("/data/config/site.json", {
    cache: "no-cache",
    credentials: "same-origin",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) return;
  const site = await response.json();
  renderImportantLinks(site.importantLinks);
  renderProfile(site.profile);
}

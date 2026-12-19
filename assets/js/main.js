// Keep the small copyright year current without requiring server-side rendering.
document.querySelectorAll("[data-current-year]").forEach((node) => {
  node.textContent = String(new Date().getFullYear());
});

import { initViewport } from "./core/viewport.js";

// Shared user-interface modules
import { initHeader } from "./ui/header.js";
import { initMenu } from "./ui/menu.js";
import { initPreferences } from "./ui/preferences.js";
import { initReading } from "./ui/reading.js";
import { initReveal } from "./ui/reveal.js";
import { initPageMap } from "./ui/page-map.js";

// Application feature modules
import { initSearch } from "./features/search.js";
import { initSiteConfig } from "./features/site-config.js";
import { initPWA } from "./features/pwa.js";
import { initShare } from "./features/share.js";
import { initCodeCopy } from "./features/code-copy.js";
import { initContent } from "./features/content.js";
import { initSupportCopy } from "./features/support-copy.js";
import { initEnquiryForm } from "./features/enquiry-form.js";
import { initPageLoader } from "./features/page-loader.js";


const FEATURES = [
  ["viewport", initViewport],
  ["header", initHeader],
  ["menu", initMenu],
  ["preferences", initPreferences],
  ["reading", initReading],
  ["reveal", initReveal],
  ["search", initSearch],
  ["site-config", initSiteConfig],
  ["pwa", initPWA],
  ["share", initShare],
  ["code-copy", initCodeCopy],
  ["support-copy", initSupportCopy],
  ["enquiry-form", initEnquiryForm],
  ["page-map", initPageMap],
];

async function boot() {
  document.documentElement.classList.add("js");
  const loaderState = initPageLoader();
  const contentReady = initContent()
    .catch((error) => console.warn("GLab content feature failed", error))
    .finally(() => loaderState.contentReady());
  for (const [name, initializer] of FEATURES) {
    try {
      if (["reading", "reveal", "share", "code-copy"].includes(name)) {
        contentReady
          .then(initializer)
          .catch((error) => console.warn(`GLab ${name} feature failed`, error));
        continue;
      }
      const result = initializer();
      if (result instanceof Promise)
        result.catch((error) =>
          console.warn(`GLab ${name} feature failed`, error),
        );
    } catch (error) {
      console.warn(`GLab ${name} feature failed`, error);
    }
  }
}

document.readyState === "loading"
  ? document.addEventListener("DOMContentLoaded", boot, { once: true })
  : boot();

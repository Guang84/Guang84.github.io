import { el } from "../core/dom.js";

const PROJECTS_ENDPOINT = "/data/projects/index.json";

export const safeUrl = (value) => {
  if (typeof value !== "string" || value.includes("\\") || /\s/.test(value)) return "";
  if (value.startsWith("/") && !value.startsWith("//")) return value;
  if (value.startsWith("#")) return value;
  try {
    const url = new URL(value);
    return /^https?:$/.test(url.protocol) && url.hostname ? value : "";
  } catch {
    return "";
  }
};

export const detailUrl = (type, id) =>
  type === "projects" ? "/projects/" + id + "/" : "";

async function loadProjects() {
  const response = await fetch(PROJECTS_ENDPOINT, {
    cache: "no-cache",
    credentials: "same-origin",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw new Error("Unable to load project catalogue: HTTP " + response.status);
  const catalog = await response.json();
  if (!Array.isArray(catalog.items)) throw new Error("Invalid project catalogue");
  return catalog.items.filter((item) => item && item.publicationStatus === "published");
}

function tags(items = []) {
  return items.length
    ? el("ul", { className: "tag-list" }, items.map((tag) => el("li", { text: tag })))
    : null;
}

function projectCard(project, index) {
  const query = [
    project.id,
    project.title,
    project.summary,
    project.category,
    ...(project.tags || []),
  ].join(" ").toLowerCase();

  return el("article", {
    className: "project-card",
    dataset: {
      projectCard: "",
      category: project.category || "Other",
      search: query,
    },
  }, [
    el("div", { className: "project-card-head" }, [
      el("span", { className: "project-number", text: String(index + 1).padStart(2, "0") }),
      el("span", { className: "project-status", text: project.status || "" }),
    ]),
    el("div", { className: "project-copy" }, [
      el("p", { className: "eyebrow", text: (project.category || "Project") + " · " + (project.year || "") }),
      el("h2", { text: project.title }),
      el("p", { text: project.summary || "" }),
      tags(project.tags || []),
      el("a", { href: detailUrl("projects", project.id), text: "Explore project →" }),
    ]),
  ]);
}

function initFilters(root) {
  const search = document.querySelector("[data-collection-search]");
  const filters = document.querySelector("[data-project-filters]");
  if (!filters && !search) return;

  const cards = [...root.querySelectorAll("[data-project-card]")];
  const categories = ["All", ...new Set(cards.map((card) => card.dataset.category).filter(Boolean))];
  let category = "All";

  if (filters) {
    const existing = [...filters.querySelectorAll("button[data-filter-category]")];
    const matches = existing.length === categories.length &&
      existing.every((button, index) => button.dataset.filterCategory === categories[index]);
    if (!matches) {
      filters.replaceChildren(...categories.map((name) => el("button", {
        type: "button",
        className: "filter-button" + (name === "All" ? " active" : ""),
        dataset: { filterCategory: name },
        text: name,
        "aria-pressed": String(name === "All"),
      })));
    }

    [...filters.querySelectorAll("button[data-filter-category]")].forEach((button) => {
      const name = button.dataset.filterCategory;
      button.classList.toggle("active", name === "All");
      button.setAttribute("aria-pressed", String(name === "All"));
      button.addEventListener("click", () => {
        category = name;
        [...filters.children].forEach((item) => {
          const active = item === button;
          item.classList.toggle("active", active);
          item.setAttribute("aria-pressed", String(active));
        });
        update();
      });
    });
  }

  let status = root.parentElement && root.parentElement.querySelector(":scope > .search-hint[data-project-filter-status]");
  if (!status) {
    status = el("p", {
      className: "search-hint",
      role: "status",
      dataset: { projectFilterStatus: "" },
    });
    root.after(status);
  }

  function update() {
    const query = search ? search.value.trim().toLowerCase() : "";
    cards.forEach((card) => {
      card.hidden =
        (category !== "All" && card.dataset.category !== category) ||
        (!!query && !card.dataset.search.includes(query));
    });
    const count = cards.filter((card) => !card.hidden).length;
    status.textContent = count
      ? count + " of " + cards.length + " projects"
      : "No matching projects. Try another search or category.";
  }

  if (search) search.addEventListener("input", update);
  update();
}

export async function initContent() {
  const root = document.querySelector('[data-content-root][data-collection="projects"]');
  if (root) {
    const legacyId = new URLSearchParams(location.search).get("id");
    if (legacyId && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(legacyId)) {
      location.replace(detailUrl("projects", legacyId));
      return;
    }
  }
  if (root && root.dataset.filtersInitialized !== "true") {
    initFilters(root);
    root.dataset.filtersInitialized = "true";
  }

  const previews = [...document.querySelectorAll('[data-preview="projects"]')];
  if (!previews.length) return;

  try {
    const projects = await loadProjects();
    const selected = [
      ...projects.filter((item) => item.featured),
      ...projects.filter((item) => !item.featured),
    ].slice(0, 4);
    previews.forEach((node) =>
      node.replaceChildren(...selected.map((item, index) => projectCard(item, index))),
    );
  } catch (error) {
    previews.forEach((node) => node.replaceChildren(
      el("p", { className: "empty-state", text: "Project information is temporarily unavailable." }),
    ));
    console.warn("GLab project catalogue could not be loaded", error);
  }
}

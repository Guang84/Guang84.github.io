#!/usr/bin/env python3
"""Project-only tools for creating, validating, and previewing the GLab website."""
from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
IMAGE_EXTENSIONS = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".svg", ".webp"}


def prompt_required(label: str) -> str:
    while True:
        value = input(label).strip()
        if value:
            return value
        print("Please enter a value.")


def prompt_default(label: str, default: str) -> str:
    value = input(f"{label} [{default}]: ").strip()
    return value or default


def prompt_slug() -> str:
    while True:
        value = prompt_required("Project folder / URL slug (lowercase letters, numbers, hyphens): ")
        if SLUG_RE.fullmatch(value):
            return value
        print("Use a lowercase slug such as 'network-monitor'.")


def prompt_repository_url() -> str:
    while True:
        value = input("Public source repository URL (optional; press Enter to skip): ").strip()
        if not value:
            return ""
        parsed = urlsplit(value)
        if parsed.scheme in {"http", "https"} and parsed.netloc:
            return value
        print("Enter a complete http(s) URL, or leave it blank.")


def create_project_draft() -> None:
    slug = prompt_slug()
    target = ROOT / "projects" / slug / "index.html"
    if target.exists():
        print(f"Project already exists: {target.relative_to(ROOT)}")
        return

    title = prompt_required("Project title: ")
    summary = prompt_required("Short public project summary: ")
    category = prompt_default("Project category", "Technology")
    status = prompt_default("Project status", "In development")
    pillar = prompt_default("Primary pillar (Nature, Technology, Innovation)", "Technology")
    while pillar not in {"Nature", "Technology", "Innovation"}:
        print("Choose Nature, Technology, or Innovation.")
        pillar = prompt_default("Primary pillar", "Technology")
    tags = prompt_default("Comma-separated tags", "Technology, Engineering")
    repository = prompt_repository_url()
    today = date.today().isoformat()
    year = str(date.today().year)

    metadata = [
        ("publication-status", "draft"),
        ("title", title),
        ("summary", summary),
        ("category", category),
        ("pillar", pillar),
        ("year", year),
        ("status", status),
        ("updated", today),
        ("tags", tags),
        ("featured", "false"),
        ("repository", repository),
        ("demo", ""),
    ]
    meta_html = "\n".join(
        f'<meta name="glab:project-{key}" content="{html.escape(value, quote=True)}">'
        for key, value in metadata
    )
    escaped_title = html.escape(title, quote=True)
    escaped_summary = html.escape(summary, quote=True)
    canonical = f"https://guang84.github.io/projects/{slug}/"
    template_dir = ROOT / "data" / "templates"
    header = (template_dir / "site-header.html").read_text(encoding="utf-8").strip()
    menu = (template_dir / "site-menu.html").read_text(encoding="utf-8").strip()
    if menu.count("{{MENU_GROUPS}}") != 1:
        raise ValueError("Shared menu template must contain one menu-group marker")
    menu = menu.replace("{{MENU_GROUPS}}", "")
    footer = (template_dir / "site-footer.html").read_text(encoding="utf-8").strip()
    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="description" content="{escaped_summary}">
  <meta name="author" content="GLab Ent.">
  <meta name="color-scheme" content="light dark">
  <meta name="theme-color" content="#0d1c15">
  <title>{escaped_title} — GLab Enterprise</title>
  <link rel="canonical" href="{canonical}">
  <link rel="manifest" href="/manifest.webmanifest">
  <link rel="icon" href="/assets/brand/glab-mark-48.png" type="image/png">
  <link rel="stylesheet" href="/assets/css/main.css">
  {meta_html}
</head>
<body id="top">
  <a class="skip-link" href="#main">Skip to content</a>
  {header}
  {menu}
  <dialog class="search-dialog" id="search-dialog" data-search-dialog aria-labelledby="search-title">
    <div class="search-shell">
      <div class="search-head">
        <label><span class="sr-only" id="search-title">Search GLab</span>
          <input type="search" data-global-search autocomplete="off" placeholder="Search GLab projects and enterprise information…">
        </label>
        <button class="search-close" data-search-close type="button" aria-label="Close search">×</button>
      </div>
      <p class="search-hint">Type to search · Enter opens the first result · Esc closes</p>
      <div class="search-results" data-search-results aria-live="polite"></div>
    </div>
  </dialog>
  <div class="sr-only" data-live-region aria-live="polite"></div>
  <nav class="breadcrumbs" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li><li><a href="/projects/">Projects</a></li><li aria-current="page">{escaped_title}</li></ol></nav>
  <main class="content-page" id="main">
    <header class="content-hero">
      <p class="eyebrow">Project draft · {html.escape(pillar)}</p>
      <h1>{escaped_title}</h1>
      <p class="lead">{escaped_summary}</p>
    </header>
    <section class="detail-section">
      <h2>Project overview</h2>
      <p>Replace this draft text with verified project information, the actual development status, known limitations, and links to the public source or live product where appropriate.</p>
      <p>This page remains unpublished until its publication status is deliberately changed to <code>published</code>.</p>
    </section>
  </main>
  {footer}
  <script type="module" src="/assets/js/main.js"></script>
</body>
</html>
"""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    print(f"Created project draft: {target.relative_to(ROOT)}")
    print("Complete the project record and verify its claims before publishing.")
    if input("Add public-safe files to this project now? [y/N]: ").strip().lower() in {"y", "yes"}:
        add_project_files(slug)


def project_exists(slug: str) -> bool:
    if not SLUG_RE.fullmatch(slug):
        print("Use a valid lowercase project slug.")
        return False
    page = ROOT / "projects" / slug / "index.html"
    if not page.is_file():
        print(f"No project page found at {page.relative_to(ROOT)}.")
        return False
    return True


def add_project_files(slug: str | None = None) -> None:
    slug = slug or prompt_slug()
    if not project_exists(slug):
        return
    destination = ROOT / "assets" / "projects" / slug
    destination.mkdir(parents=True, exist_ok=True)
    print("Only add files you have permission to publish; check for private information.")
    print("Enter source file paths one at a time. Relative paths are based at the repository root.")
    added = 0
    while True:
        raw_path = input("Source file path (blank to finish): ").strip()
        if not raw_path:
            break
        source = Path(raw_path).expanduser()
        if not source.is_absolute():
            source = ROOT / source
        try:
            source = source.resolve(strict=True)
        except OSError as error:
            print(f"Cannot read {raw_path!r}: {error}")
            continue
        if not source.is_file():
            print(f"Not a regular file: {raw_path}")
            continue
        target = destination / source.name
        if target.exists():
            print(f"File already exists; not overwriting it: {target.relative_to(ROOT)}")
            continue
        try:
            shutil.copy2(source, target)
        except OSError as error:
            print(f"Could not copy {source}: {error}")
            continue

        asset_url = "/" + quote(target.relative_to(ROOT).as_posix(), safe="/-._~")
        if target.suffix.lower() in IMAGE_EXTENSIONS:
            alt = prompt_required("Describe this image for its alt text: ")
            width = prompt_default("Image width in pixels", "1200")
            height = prompt_default("Image height in pixels", "800")
            if not (width.isdigit() and height.isdigit()):
                print("Dimensions must be whole numbers; using 1200 x 800 in the snippet.")
                width, height = "1200", "800"
            snippet = (
                f'<figure class="content-figure">\n'
                f'  <img src="{html.escape(asset_url, quote=True)}" alt="{html.escape(alt, quote=True)}" '
                f'width="{width}" height="{height}" loading="lazy" decoding="async">\n'
                f'  <figcaption>{html.escape(alt)}</figcaption>\n'
                "</figure>"
            )
        else:
            snippet = f'<a href="{html.escape(asset_url, quote=True)}">{html.escape(source.stem)}</a>'
        print(f"Copied to {target.relative_to(ROOT)}")
        print("Add this snippet where the file belongs:\n" + snippet)
        added += 1
    print(f"Added {added} file(s).")


def list_projects() -> None:
    pages = sorted((ROOT / "projects").glob("*/index.html"))
    if not pages:
        print("No project pages found.")
        return
    print("\nProjects:")
    from html.parser import HTMLParser

    class MetadataParser(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.meta = {}

        def handle_starttag(self, tag, attrs):
            if tag == "meta":
                values = dict(attrs)
                if values.get("name", "").startswith("glab:project-"):
                    self.meta[values["name"]] = values.get("content", "")

    for page in pages:
        parser = MetadataParser()
        parser.feed(page.read_text(encoding="utf-8"))
        slug = page.parent.name
        title = parser.meta.get("glab:project-title", slug)
        status = parser.meta.get("glab:project-publication-status", "published")
        print(f"  [{status}] {slug} — {title}")


def run_script(label: str, script_name: str) -> int:
    script = ROOT / "scripts" / script_name
    if not script.is_file():
        print(f"Missing check script: {script_name}")
        return 2
    print(f"\n{label}…")
    result = subprocess.run([sys.executable, str(script)], cwd=ROOT, check=False)
    print(f"{label} {'completed' if result.returncode == 0 else 'failed'} (exit {result.returncode}).")
    return result.returncode


def run_full_check() -> None:
    checks = [
        ("Build and stage", "stage_site.py"),
        ("Release validation", "release_check.py"),
        ("HTML, links, fragments and asset audit", "site_audit.py"),
        ("CSS architecture audit", "css_audit.py"),
        ("PWA and performance budget audit", "performance_budget_audit.py"),
        ("Browser smoke tests", "browser_smoke.py"),
        ("Responsive UI audit", "ui_quality_audit.py"),
        ("Accessibility and production-font audit", "accessibility_font_audit.py"),
    ]
    for label, script in checks:
        if run_script(label, script) != 0:
            print("Full check stopped after the first failing stage.")
            return


def preview_site() -> None:
    site = ROOT / "_site"
    if not site.is_dir():
        print("No staged site. Run the full check or stage_site.py first.")
        return
    print("Previewing http://localhost:8000/ — press Ctrl+C to return to the menu.")
    try:
        subprocess.run(
            [sys.executable, "-m", "http.server", "8000", "--directory", str(site)],
            cwd=ROOT,
            check=False,
        )
    except KeyboardInterrupt:
        print("\nPreview stopped.")


def show_menu() -> None:
    print(
        "\nGLab site manager\n"
        "  1. Full site check\n"
        "  2. Release validation\n"
        "  3. Build and stage the site\n"
        "  4. Browser smoke tests\n"
        "  5. Create a project draft\n"
        "  6. Add files to an existing project\n"
        "  7. List projects\n"
        "  8. Preview the staged site\n"
        "  0. Exit"
    )


def main() -> int:
    actions = {
        "1": run_full_check,
        "2": lambda: run_script("Release validation", "release_check.py"),
        "3": lambda: run_script("Build and stage", "stage_site.py"),
        "4": lambda: run_script("Browser smoke tests", "browser_smoke.py"),
        "5": create_project_draft,
        "7": list_projects,
        "8": preview_site,
    }
    while True:
        show_menu()
        choice = input("Choose an option: ").strip()
        if choice == "0":
            print("Goodbye.")
            return 0
        if choice == "6":
            add_project_files()
        elif choice in actions:
            actions[choice]()
        else:
            print("Choose one of the listed menu options.")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (EOFError, KeyboardInterrupt):
        print("\nSite manager closed.")
        raise SystemExit(0)

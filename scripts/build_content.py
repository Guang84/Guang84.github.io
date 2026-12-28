#!/usr/bin/env python3
"""Build GLab project catalogues and deployment artifacts from canonical full-page HTML."""
from __future__ import annotations
import argparse, hashlib, json, re, shutil
from datetime import datetime, timezone
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def configured_site_url() -> str:
    """Read the canonical host from the single editable site configuration."""
    fallback = "https://guang84.github.io"
    try:
        config = json.loads((ROOT / "data/config/site.json").read_text(encoding="utf-8"))
        value = str(config.get("url", "")).strip().rstrip("/")
        parsed = urlsplit(value)
        if parsed.scheme == "https" and parsed.netloc and parsed.path == "" and not parsed.query and not parsed.fragment:
            return value
    except (OSError, ValueError, TypeError):
        pass
    return fallback


SITE_URL = configured_site_url()
PILLARS = {"Nature", "Technology", "Innovation"}
PILLAR_PAGES = [("nature", "Nature"), ("technology", "Technology"), ("innovation", "Innovation")]
STATIC_PAGES = [
    ("", "index.html"), ("nature/", "nature/index.html"), ("technology/", "technology/index.html"),
    ("innovation/", "innovation/index.html"), ("business/", "business/index.html"),
    ("projects/", "projects/index.html"),
    ("about.html", "about.html"), ("services.html", "services.html"), ("contact.html", "contact.html"), ("privacy.html", "privacy.html"),
    ("terms.html", "terms.html"), ("personal/anniversary/", "personal/anniversary/index.html"),
]
PUBLIC_SKIP_DIRS = {".git", ".github", ".agents", ".codex", "docs", "scripts", "_site", "__pycache__", "content", "node_modules", ".venv", "venv", ".pytest_cache", ".mypy_cache"}
PUBLIC_SKIP_FILES = {".gitignore", ".env", ".npmrc", ".pypirc", ".netrc", "credentials", "credentials.json", "secrets.json", "id_rsa", "id_ed25519", "pending.txt", "README.md", "requirements.txt", "LICENSE.txt", "CHANGELOG-QUALITY-UPDATE.md"}
PUBLIC_SKIP_SUFFIXES = {".pem", ".p12", ".pfx", ".key", ".keytab", ".jks", ".sqlite", ".sqlite3", ".db", ".log", ".bak", ".backup", ".swp"}
PRECACHE_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg"}
PRECACHE_IMAGE_MAX_BYTES = 100 * 1024
HYMNAL_DATA_PREFIX = "/data/Products/Rongmei Hymnal/"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

class MetaParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.canonical = ""
        self.h1 = 0
        self.main = 0
        self.body = 0
        self.title_text = False
        self.title = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name"):
            self.meta[attrs["name"].lower()] = attrs.get("content", "").strip()
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href", "").strip()
        if tag == "h1": self.h1 += 1
        if tag == "main": self.main += 1
        if tag == "body": self.body += 1
        if tag == "title": self.title_text = True
    def handle_endtag(self, tag):
        if tag == "title": self.title_text = False
    def handle_data(self, data):
        if self.title_text: self.title.append(data)

def page_info(path: Path) -> MetaParser:
    parser = MetaParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser

def meta_item(path: Path) -> dict | None:
    """Read and validate one published project page."""
    info = page_info(path)
    meta = info.meta
    prefix = "glab:project-"
    if "noindex" in meta.get("robots", "").lower():
        return None
    if meta.get(prefix + "publication-status", "published").lower() != "published":
        return None
    slug = path.parent.name
    if not SLUG_RE.fullmatch(slug):
        raise ValueError(f"Invalid project slug: {slug}")
    title = meta.get(prefix + "title", "").strip()
    summary = meta.get(prefix + "summary", "").strip()
    if not title or not summary:
        raise ValueError(f"{path.relative_to(ROOT)} needs project title and summary metadata")
    expected = f"{SITE_URL}/projects/{slug}/"
    if info.canonical != expected:
        raise ValueError(f"{path.relative_to(ROOT)} canonical must be {expected}")
    if info.h1 != 1 or info.main != 1 or info.body != 1:
        raise ValueError(f"{path.relative_to(ROOT)} must have one h1, one main, and one body")
    source = path.read_text(encoding="utf-8")
    if re.search(r"\{\{[A-Z][A-Z0-9_ -]*\}\}", source):
        raise ValueError(f"Published page {path.relative_to(ROOT)} contains template placeholders")
    pillar = meta.get(prefix + "pillar", "").strip()
    if pillar not in PILLARS:
        raise ValueError(f"{path.relative_to(ROOT)} needs a valid project pillar")
    related = list(dict.fromkeys(x.strip() for x in meta.get(prefix + "related-pillars", "").split(",") if x.strip()))
    if any(value not in PILLARS for value in related):
        raise ValueError(f"{path.relative_to(ROOT)} contains an invalid related pillar")
    related = [value for value in related if value != pillar]
    year = meta.get(prefix + "year", "")
    if not year.isdigit():
        raise ValueError(f"{path.relative_to(ROOT)} needs numeric glab:project-year")
    category = meta.get(prefix + "category", "").strip()
    status = meta.get(prefix + "status", "").strip()
    if not category or not status:
        raise ValueError(f"{path.relative_to(ROOT)} needs project category and status metadata")
    tags = [x.strip() for x in meta.get(prefix + "tags", "General").split(",") if x.strip()]
    featured = meta.get(prefix + "featured", "false").lower() == "true"
    updated = meta.get(prefix + "updated", "") or f"{year}-01-01"
    return {
        "id": slug,
        "title": title,
        "category": category,
        "year": int(year),
        "status": status,
        "summary": summary,
        "updated": updated,
        "tags": tags,
        "repository": {"url": meta.get(prefix + "repository", "")},
        "demoUrl": meta.get(prefix + "demo", ""),
        "featured": featured,
        "publicationStatus": "published",
        "pillar": pillar,
        "relatedPillars": related,
    }

def load_records(kind: str = "projects") -> list[dict]:
    """Load the only public catalogue: project portfolio records."""
    if kind != "projects":
        raise ValueError("Only project records are supported by the public catalogue.")
    rows = []
    for path in sorted((ROOT / "projects").glob("*/index.html")):
        item = meta_item(path)
        if item is not None:
            rows.append(item)
    rows.sort(key=lambda item: (not item.get("featured", False), item.get("year", 0), item.get("title", "")))
    return rows

def file_hash(items: list[dict]) -> str:
    return hashlib.sha256(json.dumps(items,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:16]

def write_catalog(kind: str, items: list[dict]) -> None:
    target = ROOT / "data" / kind / "index.json"
    target.parent.mkdir(parents=True,exist_ok=True)
    payload={"schemaVersion":2,"contentVersion":file_hash(items),"updated":datetime.now(timezone.utc).date().isoformat(),"items":items}
    target.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def detail_url(kind: str, item_id: str, fragment: str = "") -> str:
    return f"/{kind}/{item_id}/{fragment}"

def build_search_index(projects: list[dict]) -> None:
    """Generate a project-only search index."""
    rows = []
    for item in projects:
        rows.append({
            "id": item["id"],
            "summary": item.get("summary", ""),
            "tags": item.get("tags", []),
            "pillar": item.get("pillar", "Technology"),
            "relatedPillars": item.get("relatedPillars", []),
            "type": "Project",
            "title": item["title"],
            "url": detail_url("projects", item["id"]),
        })
    (ROOT / "search-index.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def build_sitemap(projects: list[dict]) -> None:
    entries = []
    today = datetime.now(timezone.utc).date().isoformat()
    for loc, _ in STATIC_PAGES:
        entries.append((f"{SITE_URL}/{loc}", today))
    for item in projects:
        entries.append((f"{SITE_URL}{detail_url('projects', item['id'])}", item.get("updated", today)))
    body = "\n".join(
        f"  <url><loc>{escape(url)}</loc><lastmod>{escape(date_value)}</lastmod></url>"
        for url, date_value in entries
    )
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + body + '\n</urlset>\n',
        encoding="utf-8",
    )

def public_files() -> list[str]:
    files=[]
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file(): continue
        rel=path.relative_to(ROOT)
        if not rel.parts: continue
        if rel.parts[0] in PUBLIC_SKIP_DIRS or rel.name in PUBLIC_SKIP_FILES or rel.name.startswith(".env.") or rel.suffix.lower() in PUBLIC_SKIP_SUFFIXES: continue
        if rel.parts[0] == "data" and len(rel.parts)>1 and rel.parts[1] in {"content","templates","schemas"}: continue
        if rel.parts[0] == "projects" and len(rel.parts) > 2 and rel.parts[-1] == "index.html":
            info = page_info(path)
            if info.meta.get("glab:project-publication-status", "published").lower() != "published":
                continue
        if rel.parts[0] == "content": continue
        files.append("/"+rel.as_posix())
    return files

def update_service_worker(config: dict) -> None:
    path=ROOT/"service-worker.js";text=path.read_text(encoding="utf-8")
    precache=["/"]
    for rel in public_files():
        if rel == "/service-worker.js": continue
        # The hymnal's large collections are downloaded explicitly in the app; do not cache all song text on first visit.
        if rel.startswith(HYMNAL_DATA_PREFIX): continue
        target = ROOT / rel.lstrip("/")
        # Large media remains published and is cached on demand; keep first-install downloads lean.
        if (
            target.suffix.lower() in PRECACHE_IMAGE_EXTENSIONS
            and target.stat().st_size > PRECACHE_IMAGE_MAX_BYTES
        ):
            continue
        if rel == "/index.html": precache.append(rel);continue
        if rel.endswith((".html",".css",".js",".json",".webmanifest",".png",".xml",".svg",".ico")): precache.append(rel)
    for folder in ["/projects/"]:
        if folder not in precache:precache.append(folder)
    unique=list(dict.fromkeys(precache))
    h=hashlib.sha256()
    for rel in unique:
        target=ROOT/rel.lstrip("/")
        if target.is_file():h.update(rel.encode());h.update(target.read_bytes())
    fingerprint=h.hexdigest()[:16]
    version=f"glab-v{config.get('version','0.0.0')}-{fingerprint}"
    replacement=f"const VERSION='{version}', CACHE_PREFIX='glab-', STATIC_CACHE=`${{VERSION}}-static`, CONTENT_CACHE=`${{VERSION}}-content`;\nconst PRECACHE={json.dumps(unique,separators=(',',':'))};"
    text=re.sub(r"^const VERSION\b.*?const PRECACHE\s*=\s*\[.*?\];",replacement,text,count=1,flags=re.S)
    text=re.sub(r"// Build fingerprint: .*",f"// Build fingerprint: {fingerprint}",text)
    path.write_text(text,encoding="utf-8")

def update_archive(root_path: Path, items: list[dict]) -> None:
    """Render the published project catalogue into the static project archive."""
    if not root_path.exists():
        raise ValueError(f"Missing project archive page: {root_path}")
    source = root_path.read_text(encoding="utf-8")
    match = re.search(r'<div\b(?=[^>]*\bdata-content-root\b)[^>]*>', source, re.I)
    if not match:
        raise ValueError(f"{root_path.relative_to(ROOT)} does not contain data-content-root")
    start, open_end, depth, end = match.start(), match.end(), 1, None
    for token in re.finditer(r'<div\b[^>]*>|</div\s*>', source[open_end:], re.I):
        if token.group(0).lower().startswith("<div"):
            depth += 1
        else:
            depth -= 1
        if depth == 0:
            end = open_end + token.end()
            break
    if end is None:
        raise ValueError(f"Unclosed project archive root in {root_path.relative_to(ROOT)}")
    cards = []
    for index, item in enumerate(items, start=1):
        query = " ".join([
            item["id"], item["title"], item.get("summary", ""),
            item.get("category", ""), *item.get("tags", []),
        ]).lower()
        tags_html = "".join(f"<li>{escape(tag)}</li>" for tag in item.get("tags", []))
        cards.append(
            f'<article class="project-card" data-project-card '
            f'data-category="{escape(item.get("category", "Other"), quote=True)}" '
            f'data-pillar="{escape(item.get("pillar", "Technology"), quote=True)}" '
            f'data-search="{escape(query, quote=True)}">'
            f'<div class="project-card-head"><span class="project-number">{index:02}</span>'
            f'<span class="project-status">{escape(item.get("status", ""))}</span></div>'
            f'<div class="project-copy"><p class="eyebrow">{escape(item.get("category", "Project"))} · {escape(str(item.get("year", "")))}</p>'
            f'<h2>{escape(item["title"])}</h2><p>{escape(item.get("summary", ""))}</p>'
            f'<ul>{tags_html}</ul><a href="{detail_url("projects", item["id"])}">Explore project →</a>'
            f'</div></article>'
        )
    replacement = source[start:open_end] + "\n" + "\n".join(cards) + "\n      </div>"
    root_path.write_text(source[:start] + replacement + source[end:], encoding="utf-8")

def update_project_filter_markup(items: list[dict]) -> list[str]:
    """Render project archive filters in HTML so they reserve their final layout before JavaScript runs."""
    path = ROOT / "projects" / "index.html"
    if not path.is_file():
        return ["Missing projects archive page while generating static filters."]
    source = path.read_text(encoding="utf-8")
    categories = list(dict.fromkeys(
        (item.get("category") or "Other").strip() or "Other" for item in items
    ))
    names = ["All", *categories]
    buttons = []
    for name in names:
        active = name == "All"
        css_class = "filter-button active" if active else "filter-button"
        pressed = "true" if active else "false"
        buttons.append(
            f'<button type="button" class="{css_class}" '
            f'data-filter-category="{escape(name, quote=True)}" '
            f'aria-pressed="{pressed}">{escape(name)}</button>'
        )
    pattern = re.compile(
        r'(<div\b(?=[^>]*\bdata-project-filters\b)[^>]*>)[\s\S]*?(</div>)',
        re.I,
    )
    updated, count = pattern.subn(r'\1' + "".join(buttons) + r'\2', source, count=1)
    if count != 1:
        return ["Projects archive is missing its data-project-filters container."]
    if updated != source:
        path.write_text(updated, encoding="utf-8")
    return []



def update_pillar_pages(projects: list[dict]) -> None:
    """Render project-only portfolio selections on the three enterprise pillars."""
    for slug, pillar in PILLAR_PAGES:
        page = ROOT / slug / "index.html"
        if not page.is_file():
            raise ValueError(f"Missing pillar page: {page.relative_to(ROOT)}")
        source = page.read_text(encoding="utf-8")
        project_items = [
            item for item in projects
            if item.get("pillar") == pillar or pillar in item.get("relatedPillars", [])
        ]
        cards = []
        for item in project_items:
            href = detail_url("projects", item["id"])
            cards.append(
                f'<a class="pillar-content-card" href="{escape(href, quote=True)}">'
                f'<span class="eyebrow">Project · {escape(item.get("status", ""))}</span>'
                f'<h4>{escape(item.get("title", ""))}</h4>'
                f'<p>{escape(item.get("summary", ""))}</p>'
                f'<span class="pillar-card-link">Explore project →</span></a>'
            )
        if not cards:
            cards.append('<p class="empty-state">No projects are currently listed in this pillar.</p>')
        rendered = '<section class="pillar-dynamic-group"><h3>Related projects</h3><div class="pillar-content-grid">' + "".join(cards) + '</div></section>'
        marker = re.compile(r'<!-- PILLAR_ITEMS_START -->[\s\S]*?<!-- PILLAR_ITEMS_END -->')
        updated, count = marker.subn(lambda _: rendered, source, count=1)
        if count != 1:
            raise ValueError(f"{page.relative_to(ROOT)} must contain one pair of pillar content markers")
        page.write_text(updated, encoding="utf-8")

def sync_shared_navigation() -> list[str]:
    """Render one GLabNetOps-inspired public header and grouped menu on every page."""
    groups = [
        ("Discover", [
            ("Nature", "/nature/", "Nature, responsibility and conservation", '<path d="M20 4c-8 0-14 4-14 11a5 5 0 0 0 5 5c7 0 11-6 9-16Z"/><path d="M5 19c3-5 6-8 11-11"/>'),
            ("Technology", "/technology/", "Engineering, systems and research", '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 9h6v6H9zM9 1v4m6-4v4M9 19v4m6-4v4M1 9h4m-4 6h4m14-6h4m-4 6h4"/>'),
            ("Innovation", "/innovation/", "Ideas, experimentation and development", '<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z"/><path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z"/>'),
        ]),
        ("Work", [
            ("Projects", "/projects/", "Products and engineering work", '<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M8 5V3h8v2M3 10h18M10 10v2h4v-2"/>'),
        ]),
        ("Enterprise", [
            ("About", "/about.html", "Identity, philosophy and principles", '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>'),
            ("Services", "/services.html", "Capabilities and ways to work with GLab", '<path d="M4 7h16M4 12h10M4 17h7"/><circle cx="18" cy="17" r="2"/>'),
            ("Business & Support", "/business/", "Business information and support", '<path d="M4 5h16v14H4z"/><path d="m4 7 8 6 8-6"/>'),
            ("Contact", "/contact.html", "Business enquiries and communication", '<path d="M4 5h16v14H4z"/><path d="m4 7 8 6 8-6"/>'),
        ]),
        ("Personal", [
            ("Personal Space", "/personal/anniversary/", "Personal notes, wishes and pages to share", '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"/>'),
        ]),
    ]

    group_html = []
    for index, (heading, items) in enumerate(groups, start=1):
        links = []
        for label, href, description, icon_path in items:
            links.append(
                f'<a class="glab-menu-item" href="{escape(href, quote=True)}">'
                f'<span class="glab-menu-icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false">{icon_path}</svg></span>'
                f'<span class="glab-menu-copy"><strong>{escape(label)}</strong><small>{escape(description)}</small></span>'
                '<span class="glab-menu-arrow" aria-hidden="true">↗</span></a>'
            )
        group_html.append(
            f'<section class="glab-menu-group" aria-labelledby="glab-menu-group-{index}">'
            f'<h3 id="glab-menu-group-{index}">{escape(heading)}</h3>'
            + "".join(links) + '</section>'
        )

    template_dir = ROOT / "data" / "templates"
    try:
        header = (template_dir / "site-header.html").read_text(encoding="utf-8").strip()
        menu_template = (template_dir / "site-menu.html").read_text(encoding="utf-8").strip()
    except OSError as ex:
        return [f"Could not read shared navigation template: {ex}"]

    if not re.search(r'<header\b(?=[^>]*\bclass=["\'][^"\']*\bsite-header\b)', header, re.I):
        return ["Shared header template must contain a site-header element"]
    if menu_template.count("{{MENU_GROUPS}}") != 1:
        return ["Shared menu template must contain exactly one {{MENU_GROUPS}} marker"]

    menu = menu_template.replace("{{MENU_GROUPS}}", "".join(group_html))
    if "{{" in header or "{{" in menu:
        return ["Shared navigation templates contain an unresolved placeholder"]

    header_re = re.compile(
        r"""<header\b(?=[^>]*\bclass=["'][^"']*\bsite-header\b[^"']*["'])[^>]*>[\s\S]*?</header>""",
        re.I,
    )
    menu_re = re.compile(
        r"""<div\b(?=[^>]*\bclass=["'][^"']*\bmobile-menu\b[^"']*["'])[^>]*>[\s\S]*?</div>""",
        re.I,
    )
    backdrop_re = re.compile(
        r"""<div\b(?=[^>]*\bclass=["'][^"']*\bmenu-backdrop\b[^"']*["'])[^>]*>[\s\S]*?</div>""",
        re.I,
    )

    errors = []
    updated_count = 0
    for public_path in public_files():
        if not public_path.lower().endswith(".html"):
            continue
        page = ROOT / public_path.lstrip("/")
        if not page.is_file():
            continue
        source = page.read_text(encoding="utf-8")
        if re.search(r"""<meta\b(?=[^>]*\bname=["']robots["'])(?=[^>]*\bcontent=["'][^"']*noindex)""", source, re.I):
            continue
        updated, header_count = header_re.subn(lambda _: header, source, count=1)
        updated, menu_count = menu_re.subn(lambda _: menu, updated, count=1)
        if header_count != 1 or menu_count != 1:
            errors.append(
                f"{public_path}: expected one site header and menu panel, found "
                f"{header_count} header(s) and {menu_count} menu panel(s)"
            )
            continue
        backdrop_markup = '<div class="menu-backdrop" data-menu-backdrop hidden></div>'
        updated = backdrop_re.sub("", updated)
        updated = header_re.sub(
            lambda match: match.group(0) + '\n' + backdrop_markup,
            updated,
            count=1,
        )
        if updated != source:
            page.write_text(updated, encoding="utf-8")
            updated_count += 1

    print(f"GLabNetOps-style header and grouped menu synchronized across {updated_count} public HTML pages.")
    return errors


def sync_theme_bootstrap() -> list[str]:
    """Restore an explicit saved theme before first paint; otherwise defer to the OS."""
    bootstrap_pattern = re.compile(
        r'<script>\s*\(function\s*\(\)\s*\{\s*try\s*\{'
        r'\s*var\s+t\s*=\s*localStorage\.getItem\("glab-theme"\),'
        r'\s*s\s*=\s*localStorage\.getItem\("glab-font-size"\);'
        r'\s*if\s*\(t\s*===\s*"light"\s*\|\|\s*t\s*===\s*"dark"\)'
        r'\s*document\.documentElement\.dataset\.theme\s*=\s*t;'
        r'\s*if\s*\(\["small",\s*"medium",\s*"large"\]\.includes\(s\)\)'
        r'\s*document\.documentElement\.dataset\.fontSize\s*=\s*s;'
        r'\s*\}\s*catch\s*\(e\)\s*\{\}\s*\}\)\(\);\s*</script>',
        re.I,
    )
    font_size_bootstrap_pattern = re.compile(
        r'<script>\s*\(function\s*\(\)\s*\{\s*try\s*\{'
        r'\s*var\s+s\s*=\s*localStorage\.getItem\("glab-font-size"\);'
        r'\s*if\s*\(\["small",\s*"medium",\s*"large"\]\.includes\(s\)\)'
        r'\s*document\.documentElement\.dataset\.fontSize\s*=\s*s;'
        r'\s*\}\s*catch\s*\(e\)\s*\{\}\s*\}\)\(\);\s*</script>',
        re.I,
    )
    replacement = '''<script>
      (function () {
        try {
          var t = localStorage.getItem("glab-theme");
          var s = localStorage.getItem("glab-font-size");
          if (t === "light" || t === "dark")
            document.documentElement.dataset.theme = t;
          else
            document.documentElement.removeAttribute("data-theme");
          if (["small", "medium", "large"].includes(s))
            document.documentElement.dataset.fontSize = s;
        } catch (e) {}
      })();
    </script>'''
    errors: list[str] = []
    matched = 0
    updated_count = 0

    for public_path in public_files():
        if not public_path.lower().endswith(".html"):
            continue
        page = ROOT / public_path.lstrip("/")
        if not page.is_file():
            continue
        source = page.read_text(encoding="utf-8")
        updated, count = bootstrap_pattern.subn(lambda _: replacement, source, count=1)
        if count == 0:
            if 'var t = localStorage.getItem("glab-theme");' in source and 'removeAttribute("data-theme")' in source:
                matched += 1
            elif 'localStorage.getItem("glab-theme")' in source or "localStorage.getItem('glab-theme')" in source:
                errors.append(f"{public_path}: unsupported saved-theme bootstrap; expected the canonical theme bootstrap")
            elif font_size_bootstrap_pattern.search(source):
                matched += 1
            continue
        matched += 1
        if updated != source:
            page.write_text(updated, encoding="utf-8")
            updated_count += 1

    if matched == 0:
        errors.append("No public pages matched the saved-theme bootstrap; check the canonical bootstrap format")
    print(f"System-theme bootstrap synchronized across {matched} public HTML pages ({updated_count} changed).")
    return errors


def sync_shared_footer() -> list[str]:
    """Apply the canonical footer partial to every HTML page included in the public site."""
    template_path = ROOT / "data" / "templates" / "site-footer.html"
    if not template_path.is_file():
        return ["Missing canonical footer template: data/templates/site-footer.html"]

    template = template_path.read_text(encoding="utf-8").strip()
    if not template.startswith("<footer") or 'class="site-footer"' not in template or not template.endswith("</footer>"):
        return ["Canonical footer template is not a complete site-footer element"]

    footer_pattern = re.compile(
        r'<footer\b(?=[^>]*\bclass=["\'][^"\']*\bsite-footer\b[^"\']*["\'])[^>]*>[\s\S]*?</footer>',
        re.I,
    )
    errors = []
    updated_count = 0
    for public_path in public_files():
        if not public_path.lower().endswith(".html"):
            continue
        page = ROOT / public_path.lstrip("/")
        if not page.is_file():
            continue
        source = page.read_text(encoding="utf-8")
        updated, count = footer_pattern.subn(lambda _: template, source, count=1)
        if count != 1:
            errors.append(f"{public_path}: expected exactly one site footer before synchronization, found {count}")
            continue
        if updated != source:
            page.write_text(updated, encoding="utf-8")
            updated_count += 1

    print(f"Shared footer synchronized across {len([p for p in public_files() if p.lower().endswith('.html')])} public HTML pages ({updated_count} changed).")
    return errors

def validate_links() -> list[str]:
    errors=[]
    local_re=re.compile(r"\b(?:href|src)\s*=\s*([\"\'])(.*?)\1",re.I|re.S)
    for page in sorted(ROOT.rglob("*.html")):
        rel=page.relative_to(ROOT)
        if rel.parts[0] in PUBLIC_SKIP_DIRS or rel.parts[0] == "data": continue
        source=page.read_text(encoding="utf-8")
        for _,raw in local_re.findall(source):
            value=raw.strip()
            if not value.startswith('/') or value.startswith('//'):continue
            path=urlsplit(value).path
            if not path:continue
            if path.endswith('/'): target=ROOT/path.lstrip('/')/'index.html'
            else:
                target=ROOT/path.lstrip('/')
                if not target.exists() and (ROOT/path.lstrip('/')/'index.html').exists():target=ROOT/path.lstrip('/')/'index.html'
            if not target.exists(): errors.append(f"{rel}: broken local link {value}")
    return errors

def validate_catalog(items_by_kind: dict[str,list[dict]]) -> list[str]:
    errors=[]
    for kind,items in items_by_kind.items():
        seen=set()
        for item in items:
            if item['id'] in seen:errors.append(f"Duplicate {kind} slug: {item['id']}")
            seen.add(item['id'])
            target=ROOT/kind/item['id']/'index.html'
            if not target.is_file():errors.append(f"Missing canonical page {target.relative_to(ROOT)}")
    # The generated browser catalogue should contain metadata only, not long-form bodies.
    for kind,items in items_by_kind.items():
        path=ROOT/'data'/kind/'index.json'
        if path.exists():
            try: saved=json.loads(path.read_text(encoding='utf-8'))
            except Exception as ex:errors.append(f"Invalid {path.relative_to(ROOT)}: {ex}");continue
            if saved.get('items') != items:errors.append(f"{path.relative_to(ROOT)} is out of date; run scripts/stage_site.py")
            for item in saved.get('items',[]):
                if 'sections' in item or 'body' in item:errors.append(f"{path.relative_to(ROOT)} must contain metadata only")
    return errors

def validate_content_pillars(items_by_kind: dict[str, list[dict]]) -> list[str]:
    errors = []
    for kind, items in items_by_kind.items():
        for item in items:
            if item.get("pillar") not in PILLARS:
                errors.append(f"{kind}/{item.get('id', '?')}: missing or invalid primary pillar")
            invalid = [value for value in item.get("relatedPillars", []) if value not in PILLARS]
            if invalid:
                errors.append(f"{kind}/{item.get('id', '?')}: invalid related pillar(s): {', '.join(invalid)}")
            if item.get("pillar") in item.get("relatedPillars", []):
                errors.append(f"{kind}/{item.get('id', '?')}: primary pillar is repeated as a related pillar")
    return errors


def validate_layout_css() -> list[str]:
    """Catch the .detail-section two-column content placement regression."""
    css_path = ROOT / "assets/css/95-site-polish.css"
    if not css_path.is_file():
        return ["Missing shared layout stylesheet: assets/css/95-site-polish.css"]
    css = css_path.read_text(encoding="utf-8")
    required = (
        ".detail-section > .eyebrow",
        ".detail-section > h2",
        ".detail-section > .eyebrow ~ *",
        ".detail-section > .eyebrow ~ .timeline-list",
        "grid-column: 1 / -1;",
        ".detail-section > h2 ~ *",
        "@media (max-width: 860px)",
        "grid-column: 1;",
        "grid-column: 2;",
    )
    missing = [token for token in required if token not in css]
    return ["Shared layout CSS is missing required content-column rule(s): " + ", ".join(missing)] if missing else []



def validate_site_config() -> list[str]:
    errors = []
    path = ROOT / "data/config/site.json"
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except Exception as ex:
        return [f"Invalid site configuration {path.relative_to(ROOT)}: {ex}"]
    url = str(config.get("url", "")).strip()
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        errors.append("data/config/site.json url must be an HTTPS origin with no path, query, or fragment")
    elif url.rstrip("/") != SITE_URL:
        errors.append(f"Canonical URL mismatch: configured={url!r}, build={SITE_URL!r}")
    if not config.get("version"):
        errors.append("data/config/site.json must specify a site version")
    return errors


class PageContentsParser(HTMLParser):
    """Collect meaningful H2 headings inside main, excluding cards and footer UI."""
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
    SKIP_CLASSES = {"doc-toc", "page-map", "project-card", "writing-item", "archive-card", "important-link-card", "interest-card", "project-grid", "writing-list", "archive-grid", "interest-grid", "important-links-grid"}

    def __init__(self, source: str):
        super().__init__(convert_charrefs=True)
        self.line_offsets = [0]
        for match in re.finditer("\n", source):
            self.line_offsets.append(match.end())
        self.stack = []
        self.headings = []
        self.ids = set()
        self.current = None

    def source_offset(self) -> int:
        line, column = self.getpos()
        return self.line_offsets[line - 1] + column

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        classes = set((values.get("class") or "").split())
        position = self.source_offset()
        start_tag = self.get_starttag_text() or ""
        inside_main = any(item["tag"] == "main" for item in self.stack)
        skipped = any(item["skip"] for item in self.stack)
        if values.get("id"):
            self.ids.add(values["id"])

        if tag == "h2" and inside_main and not skipped and "doc-toc-title" not in classes and "page-map-title" not in classes:
            section = next((item for item in reversed(self.stack) if item["tag"] == "section"), None)
            self.current = {
                "text": [],
                "attrs": values,
                "start": position,
                "end": position + len(start_tag),
                "section_start": section["start"] if section else None,
            }

        own_skip = (
            tag == "footer"
            or tag == "nav" and bool(classes & self.SKIP_CLASSES)
            or bool(classes & self.SKIP_CLASSES)
            or "data-content-root" in values
            or tag == "header" and "content-hero" in classes
        )
        if tag not in self.VOID_TAGS:
            self.stack.append({"tag": tag, "start": position, "skip": own_skip})

    def handle_data(self, data):
        if self.current is not None:
            self.current["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "h2" and self.current is not None:
            self.current["label"] = re.sub(r"\s+", " ", "".join(self.current["text"])).strip()
            self.headings.append(self.current)
            self.current = None
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                break


def _page_heading_id(label: str, used: set[str], number: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") or f"section-{number}"
    candidate = slug
    suffix = 2
    while candidate in used:
        candidate = f"{slug}-{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def generate_page_contents() -> int:
    """Generate static On This Page navigation from each eligible page's H2 headings."""
    changed = 0
    for public_path in public_files():
        if not public_path.endswith(".html"):
            continue
        path = ROOT / public_path.lstrip("/")
        if not path.is_file():
            continue
        source = path.read_text(encoding="utf-8")
        if re.search(r"""<meta\b(?=[^>]*\bname=["']robots["'])(?=[^>]*\bcontent=["'][^"']*noindex)""", source, re.I):
            continue

        # Curated project contents maps keep their authored section ordering.
        if re.search(r"""<nav\b(?=[^>]*\bclass=["'][^"']*\bdoc-toc\b[^"']*["'])""", source, re.I):
            updated = re.sub(
                r'(<h2\b[^>]*class=["\'][^"\']*doc-toc-title[^"\']*["\'][^>]*>).*?(</h2>)',
                r'\1On This Page\2',
                source,
                count=1,
                flags=re.I | re.S,
            )
            if updated != source:
                path.write_text(updated, encoding="utf-8")
                changed += 1
            continue

        # Rebuild generated maps every time so heading edits cannot leave stale links.
        source = re.sub(
            r'<nav\b(?=[^>]*\bclass=["\'][^"\']*\bpage-map\b[^"\']*["\'])[^>]*>[\s\S]*?</nav>\s*',
            '',
            source,
            count=1,
            flags=re.I,
        )
        parser = PageContentsParser(source)
        parser.feed(source)
        candidates = [item for item in parser.headings if item.get("label")]
        if len(candidates) < 2:
            if path.read_text(encoding="utf-8") != source:
                path.write_text(source, encoding="utf-8")
                changed += 1
            continue

        used = set(parser.ids)
        links = []
        tag_patches = []
        seen = set()
        for number, heading in enumerate(candidates, start=1):
            anchor = heading["attrs"].get("id")
            if not anchor:
                anchor = _page_heading_id(heading["label"], used, number)
                tag = source[heading["start"]:heading["end"]]
                replacement = re.sub(r">$", f' id="{escape(anchor, quote=True)}">', tag)
                tag_patches.append((heading["start"], heading["end"], replacement))
            if anchor in seen:
                continue
            seen.add(anchor)
            links.append(
                f'<li><a href="#{escape(anchor, quote=True)}" data-page-map-link="">{escape(heading["label"])}</a></li>'
            )

        if len(links) < 2:
            if path.read_text(encoding="utf-8") != source:
                path.write_text(source, encoding="utf-8")
                changed += 1
            continue

        first = candidates[0]
        insertion = first["section_start"] if first["section_start"] is not None else first["start"]
        nav = (
            '<nav class="page-map" aria-label="On this page">'
            '<h2 class="page-map-title">On This Page</h2>'
            '<ol>' + "".join(links) + '</ol></nav>\n'
        )
        patches = tag_patches + [(insertion, insertion, nav)]
        for start, end, replacement in sorted(patches, key=lambda item: (item[0], item[1]), reverse=True):
            source = source[:start] + replacement + source[end:]
        path.write_text(source, encoding="utf-8")
        changed += 1
    return changed


def validate_public_template_placeholders() -> list[str]:
    """Prevent unresolved shared-template markers from reaching public HTML."""
    errors = []
    for public_path in public_files():
        if not public_path.lower().endswith(".html"):
            continue
        path = ROOT / public_path.lstrip("/")
        if not path.is_file():
            continue
        source = path.read_text(encoding="utf-8")
        if "{{MENU_GROUPS}}" in source:
            errors.append(f"{public_path}: unresolved {{MENU_GROUPS}} navigation placeholder")
    return errors

def build(write: bool, stage: bool) -> list[str]:
    errors = []
    errors.extend(validate_site_config())
    try:
        projects = load_records("projects")
    except Exception as ex:
        return [f"Project metadata validation failed: {ex}"]
    if write:
        write_catalog("projects", projects)
        config = json.loads((ROOT / "data/config/site.json").read_text(encoding="utf-8"))
        update_archive(ROOT / "projects/index.html", projects)
        errors.extend(update_project_filter_markup(projects))
        update_pillar_pages(projects)
        errors.extend(sync_shared_navigation())
        errors.extend(sync_theme_bootstrap())
        errors.extend(sync_shared_footer())
        generate_page_contents()
        build_search_index(projects)
        build_sitemap(projects)
        update_service_worker(config)
    errors.extend(validate_catalog({"projects": projects}))
    errors.extend(validate_content_pillars({"projects": projects}))
    errors.extend(validate_layout_css())
    errors.extend(validate_public_template_placeholders())
    for _, relative in STATIC_PAGES:
        if not (ROOT / relative).exists():
            errors.append(f"Missing required static page: {relative}")
    for retired in ("articles", "data/articles", "feed.xml", "editorial-policy.html", "start-here.html", "project-checklist.html"):
        if (ROOT / retired).exists():
            errors.append(f"Retired public content remains in the repository: {retired}")
    errors.extend(validate_links())
    if stage:
        destination = ROOT / "_site"
        if destination.exists():
            shutil.rmtree(destination)
        for relative in public_files():
            source = ROOT / relative.lstrip("/")
            target = destination / relative.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        for item in projects:
            if not (destination / "projects" / item["id"] / "index.html").is_file():
                errors.append(f"Staged project page missing: projects/{item['id']}/index.html")
    return errors

def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--stage',action='store_true')
    args=parser.parse_args()
    errors=build(write=args.write,stage=args.stage)
    if errors:
        for error in errors:print(error)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())

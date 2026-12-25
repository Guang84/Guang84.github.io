#!/usr/bin/env python3
"""Report stylesheet ownership and cascade overlaps without rewriting CSS."""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CSS_DIR = ROOT / "assets" / "css"
ENTRY = CSS_DIR / "main.css"


def strip_comments(source: str) -> str:
    output: list[str] = []
    index = 0
    quote = ""
    while index < len(source):
        char = source[index]
        if quote:
            output.append(char)
            if char == "\\\\" and index + 1 < len(source):
                index += 1
                output.append(source[index])
            elif char == quote:
                quote = ""
            index += 1
            continue
        if char in ("'", '"'):
            quote = char
            output.append(char)
            index += 1
            continue
        if source.startswith("/*", index):
            end = source.find("*/", index + 2)
            if end < 0:
                raise ValueError("Unterminated CSS comment")
            output.append(" ")
            index = end + 2
            continue
        output.append(char)
        index += 1
    return "".join(output)


def find_block_end(source: str, opening: int) -> int:
    depth = 1
    index = opening + 1
    quote = ""
    while index < len(source):
        char = source[index]
        if quote:
            if char == "\\\\":
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char in ("'", '"'):
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    raise ValueError("Unclosed CSS block")


def iter_blocks(source: str):
    """Yield CSS blocks while ignoring braces inside strings and functions."""
    index = 0
    while index < len(source):
        while index < len(source) and (source[index].isspace() or source[index] == ";"):
            index += 1
        if index >= len(source):
            break

        start = index
        quote = ""
        parens = 0
        brackets = 0
        opening = -1
        while index < len(source):
            char = source[index]
            if quote:
                if char == "\\\\":
                    index += 2
                    continue
                if char == quote:
                    quote = ""
            elif char in ("'", '"'):
                quote = char
            elif char == "(":
                parens += 1
            elif char == ")":
                parens = max(0, parens - 1)
            elif char == "[":
                brackets += 1
            elif char == "]":
                brackets = max(0, brackets - 1)
            elif char == "{" and parens == 0 and brackets == 0:
                opening = index
                break
            elif char == ";" and parens == 0 and brackets == 0:
                index += 1
                break
            elif char == "}" and parens == 0 and brackets == 0:
                raise ValueError("Unexpected closing brace")
            index += 1

        if opening < 0:
            continue

        prelude = source[start:opening].strip()
        closing = find_block_end(source, opening)
        body = source[opening + 1:closing]
        yield prelude, body
        index = closing + 1


def split_declarations(body: str) -> list[str]:
    chunks: list[str] = []
    start = 0
    index = 0
    quote = ""
    parens = 0
    while index < len(body):
        char = body[index]
        if quote:
            if char == "\\\\":
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char in ("'", '"'):
            quote = char
        elif char == "(":
            parens += 1
        elif char == ")":
            parens = max(0, parens - 1)
        elif char == ";" and parens == 0:
            chunks.append(body[start:index])
            start = index + 1
        index += 1
    chunks.append(body[start:])
    return chunks


def declaration_names(body: str) -> set[str]:
    names: set[str] = set()
    for item in split_declarations(body):
        quote = ""
        parens = 0
        colon = -1
        for index, char in enumerate(item):
            if quote:
                if char == quote and (index == 0 or item[index - 1] != "\\\\"):
                    quote = ""
            elif char in ("'", '"'):
                quote = char
            elif char == "(":
                parens += 1
            elif char == ")":
                parens = max(0, parens - 1)
            elif char == ":" and parens == 0:
                colon = index
                break
        if colon > 0:
            name = item[:colon].strip().lower()
            if name:
                names.add(name)
    return names


def collect_rules(source: str, context: tuple[str, ...] = ()):
    rows = []
    for prelude, body in iter_blocks(source):
        if not prelude:
            continue
        if prelude.startswith("@"):
            name = prelude.split(None, 1)[0].lower()
            if name in {"@media", "@supports", "@container", "@layer", "@scope"}:
                rows.extend(collect_rules(body, context + (prelude,)))
            continue
        selector = re.sub(r"\s+", " ", prelude).strip()
        rows.append((selector, context, declaration_names(body)))
    return rows


def main() -> int:
    if not ENTRY.is_file():
        print("CSS audit: missing assets/css/main.css", file=sys.stderr)
        return 1

    css_files = sorted(CSS_DIR.glob("*.css"))
    if not css_files:
        print("CSS audit: no stylesheets found", file=sys.stderr)
        return 1

    errors: list[str] = []
    imported: list[Path] = []
    import_pattern = re.compile(r"""@import\s+(?:url\(\s*)?["']([^"']+)["']""", re.I)
    main_source = strip_comments(ENTRY.read_text(encoding="utf-8"))
    for value in import_pattern.findall(main_source):
        parsed = urlsplit(value)
        if parsed.scheme or parsed.netloc or value.startswith("//"):
            print(f"External stylesheet import: {value}")
            continue
        target = (ENTRY.parent / parsed.path).resolve()
        if not target.is_file():
            errors.append(f"Missing stylesheet import: {value}")
        else:
            imported.append(target)

    if len(imported) != len(set(imported)):
        errors.append("main.css imports a stylesheet more than once")

    rules_by_selector: dict[str, list[tuple[str, tuple[str, ...], set[str]]]] = defaultdict(list)
    total_rules = 0
    important_count = 0
    parse_errors: list[str] = []
    for path in css_files:
        try:
            source = strip_comments(path.read_text(encoding="utf-8"))
            rows = collect_rules(source)
            if re.search(r"\b(?:color|border-color|background-color)\s*:\s*var\(\s*--text\s*\)", source, re.I):
                errors.append(f"{path.relative_to(ROOT)}: --text is a typography scale token, not a colour; use --ink or --muted")
            if re.search(r"""html\s*:not\(\s*\[\s*data-theme\s*=\s*["']dark["']\s*\]\s*\)\s*\.page-map""", source, re.I):
                errors.append(f"{path.relative_to(ROOT)}: light-mode-only page-map selector also matches system dark mode")
        except (OSError, ValueError) as error:
            parse_errors.append(f"{path.relative_to(ROOT)}: {error}")
            continue
        total_rules += len(rows)
        important_count += len(re.findall(r"!important\b", source, re.I))
        for selector, context, properties in rows:
            rules_by_selector[selector].append((path.name, context, properties))

    errors.extend(parse_errors)
    imported_set = set(imported)
    unimported = [path.name for path in css_files if path != ENTRY and path.resolve() not in imported_set]
    duplicates = {
        selector: rows
        for selector, rows in rules_by_selector.items()
        if len({row[0] for row in rows}) > 1
    }

    repeated_properties = []
    for selector, rows in duplicates.items():
        ownership: dict[str, set[str]] = defaultdict(set)
        for filename, _context, properties in rows:
            for property_name in properties:
                ownership[property_name].add(filename)
        for property_name, owners in ownership.items():
            if len(owners) > 1:
                repeated_properties.append((selector, property_name, sorted(owners)))

    chrome_path = CSS_DIR / "100-glabnetops-chrome.css"
    if chrome_path.is_file():
        chrome_source = strip_comments(chrome_path.read_text(encoding="utf-8"))
        if ".site-header .search-toggle" not in chrome_source or "min-height: 2rem;" not in chrome_source:
            errors.append("100-glabnetops-chrome.css: header search target must be at least 32px high")
        for declaration in (
            "--glab-chrome-bg: var(--surface);",
            "--glab-chrome-surface: var(--surface-2);",
            "--glab-chrome-ink: var(--ink);",
            "--glab-footer-bg: var(--surface-2);",
            "--glab-footer-ink: var(--ink);",
        ):
            if declaration not in chrome_source:
                errors.append(f"100-glabnetops-chrome.css: shared chrome is not bound to the active theme tokens ({declaration})")
        if re.search(r"""html\[data-theme\s*=\s*["']dark["']\]\s*\.site-footer|html\s*:not\(\[data-theme\]\)\s*\.site-footer""", chrome_source):
            errors.append("100-glabnetops-chrome.css: footer must not invert its colours when the OS theme changes")
    else:
        errors.append("Missing shared theme stylesheet: assets/css/100-glabnetops-chrome.css")

    # Functional modules keep mobile-menu rules and reusable motion definitions isolated.
    module_expectations = {
        "menu.css": (".mobile-menu.glab-menu-panel", ".glab-menu-intro", ".menu-backdrop", ".menu-toggle"),
        "animations.css": (
            "@keyframes wave-hello",
            "@keyframes orbit-spin",
            "@keyframes glab-menu-enter",
            "@keyframes glab-matrix-rain-window",
            "@keyframes glab-matrix-stream",
            "@keyframes glab-matrix-letter-land",
            ".home-matrix-rain",
            ".home-matrix-stream",
            "font-size: var(--matrix-size, .86rem);",
            "animation: glab-matrix-rain-window var(--matrix-window, 7s) linear both;",
            "animation: glab-matrix-stream var(--matrix-duration, 2.4s) linear var(--matrix-delay, 0ms) infinite;",
            "opacity: .84;",
            ".home-role-letter",
            "overflow: visible;",
            "calc(-100vh - 8rem)",
            "animation: glab-matrix-letter-land 820ms",
            "@keyframes glab-logo-heartbeat",
            "@keyframes glab-symbol-glow",
            ".reveal-ready",
        ),
        "95-site-polish.css": (
            ".home-udyam strong",
            "color: #c62828;",
        ),
    }
    home_page_path = ROOT / "index.html"
    if home_page_path.is_file():
        home_page_source = home_page_path.read_text(encoding="utf-8")
        if '<p class="home-udyam"><span>Reg:</span><strong>UDYAM-MN-13-0001935</strong></p>' not in home_page_source:
            errors.append("index.html: homepage banner must show the compact Reg label and full Udyam number")

    # The homepage word wrappers need a valid named grouping role for their accessible labels.
    site_config_path = ROOT / "assets" / "js" / "features" / "site-config.js"
    if site_config_path.is_file():
        site_config_source = site_config_path.read_text(encoding="utf-8")
        if 'role: "group"' not in site_config_source or '"aria-label": String(role)' not in site_config_source:
            errors.append("site-config.js: animated pillar words must expose a valid named group to assistive technology")
        if "function renderMatrixRain" not in site_config_source or "home-matrix-rain" not in site_config_source or "MATRIX_GLYPHS" not in site_config_source:
            errors.append("site-config.js: homepage pillar animation must render decorative Matrix character streams")
        if "const wordStartDelays = [1000, 2850, 5150]" not in site_config_source or "const letterStagger = 110" not in site_config_source:
            errors.append("site-config.js: Nature, Technology and Innovation must fall in distinct staggered sequences")
        if "const MATRIX_RAIN_WINDOW_MS = 7000" not in site_config_source or "const MATRIX_STREAM_START_SPREAD_MS = 650" not in site_config_source or "Math.random() * MATRIX_STREAM_START_SPREAD_MS" not in site_config_source:
            errors.append("site-config.js: Matrix columns must start with a short randomized offset and loop within a seven-second rain window")

    module_paths = {}
    for filename, required_content in module_expectations.items():
        module_path = CSS_DIR / filename
        module_paths[filename] = module_path.resolve()
        if not module_path.is_file():
            errors.append(f"Missing functional stylesheet: assets/css/{filename}")
            continue
        if module_path.resolve() not in imported:
            errors.append(f"assets/css/main.css must import {filename}")
        module_source = strip_comments(module_path.read_text(encoding="utf-8"))
        for required in required_content:
            if required not in module_source:
                errors.append(f"assets/css/{filename}: missing expected module rule: {required}")

    if all(name in module_paths for name in ("menu.css", "animations.css")):
        if module_paths["menu.css"] in imported and module_paths["animations.css"] in imported:
            if imported.index(module_paths["menu.css"]) > imported.index(module_paths["animations.css"]):
                errors.append("main.css must load menu.css before animations.css")

    legacy_menu_markers = (".mobile-menu", ".menu-toggle", ".menu-backdrop", ".glab-menu", "html.menu-open")
    for filename in ("30-navigation.css", "46-refresh.css", "70-responsive.css", "75-editorial.css", "100-glabnetops-chrome.css"):
        legacy_path = CSS_DIR / filename
        if legacy_path.is_file():
            legacy_source = strip_comments(legacy_path.read_text(encoding="utf-8"))
            if any(marker in legacy_source for marker in legacy_menu_markers):
                errors.append(f"{filename}: menu component rules belong in menu.css")

    print(
        f"CSS architecture audit: {len(css_files)} files, {len(imported)} imported modules, "
        f"{total_rules} rules, {important_count} !important declarations."
    )
    print(
        f"Cross-file repeated selectors: {len(duplicates)}; "
        f"repeated selector/property pairs: {len(repeated_properties)}."
    )
    if unimported:
        print("Stylesheets not imported by main.css: " + ", ".join(unimported))
    for selector, rows in list(duplicates.items())[:12]:
        owners = ", ".join(sorted({row[0] for row in rows}))
        print(f"  selector {selector!r}: {owners}")
    if errors:
        for error in errors:
            print("ERROR:", error, file=sys.stderr)
        return 1
    print("Theme-token checks passed for readable text, page map, shared header, menu and footer.")
    print("CSS audit completed (overlaps are informational; no CSS was rewritten).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

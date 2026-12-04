# GLab Enterprise — Nature · Technology · Innovation

The official website of **GLab Enterprise (GLab Ent.)**, an independent technology and engineering enterprise focused on practical software, digital products, and engineering solutions for real-world problems and needs.

GLab approaches challenges through creativity, technological exploration, research, engineering principles and suitable methods. Alongside technological development, GLab is committed to environmental awareness, sustainability and the protection of nature, aspiring to a future where **technology and nature coexist in harmony**.

## Current publishing scope

The public site currently presents the enterprise identity, its Nature · Technology · Innovation pillars, services, business information, and project portfolio.

Articles and standalone project setup, operation, and review guides are intentionally unpublished while this part of the site is being rebuilt. Project pages are portfolio and case-study summaries; they should not be treated as deployment instructions or operational manuals. Do not add those guides back without a deliberate review and release.

## Repository structure

- `index.html`, `about.html`, `services.html`, `contact.html`, and `business/`: enterprise profile and business pages.
- `nature/`, `technology/`, `innovation/`: the three enterprise pillars.
- `projects/`: published project portfolio and case-study pages.
- `data/config/site.json`: shared enterprise configuration and public profile content.
- `data/projects/index.json`: generated metadata catalogue for published projects.
- `data/templates/`: shared navigation, mobile menu, and footer templates.
- `assets/css/` and `assets/js/`: shared frontend styles and modules.
- `scripts/`: site generation, validation, browser, responsive, performance, and accessibility checks.

## Local setup

Use Python 3.12 and install the Python requirements:

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

For the full CI-equivalent browser, accessibility, and performance checks, install the pinned audit tools:

```bash
npm install --no-save --no-package-lock --ignore-scripts axe-core@4.10.3 @lhci/cli@0.16.1
python -m playwright install --with-deps chromium
```

## Build and validate

Run the checks in this order:

```bash
python -m compileall -q scripts
python scripts/stage_site.py
python scripts/release_check.py
python scripts/site_audit.py
python scripts/css_audit.py
python scripts/performance_budget_audit.py
python scripts/browser_smoke.py
python scripts/ui_quality_audit.py
python scripts/accessibility_font_audit.py
```

The staging command regenerates the project catalogue, project-only search index, sitemap, service-worker precache, shared navigation, shared footer, pillar project selections, and deployment directory at `_site/`.

To preview the generated site:

```bash
python -m http.server 8000 --directory _site
```

Then open `http://localhost:8000/`.

## Editing a project page

Create a draft through:

```bash
python scripts/site_manager.py
```

A public project page uses these metadata fields:

- `glab:project-publication-status`
- `glab:project-title`
- `glab:project-summary`
- `glab:project-category`
- `glab:project-pillar`
- `glab:project-year`
- `glab:project-status`
- `glab:project-updated`
- `glab:project-tags`

Use `draft` until factual claims, current status, links, permissions, imagery, and limitations have been reviewed. Set the status to `published` only when the page is ready for public release. Keep the project page factual: distinguish current capabilities from plans, prototypes, historical work, and unverified behaviour.

## Shared navigation and footer

Edit `data/templates/site-header.html`, `data/templates/site-menu.html`, or `data/templates/site-footer.html` rather than editing every page separately. Run `python scripts/stage_site.py` to synchronize those shared components across the published HTML pages.

## Deployment

GitHub Actions validates the site on pushes and pull requests. The production workflow runs the static and browser checks before uploading the generated `_site/` directory to GitHub Pages.

Do not place access tokens, passwords, private configuration, customer records, or production secrets in browser-side code or public project pages.

## Website and source

- [Official website](https://guang84.github.io/)
- [About GLab Enterprise](https://guang84.github.io/about.html)
- [GitHub profile](https://github.com/Guang84)

## Copyright

© 2026 GLab Enterprise. All rights reserved.

The original work presented through this website and its projects reflects the development, ideas, designs, and efforts of GLab Enterprise. Public availability does not grant permission to copy, republish, redistribute, modify, or present that material as another person’s or organisation’s work without prior permission. Third-party materials remain subject to their respective ownership and usage terms.

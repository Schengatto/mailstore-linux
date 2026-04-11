# GitHub Pages + AppImage CI pipeline — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On every push to `main`, automatically build the Electron AppImage and publish it via a minimal Italian landing page hosted on GitHub Pages.

**Architecture:** Two independent GitHub Actions workflows. `build-appimage.yml` builds the Electron app, renames the AppImage to a stable filename, and attaches it to a fixed `latest` release. `deploy-pages.yml` deploys a static `site/` directory to GitHub Pages. The landing page links directly to the `latest` release asset.

**Tech Stack:** GitHub Actions, `electron-builder` (already configured), `softprops/action-gh-release@v2`, `actions/deploy-pages@v4`, static HTML/CSS.

**Spec:** [docs/superpowers/specs/2026-04-11-github-pages-appimage-pipeline-design.md](../specs/2026-04-11-github-pages-appimage-pipeline-design.md)

---

## File structure

Files created:
- `.github/workflows/build-appimage.yml` — Electron build + release upload
- `.github/workflows/deploy-pages.yml` — static site deploy
- `site/index.html` — landing page markup
- `site/style.css` — landing page styles
- `site/icon.svg` — app icon (copy of `packaging/icons/mailstore.svg`)
- `site/README.md` — contributor note about Pages activation

Files modified: none. `.github/workflows/ci.yml` and `mailstore-electron/electron-builder.yml` stay as they are.

Repo owner/name for URLs: `Schengatto/mailstore-linux` (from `git remote -v`). Pages URL will be `https://schengatto.github.io/mailstore-linux/`.

---

## Task 1: Create the `site/` directory with the icon

**Why first:** Later tasks reference `site/icon.svg`. Also gives us a real directory for the Pages workflow to upload.

**Files:**
- Create: `site/icon.svg`

- [ ] **Step 1: Copy the icon**

```bash
cp packaging/icons/mailstore.svg site/icon.svg
```

- [ ] **Step 2: Verify it copied**

```bash
ls -la site/icon.svg && head -1 site/icon.svg
```

Expected: file exists, first line starts with `<?xml` or `<svg`.

- [ ] **Step 3: Commit**

```bash
git add site/icon.svg
git commit -m "chore(site): add app icon for landing page"
```

---

## Task 2: Write `site/index.html`

**Files:**
- Create: `site/index.html`

- [ ] **Step 1: Create the file**

```html
<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>MailStore Linux — Archiviatore email portatile</title>
  <meta name="description" content="MailStore Linux: archiviatore email portatile per Linux. Scarica l'ultima AppImage dalla build di main." />
  <link rel="icon" type="image/svg+xml" href="icon.svg" />
  <link rel="stylesheet" href="style.css" />
</head>
<body>
  <header>
    <img src="icon.svg" alt="" class="logo" />
    <h1>MailStore Linux</h1>
    <p class="tagline">Archiviatore email portatile per Linux</p>
  </header>

  <main>
    <a class="download-btn"
       href="https://github.com/Schengatto/mailstore-linux/releases/download/latest/MailStoreLinux-latest-x86_64.AppImage">
      Scarica AppImage
    </a>
    <p class="hint">Ultima build da <code>main</code> &middot; Linux x86_64</p>
  </main>

  <footer>
    <a href="https://github.com/Schengatto/mailstore-linux">Codice sorgente</a>
    <span aria-hidden="true">&middot;</span>
    <a href="https://github.com/Schengatto/mailstore-linux/blob/main/mailstore/resources/GUIDA.md">Guida utente</a>
    <span aria-hidden="true">&middot;</span>
    <span>GPL-3.0</span>
  </footer>
</body>
</html>
```

- [ ] **Step 2: Verify markup is well-formed**

```bash
python3 -c "import xml.etree.ElementTree as ET; ET.parse('site/index.html')" 2>&1 || echo "(HTML5 is not valid XML; this check may fail harmlessly — the real check is opening in a browser)"
```

Note: HTML5 isn't XML. A visual check is what matters; proceed to commit.

- [ ] **Step 3: Commit**

```bash
git add site/index.html
git commit -m "feat(site): add landing page markup"
```

---

## Task 3: Write `site/style.css`

**Files:**
- Create: `site/style.css`

- [ ] **Step 1: Create the file**

```css
:root {
  --bg: #0f1115;
  --fg: #e6e8eb;
  --muted: #8b93a1;
  --accent: #4f8cff;
  --accent-strong: #6ba0ff;
  --card: #161a22;
  --shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
}

@media (prefers-color-scheme: light) {
  :root {
    --bg: #f7f8fa;
    --fg: #1a1d23;
    --muted: #5a6270;
    --accent: #2e6bd6;
    --accent-strong: #1f58bf;
    --card: #ffffff;
    --shadow: 0 8px 24px rgba(20, 30, 60, 0.12);
  }
}

*, *::before, *::after {
  box-sizing: border-box;
}

html, body {
  margin: 0;
  padding: 0;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Ubuntu, "Helvetica Neue", sans-serif;
  background: var(--bg);
  color: var(--fg);
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 2rem 1.25rem;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}

header {
  text-align: center;
  max-width: 560px;
}

.logo {
  width: 128px;
  height: 128px;
  display: block;
  margin: 0 auto 1.25rem;
}

h1 {
  font-size: 2.5rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  margin: 0 0 0.5rem;
}

.tagline {
  color: var(--muted);
  font-size: 1.1rem;
  margin: 0 0 2.5rem;
}

main {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.75rem;
}

.download-btn {
  display: inline-block;
  padding: 1rem 2.25rem;
  font-size: 1.1rem;
  font-weight: 600;
  text-decoration: none;
  color: #ffffff;
  background: linear-gradient(180deg, var(--accent-strong), var(--accent));
  border-radius: 12px;
  box-shadow: var(--shadow);
  transition: transform 0.15s ease, filter 0.15s ease, box-shadow 0.15s ease;
}

.download-btn:hover,
.download-btn:focus-visible {
  transform: translateY(-2px);
  filter: brightness(1.08);
  outline: none;
}

.download-btn:active {
  transform: translateY(0);
  filter: brightness(0.95);
}

.hint {
  color: var(--muted);
  font-size: 0.9rem;
  margin: 0;
}

.hint code {
  font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
  background: var(--card);
  padding: 0.1rem 0.4rem;
  border-radius: 4px;
  font-size: 0.85rem;
}

footer {
  margin-top: 3rem;
  color: var(--muted);
  font-size: 0.85rem;
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
  justify-content: center;
}

footer a {
  color: var(--muted);
  text-decoration: none;
  border-bottom: 1px dotted currentColor;
}

footer a:hover,
footer a:focus-visible {
  color: var(--fg);
  outline: none;
}

@media (max-width: 480px) {
  h1 { font-size: 2rem; }
  .tagline { font-size: 1rem; margin-bottom: 2rem; }
  .logo { width: 96px; height: 96px; }
  .download-btn { padding: 0.9rem 1.8rem; font-size: 1rem; }
}
```

- [ ] **Step 2: Open the page in a browser manually**

Run: `xdg-open site/index.html` (or open the file directly).

Verify visually:
- Logo centered at the top
- Title "MailStore Linux" large
- Download button prominent, hoverable
- Footer links at the bottom
- Toggle OS dark/light mode — both palettes should look reasonable

- [ ] **Step 3: Commit**

```bash
git add site/style.css
git commit -m "feat(site): add landing page styles with light+dark mode"
```

---

## Task 4: Write `site/README.md`

**Files:**
- Create: `site/README.md`

- [ ] **Step 1: Create the file**

```markdown
# site/

Static landing page for MailStore Linux, published at
<https://schengatto.github.io/mailstore-linux/>.

## Contents

- `index.html` — page markup
- `style.css` — styles (dark + light mode via `prefers-color-scheme`)
- `icon.svg` — app icon, copied from `../packaging/icons/mailstore.svg`

No build step. The directory is served as-is by GitHub Pages.

## Deployment

Deployed automatically by `.github/workflows/deploy-pages.yml` on every push
to `main` that touches `site/**` or that workflow file.

## One-time activation

After the first merge to `main`:

1. Go to **Settings → Pages** on GitHub
2. Under **Source**, select **GitHub Actions**

The next workflow run will publish the site.

## Download link

The "Scarica AppImage" button points to the fixed `latest` release asset
produced by `.github/workflows/build-appimage.yml`:

```
https://github.com/Schengatto/mailstore-linux/releases/download/latest/MailStoreLinux-latest-x86_64.AppImage
```

The release is a prerelease with `make_latest: false`, so it does not
shadow any future tagged releases.
```

- [ ] **Step 2: Commit**

```bash
git add site/README.md
git commit -m "docs(site): add contributor note for Pages activation"
```

---

## Task 5: Write `.github/workflows/deploy-pages.yml`

**Why before `build-appimage`:** Smaller surface, easier to validate first. Also the deploy workflow can be tested independently by pushing a `site/` change.

**Files:**
- Create: `.github/workflows/deploy-pages.yml`

- [ ] **Step 1: Create the file**

```yaml
name: Deploy Pages

on:
  push:
    branches: [main]
    paths:
      - 'site/**'
      - '.github/workflows/deploy-pages.yml'
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  deploy:
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure Pages
        uses: actions/configure-pages@v5

      - name: Upload artifact
        uses: actions/upload-pages-artifact@v3
        with:
          path: site

      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
```

- [ ] **Step 2: Validate YAML syntax**

```bash
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/deploy-pages.yml'))" && echo OK
```

Expected: `OK`.

- [ ] **Step 3: Commit**

```bash
git add .github/workflows/deploy-pages.yml
git commit -m "ci: add GitHub Pages deploy workflow for site/"
```

---

## Task 6: Write `.github/workflows/build-appimage.yml`

**Files:**
- Create: `.github/workflows/build-appimage.yml`

- [ ] **Step 1: Create the file**

```yaml
name: Build AppImage

on:
  push:
    branches: [main]
    paths:
      - 'mailstore-electron/**'
      - '.github/workflows/build-appimage.yml'
  workflow_dispatch:

permissions:
  contents: write

concurrency:
  group: build-appimage
  cancel-in-progress: true

jobs:
  build:
    runs-on: ubuntu-22.04
    defaults:
      run:
        working-directory: mailstore-electron
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: '22'
          cache: 'npm'
          cache-dependency-path: mailstore-electron/package-lock.json

      - name: Install dependencies
        run: npm ci

      - name: Build (main + renderer)
        run: npm run build

      - name: Package AppImage
        run: npm run package

      - name: Rename AppImage to stable filename
        run: |
          set -euo pipefail
          shopt -s nullglob
          files=(release/*.AppImage)
          if [ ${#files[@]} -eq 0 ]; then
            echo "No AppImage produced in release/" >&2
            exit 1
          fi
          if [ ${#files[@]} -gt 1 ]; then
            echo "Expected exactly one AppImage, got: ${files[*]}" >&2
            exit 1
          fi
          mv "${files[0]}" release/MailStoreLinux-latest-x86_64.AppImage
          ls -la release/MailStoreLinux-latest-x86_64.AppImage

      - name: Publish to 'latest' release
        uses: softprops/action-gh-release@v2
        with:
          tag_name: latest
          name: "Latest build (main)"
          body: |
            Automated rolling build from `main`.

            - Commit: ${{ github.sha }}
            - Built: ${{ github.event.head_commit.timestamp }}
            - Workflow: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}

            Always contains the most recent `main` build. For stable tagged releases (if any), see the Releases list.
          files: mailstore-electron/release/MailStoreLinux-latest-x86_64.AppImage
          prerelease: true
          make_latest: 'false'
```

Note: the `files:` path in the `softprops/action-gh-release` step is repo-relative (not affected by `defaults.run.working-directory`), which is why it uses the full `mailstore-electron/release/...` path.

- [ ] **Step 2: Validate YAML syntax**

```bash
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/build-appimage.yml'))" && echo OK
```

Expected: `OK`.

- [ ] **Step 3: Dry-run the rename logic locally (optional sanity check)**

```bash
mkdir -p /tmp/rename-test/release
touch /tmp/rename-test/release/FooApp-1.2.3.AppImage
(cd /tmp/rename-test && bash -c '
  set -euo pipefail
  shopt -s nullglob
  files=(release/*.AppImage)
  [ ${#files[@]} -eq 1 ] || { echo fail; exit 1; }
  mv "${files[0]}" release/MailStoreLinux-latest-x86_64.AppImage
  ls release/
')
rm -rf /tmp/rename-test
```

Expected: output contains `MailStoreLinux-latest-x86_64.AppImage`.

- [ ] **Step 4: Commit**

```bash
git add .github/workflows/build-appimage.yml
git commit -m "ci: add AppImage build workflow publishing to 'latest' release"
```

---

## Task 7: Post-merge manual verification checklist

This task is **not executable in a plan run** — it's the acceptance criteria the human owner runs after merging. Include it in the plan so it isn't forgotten.

- [ ] **Step 1: Enable GitHub Pages**

Navigate to Settings → Pages on the repo and set **Source: GitHub Actions**. Save.

- [ ] **Step 2: Trigger `Build AppImage` manually**

Go to Actions → "Build AppImage" → "Run workflow" on `main`. First run is manual because the merge PR may not have touched `mailstore-electron/**` (the path filter won't trigger it automatically).

Expected outcome:
- Job completes green
- A release tagged `latest` exists with `MailStoreLinux-latest-x86_64.AppImage` attached
- The release is marked as prerelease and does NOT hold the "Latest" badge

- [ ] **Step 3: Trigger `Deploy Pages` manually**

Actions → "Deploy Pages" → "Run workflow" on `main`.

Expected outcome:
- Job completes green
- The workflow output shows a `page_url` like `https://schengatto.github.io/mailstore-linux/`

- [ ] **Step 4: Visit the live page**

Open `https://schengatto.github.io/mailstore-linux/`. Verify:
- Layout matches local preview
- Logo, title, tagline render
- Download button is prominent

- [ ] **Step 5: Click the download button**

Expected: AppImage downloads (~100–200 MB).

- [ ] **Step 6: Smoke-test the AppImage**

```bash
chmod +x MailStoreLinux-latest-x86_64.AppImage
./MailStoreLinux-latest-x86_64.AppImage
```

Expected: app window opens. Close it. Done.

---

## Coverage check (self-review)

Spec sections → plan tasks:

| Spec § | Requirement | Task |
|---|---|---|
| 3 | Repository layout additions | Tasks 1–6 |
| 4 | `build-appimage.yml` workflow | Task 6 |
| 5 | `deploy-pages.yml` workflow | Task 5 |
| 6 | `site/index.html` | Task 2 |
| 6 | `site/style.css` | Task 3 |
| 6 | `site/icon.svg` | Task 1 |
| 6 | `site/README.md` | Task 4 |
| 7 | Error handling (rename guard, etc.) | Task 6 step 1 (set -euo pipefail, count check) |
| 8 | Testing strategy (first e2e run) | Task 7 |
| 9 | Rollout (enable Pages, manual dispatch) | Task 7 |

No gaps. No placeholders. Filename `MailStoreLinux-latest-x86_64.AppImage` used consistently across Task 2 (HTML href), Task 4 (README), and Task 6 (rename + files:).

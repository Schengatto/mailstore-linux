# GitHub Pages + AppImage CI pipeline — design

**Date:** 2026-04-11
**Status:** Draft
**Owner:** Schengatto

## 1. Goal

On every push to `main`, automatically build an AppImage of the Electron app and publish it as a downloadable artifact via a small static landing page hosted on GitHub Pages. The approach mirrors the pattern used in [git-smith](https://schengatto.github.io/git-smith/): one prominent download button, rolling "latest" build, no versioning UI.

## 2. Constraints and decisions

Decisions locked in during brainstorming:

1. **Rolling "latest" only** — a single AppImage, always overwritten. No per-commit history, no multi-version list.
2. **GitHub Releases as storage** — the AppImage is attached to a fixed release tagged `latest`. GitHub Pages hosts only HTML/CSS/SVG (the binary would risk exceeding Pages' per-file limits).
3. **Minimal landing page** — project name, tagline, app icon, single download button, footer with GitHub link. No screenshots, no feature list, no build metadata on the page.
4. **Italian copy** — consistent with the app's Italian-first UI.
5. **App icon only, no screenshot** — reuses `packaging/icons/mailstore.svg`.
6. **Two separate workflows** — build and deploy are independent. Changes to `site/` do not trigger a ~5-minute Electron rebuild; changes to Electron sources do not redeploy the site.

Out of scope:
- Code signing / notarization (AppImage on Linux doesn't require it).
- Windows/macOS builds.
- Python prototype AppImage (existing `packaging/appimage/build.sh` is unchanged).
- Auto-update inside the app.

## 3. Repository layout additions

```
.github/workflows/
├── ci.yml                (existing, unchanged — Python tests)
├── build-appimage.yml    (new)
└── deploy-pages.yml      (new)

site/                     (new directory)
├── index.html
├── style.css
├── icon.svg              (copied from packaging/icons/mailstore.svg)
└── README.md             (contributor note about Pages activation)
```

## 4. Workflow: `build-appimage.yml`

### Trigger

```yaml
on:
  push:
    branches: [main]
    paths:
      - 'mailstore-electron/**'
      - '.github/workflows/build-appimage.yml'
  workflow_dispatch:
```

The include-only `paths` filter means pushes that don't touch `mailstore-electron/**` or this workflow file are ignored — no CI minutes spent rebuilding the AppImage for doc edits, site tweaks, or Python-prototype changes.

### Permissions

```yaml
permissions:
  contents: write
```

Needed to create/update the `latest` release.

### Concurrency

```yaml
concurrency:
  group: build-appimage
  cancel-in-progress: true
```

Rapid pushes cancel older in-flight builds — only the newest commit's artifact matters.

### Job: `build`

Runner: `ubuntu-22.04`.

Steps:
1. `actions/checkout@v4`
2. `actions/setup-node@v4` with `node-version: '22'` and `cache: 'npm'`, `cache-dependency-path: mailstore-electron/package-lock.json`
3. `npm ci` in `mailstore-electron/`
4. `npm run build` (compiles main + renderer via `tsc && vite build`)
5. `npm run package` (runs electron-builder; output lands in `mailstore-electron/release/`)
6. **Rename** the produced AppImage to a stable filename:
   ```bash
   mv mailstore-electron/release/*.AppImage \
      mailstore-electron/release/MailStoreLinux-latest-x86_64.AppImage
   ```
   The stable filename is what the landing page links to.
7. **Publish to release** via `softprops/action-gh-release@v2`:
   ```yaml
   - uses: softprops/action-gh-release@v2
     with:
       tag_name: latest
       name: "Latest build (main)"
       body: |
         Automated build from `main`.
         Commit: ${{ github.sha }}
         Built: ${{ github.event.head_commit.timestamp }}
       files: mailstore-electron/release/MailStoreLinux-latest-x86_64.AppImage
       prerelease: true
       make_latest: 'false'
   ```
   The action moves the `latest` tag to the new commit automatically and replaces the attached asset.

### Why `make_latest: false`

Prevents this rolling artifact from stealing the "Latest" badge on the Releases page if the project later adopts semver-tagged proper releases.

## 5. Workflow: `deploy-pages.yml`

### Trigger

```yaml
on:
  push:
    branches: [main]
    paths:
      - 'site/**'
      - '.github/workflows/deploy-pages.yml'
  workflow_dispatch:
```

### Permissions

```yaml
permissions:
  contents: read
  pages: write
  id-token: write
```

Standard set for `actions/deploy-pages@v4`.

### Concurrency

```yaml
concurrency:
  group: pages
  cancel-in-progress: false
```

Per GitHub's recommendation for Pages deployments: don't cancel in-flight deploys.

### Job: `deploy`

Runner: `ubuntu-latest`. Uses the `github-pages` environment (required by `deploy-pages@v4`).

Steps:
1. `actions/checkout@v4`
2. `actions/configure-pages@v5`
3. `actions/upload-pages-artifact@v3` with `path: site`
4. `actions/deploy-pages@v4`

### One-time manual setup

Settings → Pages → **Source: GitHub Actions**. Documented in `site/README.md`.

## 6. The landing page

### `site/index.html`

Semantic HTML5, `lang="it"`, single viewport meta, link to `style.css`, inline favicon reference to `icon.svg`.

Structure:

```html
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
  <p class="hint">Ultima build da <code>main</code> · Linux x86_64</p>
</main>

<footer>
  <a href="https://github.com/Schengatto/mailstore-linux">Codice sorgente</a>
  <span>·</span>
  <a href="https://github.com/Schengatto/mailstore-linux/blob/main/mailstore/resources/GUIDA.md">Guida utente</a>
  <span>·</span>
  <span>GPL-3.0</span>
</footer>
```

### `site/style.css`

Targeted at ~80–120 lines. Key properties:

- `*, *::before, *::after { box-sizing: border-box }` and sensible reset
- System font stack: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Ubuntu, sans-serif`
- Default dark palette; `@media (prefers-color-scheme: light)` overrides
- Body: `min-height: 100vh`, flex column, `justify-content: center`, `align-items: center`, max content width 560px
- `.logo` at 128px
- `h1` large (2.5rem), `.tagline` muted
- `.download-btn`: block-level, padding ~1rem 2rem, bold, subtle gradient background, soft box-shadow, border-radius 12px, hover brightens + lifts (translateY(-2px))
- `.hint` small, muted, monospace `code`
- `footer`: small, spaced links, dimmed

No JavaScript. No web fonts. No build step.

### `site/icon.svg`

Verbatim copy of `packaging/icons/mailstore.svg`. Not symlinked, not referenced by path: GitHub Pages only serves files under the deployed directory, so the asset must physically live under `site/`. If the source icon ever changes, the copy is updated manually (YAGNI — adding a sync step to the workflow is premature).

### `site/README.md`

One-paragraph contributor note:
- What lives in this directory (static site deployed to GitHub Pages).
- How it's deployed (`.github/workflows/deploy-pages.yml` on push).
- One-time activation: Settings → Pages → Source: GitHub Actions.

## 7. Error handling and failure modes

| Failure | Effect | Mitigation |
|---|---|---|
| `npm ci` or build fails | Workflow fails; previous `latest` release unchanged | Standard CI failure notification; developer fixes and repushes |
| electron-builder produces unexpected filename | Rename step fails | Rename uses glob `*.AppImage`; if zero/multiple matches, shell fails the job explicitly |
| `softprops/action-gh-release` can't update release | Workflow fails; previous asset unchanged | `contents: write` permission is granted; the action is idempotent w.r.t. tag movement |
| Pages deploy fails | Site shows previous version | `deploy-pages@v4` is atomic; concurrency group prevents partial deploys |
| User pushes to `main` before Pages is activated | Deploy job fails on first run | Documented in `site/README.md`; one-time fix |

## 8. Testing strategy

This is infrastructure code (YAML + static HTML/CSS). No unit tests. Validation:

1. **Local HTML/CSS check** — open `site/index.html` in a browser, verify layout in both light and dark mode, verify the download link format is correct.
2. **Workflow syntax check** — `actionlint` (optional, can be run locally).
3. **First end-to-end run** — first push to `main` after merge serves as the integration test. Verify:
   - `build-appimage` run produces `MailStoreLinux-latest-x86_64.AppImage` and attaches it to the `latest` release.
   - `deploy-pages` run publishes `site/` and the URL resolves.
   - The download button on the live page downloads a working AppImage.
4. **AppImage smoke test** — download from the live link, `chmod +x`, run, verify the app launches. Manual, one-time after first deploy.

## 9. Rollout

Single PR containing:
1. `.github/workflows/build-appimage.yml`
2. `.github/workflows/deploy-pages.yml`
3. `site/index.html`, `site/style.css`, `site/icon.svg`, `site/README.md`

After merge:
1. Enable Pages (Settings → Pages → Source: GitHub Actions) — one-time manual step.
2. Manually trigger `build-appimage` via `workflow_dispatch` (the first push may not touch `mailstore-electron/**`).
3. Verify the site at `https://schengatto.github.io/mailstore-linux/` and that the download button works.

## 10. Open questions

None. All decisions are locked.

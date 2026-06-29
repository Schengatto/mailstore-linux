# Release pipeline: `.deb` + `.exe` + public download page

Date: 2026-06-29
Status: approved

## Goal

The CI pipeline must produce both a Linux `.deb` and a Windows `.exe` of the app
(alongside the existing portable AppImage), publish all artifacts to a public
GitHub Release, and surface the download links on the public GitHub Pages site.
The README is rewritten (English) to explain what the program is and how to
download, run, and configure it.

## Decisions

- **Base branch:** `fix/audit-security-data-integrity` fast-forward-merged into
  `main` first, so the pipeline builds the hardened codebase (Electron CI,
  `better-sqlite3 ^12`, security fixes). Done.
- **Linux artifacts:** `.deb` **and** AppImage (keep the portable option).
- **Windows artifact:** **portable** `.exe` (single file, no install — matches the
  product's portable identity).
- **README language:** English.
- **Where the links live:** the GitHub Pages site (`site/index.html`), pointing at
  the assets of the rolling `latest` GitHub Release.

## Architecture

Native module `better-sqlite3` cannot be cross-compiled, so each OS builds on its
own runner. Workflow `release.yml` (renamed from `build-appimage.yml`) has three
jobs:

1. **`linux`** (`ubuntu-22.04`): `npm ci` → `npm run build` → `npm run package`
   (electron-builder produces `.AppImage` + `.deb`) → repack the AppImage with the
   FUSE-less runtime (existing logic, preserved verbatim) → rename the `.deb` to a
   stable name → `actions/upload-artifact`.
2. **`windows`** (`windows-latest`, `shell: bash`): `npm ci` → `npm run build` →
   `npm run package` (electron-builder produces the portable `.exe`) → rename the
   `.exe` to a stable name → `actions/upload-artifact`.
3. **`release`** (`needs: [linux, windows]`): `actions/download-artifact` → a
   single `softprops/action-gh-release@v2` publishing all three files to tag
   `latest`. One publisher avoids the race of two jobs writing the same release.

Triggers unchanged: push to `main` on `mailstore-electron/**` and the workflow
file, plus `workflow_dispatch`. `permissions: contents: write`.
`concurrency: { group: release, cancel-in-progress: true }`.

### Stable artifact names (site links must match exactly)

- `MailStoreLinux-latest-x64.exe`
- `MailStoreLinux-latest-amd64.deb`
- `MailStoreLinux-latest-x86_64.AppImage` (unchanged)

Names are forced by renaming the electron-builder output in the workflow
(deterministic; no dependence on electron-builder's `${arch}`/`${ext}` tokens).

## `electron-builder.yml` changes

```yaml
linux:
  target: [AppImage, deb]
  category: Office
win:
  target: portable
```

No custom icon: none exists today, the AppImage already builds with the default
Electron icon, and `.deb`/`.exe` use the same icon resolution.

## `site/index.html` changes

- Three download buttons — Windows `.exe` (primary), Linux `.deb`, Linux AppImage
  — linking to the `latest` release assets above.
- Fix the broken "Guida utente" footer link
  (`mailstore/resources/GUIDA.md` → `mailstore-electron/resources/GUIDA.md`).
- Update the `<meta name="description">` (currently AppImage-only).
- Minimal CSS for a secondary-button style.

## `README.md` rewrite (English)

Sections: what it is → **Download** (3 artifacts + Pages link) → **Run** (per OS:
Windows double-click; `.deb` via `apt`/`dpkg`; AppImage `chmod +x`) →
**Configure** (add a read-only IMAP account, the relocatable `data/` folder,
optional master password — accurate crypto: AES-256-GCM + scrypt, plaintext by
default) → **Development** (existing setup/build/test) → Repository layout →
License.

Fix the inaccurate crypto claim (README currently says Argon2id + XChaCha20).

## Verification

- Local (this box runs them): `npm run lint`, `npm run typecheck`, `npm test`
  (expect 139 passing), `npm run build`. These changes touch no application logic,
  so the suite is a regression guard, not new coverage.
- No unit-testable logic is added (YAML / HTML / Markdown / electron-builder
  config), so no new vitest tests.
- Cross-platform packaging (`.deb`/`.exe`) is **not** buildable locally (no MSVC on
  this box to rebuild `better-sqlite3`); it is verified by CI on push, which stays
  gated on the user's explicit go-ahead.

## Out of scope

macOS build; NSIS installer; auto-update; custom app icon; the deferred
snake_case→camelCase IPC type refactor.

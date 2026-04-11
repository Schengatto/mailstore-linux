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

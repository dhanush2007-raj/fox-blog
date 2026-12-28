# Security Policy

## Built-In Security Controls

Fox Blog enforces defense-in-depth defaults across public and authenticated routes:

- **Strict HTTP Headers:** `Content-Security-Policy` (`default-src 'none'` on public and dashboard routes, with `media-src 'self' https:` for `<video>`/`<audio>`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin`, and `Permissions-Policy`.
- **HTML & CSS Sanitization:** All rendered Markdown passes through `nh3` with an explicit tag/attribute/URL-scheme allowlist; custom CSS strips `</style>` breakouts, `@import`, and script URLs; JSON-LD escapes `</`.
- **Safe File Uploads:** Extension allowlist blocks `.html`, `.svg`, and executables; images and videos are served inline only for verified media MIME types, while datasets, archives, code files, and PDFs are served strictly with `Content-Disposition: attachment` and `nosniff`.
- **Authentication & CSRF:** Django password hashing (minimum 10 characters), sliding-window login rate limiting, `HttpOnly` + `SameSite=Lax` cookies (`Secure` + HSTS when `DJANGO_DEBUG=0`), and `Referrer-Policy: same-origin` on private/form routes for Chromium CSRF compatibility.
- **Cookie-Free Public Reading:** Public blog pages set zero cookies; daily unique views and dot Fox Nods use daily-rotated HMAC hashes without storing raw IP addresses.

## Self-Hosting Checklist

Before exposing a self-hosted instance to the public internet:

1. Set `DJANGO_DEBUG=0` and generate a strong unique `DJANGO_SECRET_KEY`.
2. Never run `manage.py seed_demo` on a public production server (it creates a local development demo account). Create your own admin with `manage.py createsuperuser` or `/signup/`.
3. Serve strictly behind HTTPS and set `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` to your exact domain.

## Reporting a Vulnerability

If you discover a security vulnerability in Fox Blog, please open a private security advisory on GitHub rather than posting exploit details in a public issue.

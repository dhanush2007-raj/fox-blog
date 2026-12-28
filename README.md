# Fox Blog

A minimal, multi-user Django blogging platform built for developers and everyday writers.

**Live instance:** https://fox-blog-nlxu.onrender.com/

> Note: The live demo runs on Render's free tier, so the first visit after 15 minutes of inactivity can take ~30–50 seconds to wake up.

---

## Features

- **Multi-user blogs out of the box:** Anyone can sign up (or start writing immediately at `/write/` and claim a handle on publish) to get their own `/@handle/` blog, archive, RSS, and Atom feeds.
- **Plain Markdown writing:** Server-rendered HTML with Pygments syntax-highlighted code blocks, tables, strikethrough, footnotes, and strict HTML sanitization via `nh3`.
- **Developer file & media sharing:** Upload images (`png`, `jpg`, `webp`, `gif`), short videos (`mp4`, `webm`), datasets (`csv`, `tsv`, `json`, `jsonl`, `parquet`), archives (`zip`, `tar`, `gz`), source code files, and PDFs—with ready-to-paste Markdown/HTML snippets and strict safe-download headers.
- **Discovery feed (`/discover/`):** Browse `Trending` (ranked by `log10(max(U, 1)) + S / (B * 86,400)` with `B = 3`), `Most recent`, `Random`, `Blogs`, and `Search`, with language filtering and `/discover/rss.xml`.
- **Lightweight themes & custom CSS:** 6 built-in light/dark presets (including **True OLED Black** at `#000000`), animated footer mark options, and sanitized custom CSS overrides.
- **Minimal dot Fox Nod & daily-hashed stats:** Cookie-free nod/un-nod toggle and daily unique view counters with zero third-party scripts on public pages.
- **Full data portability:** One-click Markdown archive export (`/dashboard/export/markdown.zip`) with YAML frontmatter and Markdown import.

---

## Quick Start (Local Development)

Requires Python 3.11+ and [`uv`](https://docs.astral.sh/uv/) (or standard `pip` + `venv`).

```bash
git clone https://github.com/dhanush2007-raj/fox-blog.git
cd fox-blog
uv sync
uv run python manage.py migrate
uv run python manage.py seed_demo   # optional: creates a local @fox demo blog
```

Run locally:

```bash
# Windows / Cross-platform (Waitress)
uv run waitress-serve --host=127.0.0.1 --port=8080 config.wsgi:application

# Or Django dev server
uv run python manage.py runserver 127.0.0.1:8080
```

Run the test suite:

```bash
uv run pytest -v
```

---

## Self-Hosting (PostgreSQL + WSGI)

Fox Blog uses local SQLite (`db.sqlite3` in WAL mode) by default and switches automatically to PostgreSQL whenever `DATABASE_URL` is set.

### Deploying on Render + Neon (or Any PaaS / VPS)

1. Provision a PostgreSQL database (for example on Neon, Supabase, or your own server) and copy its `DATABASE_URL`.
2. Deploy this repository with `bash build.sh` as the build command and Gunicorn as the start command (a ready-to-use `render.yaml` and `Procfile` are included):
   ```bash
   gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4
   ```
3. Set your environment variables (see below) and open your site over HTTPS.
4. For persistent file/dataset/video uploads on hosts with ephemeral disks, configure external object storage (such as S3-compatible storage / Cloudflare R2) or mount a persistent volume for `media/`.

---

## Environment Variables

| Variable | Required in Prod | Default (Dev) | Description |
| :--- | :--- | :--- | :--- |
| `DJANGO_DEBUG` | Yes (`0`) | `1` | Set to `0` in production to enforce HTTPS, HSTS, and Secure cookies. |
| `DJANGO_SECRET_KEY` | Yes | Dev-only fallback | Long random secret used for sessions, CSRF, and daily privacy hashes. |
| `DJANGO_ALLOWED_HOSTS` | Yes | `127.0.0.1,localhost` | Comma-separated hostnames (e.g. `yourdomain.com,.onrender.com`). |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | When using custom domain | *(empty)* | Comma-separated HTTPS origins (e.g. `https://yourdomain.com`). `RENDER_EXTERNAL_HOSTNAME` is added automatically on Render. |
| `DATABASE_URL` | Recommended | Local SQLite | PostgreSQL connection URL (`postgresql://user:pass@host/db?sslmode=require`). |
| `FOX_MAINTAINER_NAME` | No | `Dhanush Raj` | Maintainer credit shown in the platform footer and legal pages. |
| `FOX_MAX_UPLOAD_MB` | No | `15` | Per-file upload size limit in megabytes. |

---

## Security

See [SECURITY.md](SECURITY.md) for the Content Security Policy, upload allowlist, CSRF hardening, and vulnerability reporting instructions.

## License

MIT — see [LICENSE](LICENSE).

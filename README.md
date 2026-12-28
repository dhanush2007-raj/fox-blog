# Fox Blog (^•ᴥ•^)

A minimal Django blogging platform for developers and everyday writers — built and maintained by Dhanush Raj.

## Local Setup (SQLite)

```powershell
uv sync
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run waitress-serve --host=127.0.0.1 --port=8080 config.wsgi:application
```

Run tests:

```powershell
uv run pytest -v
```

## Deploy Live for Free (Render + Neon PostgreSQL)

1. Create a free PostgreSQL database at [neon.com](https://neon.com/) (1 GB free) and copy its `DATABASE_URL` (`postgresql://...?sslmode=require`).
2. Create a new **Blueprint** (or Web Service) on [render.com](https://render.com/) connected to this repository (`render.yaml` configures `bash build.sh`, Gunicorn, `/healthz/`, and `DJANGO_SECRET_KEY` automatically).
3. Paste your Neon `DATABASE_URL` into Render Environment Variables and deploy.
4. Optional custom domain (e.g., `foxblog.dev`): add it in Render Custom Domains, point DNS via Cloudflare, and add your domain to `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` (e.g. `https://foxblog.dev`).

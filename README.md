# Fox Blog

A small, quiet blogging platform for writers and builders.

**Live site:** https://fox-blog-nlxu.onrender.com/

Fox Blog is a place to write in plain words, publish without noise, and own everything you make. Whether you are keeping a personal journal, sharing essays, or posting code, datasets, and demos—it stays simple and gets out of your way.

## What it does

- Write in Markdown and publish in seconds (or start writing right away at `/write/`)
- Share essays, code, datasets, archives, images, and short videos
- Built-in RSS and Atom feeds, plus a shared Discovery feed
- Simple themes (including True OLED Black) and custom CSS
- Export all your posts and drafts as plain Markdown anytime

## Run locally

Requires Python 3.11+ and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/dhanush2007-raj/fox-blog.git
cd fox-blog
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

Run tests with `uv run pytest`.

## Self-hosting

Fox Blog uses SQLite locally and switches to PostgreSQL automatically when `DATABASE_URL` is set.

A ready-to-use `render.yaml`, `Procfile`, and `.env.example` are included for deploying on Render, Railway, or any server that runs Python. Security details live in [SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE).

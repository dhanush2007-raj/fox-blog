from __future__ import annotations

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from blogs.models import Blog, Post


class Command(BaseCommand):
    help = "Create a starter demo Fox Blog (@fox) and sample posts if none exist."

    def handle(self, *args, **options) -> None:
        User = get_user_model()
        user, created = User.objects.get_or_create(username="fox", defaults={"is_staff": True, "is_superuser": True})
        if created:
            user.set_password("fox-den-2026")
            user.save()

        blog, _ = Blog.objects.get_or_create(
            owner=user,
            defaults={
                "slug": "fox",
                "title": "Fox Blog",
                "tagline": "Notes, essays, and developer logs on Fox Blog.",
                "footer_text": "Built on Fox Blog.",
                "home_content": (
                    "Welcome to **Fox Blog** — a simple space for engineering notes, code, and datasets.\n\n"
                    "- Plain Markdown with syntax-highlighted code blocks, tables, and footnotes\n"
                    "- Attach datasets, ZIP archives, images, and short videos\n"
                    "- Built-in RSS, Atom, Sitemap, and Discovery feed"
                ),
                "nav_links": "Home|/\nBlog|/blog/\nAbout|/about/\nRSS|/rss.xml",
            },
        )

        if blog.posts.exists():
            self.stdout.write(self.style.SUCCESS(f"Demo blog @{blog.slug} already has posts."))
            return

        now = timezone.now()
        starters = [
            {
                "title": "Welcome to Fox Blog",
                "slug": "welcome-to-fox-blog",
                "tags": "meta, minimalism, blogging",
                "language": "en",
                "published_at": now - timedelta(hours=3),
                "is_pinned": True,
                "nods": 5,
                "content": (
                    "Most modern blogs load megabytes of JavaScript before showing a single sentence. "
                    "**Fox Blog** keeps things simple, quiet, and fast.\n\n"
                    "> Write in plain Markdown. Serve tiny HTML. Respect every reader's time and privacy.\n\n"
                    "### Built for durable writing\n\n"
                    "1. **Zero tracking scripts** — no third-party analytics or cookie banners.\n"
                    "2. **Zero public JavaScript** — strict Content Security Policy rules on reader pages.\n"
                    "3. **Full ownership** — export every post as plain Markdown anytime from your dashboard."
                ),
            },
            {
                "title": "Formatting, Code, and Typography Guide",
                "slug": "formatting-and-typography-guide",
                "tags": "markdown, typography, design",
                "language": "en",
                "published_at": now - timedelta(hours=14),
                "nods": 3,
                "content": (
                    "A quick reference for headings, ~~strikethrough~~, **bold**, *italics*, `inline_code()`, and footnotes[^1].\n\n"
                    "```python\n"
                    "def fox_greeting(name: str) -> str:\n"
                    '    return f"Hello {name} — fast, private, readable."\n'
                    "```\n\n"
                    "| Metric | Typical Heavy Blog | Fox Blog |\n"
                    "| :--- | :--- | :--- |\n"
                    "| Public JavaScript | 300 KB – 2 MB | 0 bytes |\n"
                    "| Tracking Cookies | 5 – 25 | 0 |\n"
                    "| Storage | Locked proprietary | SQLite / PostgreSQL + Markdown ZIP |\n\n"
                    "[^1]: Footnotes render cleanly without JavaScript."
                ),
            },
            {
                "title": "Why Tiny Web Pages Age Well",
                "slug": "why-tiny-web-pages-age-well",
                "tags": "web, simplicity, craft",
                "language": "en",
                "published_at": now - timedelta(days=1, hours=5),
                "nods": 2,
                "content": (
                    "Plain semantic HTML written twenty years ago still opens instantly today. "
                    "Short URLs, clean RSS feeds, and plain Markdown files outlive hype cycles."
                ),
            },
            {
                "title": "About",
                "slug": "about",
                "tags": "",
                "language": "en",
                "published_at": now - timedelta(days=2),
                "is_page": True,
                "show_in_discover": False,
                "content": (
                    "This is an example blog running on **Fox Blog** (Django + SQLite/PostgreSQL).\n\n"
                    "Subscribe via [RSS](/@fox/rss.xml) or [Atom](/@fox/atom.xml)."
                ),
            },
        ]
        for item in starters:
            Post.objects.create(blog=blog, **item)
        self.stdout.write(self.style.SUCCESS(f"Seeded demo blog @{blog.slug} with {len(starters)} entries (user: fox / fox-den-2026)."))

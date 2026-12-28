from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from blogs.models import Blog, Post


def _parse_dt(raw: str | None) -> datetime:
    if not raw:
        return timezone.now()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if timezone.is_naive(dt):
            return timezone.make_aware(dt, dt_timezone.utc)
        return dt
    except ValueError:
        return timezone.now()


class Command(BaseCommand):
    help = "Push a single blog (owner account, blog settings, and posts) from local db.sqlite3 into the active DATABASE_URL."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--slug", required=True, help="Blog handle/slug in local db.sqlite3 (e.g. dhanush-raj)")
        parser.add_argument(
            "--source",
            default=str(Path(settings.BASE_DIR) / "db.sqlite3"),
            help="Path to source SQLite file (default: ./db.sqlite3)",
        )
        parser.add_argument(
            "--superuser",
            action="store_true",
            help="Also grant staff/superuser access in the target database for /admin/.",
        )
        parser.add_argument(
            "--allow-sqlite-target",
            action="store_true",
            help="Allow pushing into a SQLite target database (used for automated tests).",
        )

    def handle(self, *args, **options) -> None:
        slug = options["slug"].strip()
        source_path = Path(options["source"]).resolve()
        if not source_path.exists():
            raise CommandError(f"Source SQLite file not found: {source_path}")

        if not options["allow_sqlite_target"] and not os.environ.get("DATABASE_URL", "").strip():
            raise CommandError("DATABASE_URL is not set. Set DATABASE_URL to your target PostgreSQL URL before running.")

        conn = sqlite3.connect(str(source_path))
        conn.row_factory = sqlite3.Row
        try:
            blog_row = conn.execute("SELECT * FROM blogs_blog WHERE slug = ?", (slug,)).fetchone()
            if blog_row is None:
                raise CommandError(f"Blog with slug '{slug}' not found in {source_path}")

            user_row = conn.execute("SELECT * FROM auth_user WHERE id = ?", (blog_row["owner_id"],)).fetchone()
            if user_row is None:
                raise CommandError(f"Owner user id={blog_row['owner_id']} not found in {source_path}")

            post_rows = conn.execute(
                "SELECT * FROM blogs_post WHERE blog_id = ? ORDER BY id ASC",
                (blog_row["id"],),
            ).fetchall()
        finally:
            conn.close()

        User = get_user_model()
        with transaction.atomic():
            user, user_created = User.objects.get_or_create(
                username=user_row["username"],
                defaults={
                    "email": user_row["email"] or "",
                    "first_name": user_row["first_name"] or "",
                    "last_name": user_row["last_name"] or "",
                    "is_active": bool(user_row["is_active"]),
                    "is_staff": bool(user_row["is_staff"]) or bool(options["superuser"]),
                    "is_superuser": bool(user_row["is_superuser"]) or bool(options["superuser"]),
                    "password": user_row["password"],
                },
            )
            if not user_created:
                user.password = user_row["password"]
                if options["superuser"]:
                    user.is_staff = True
                    user.is_superuser = True
                user.save(update_fields=["password", "is_staff", "is_superuser"])

            blog, blog_created = Blog.objects.update_or_create(
                owner=user,
                defaults={
                    "slug": blog_row["slug"],
                    "title": blog_row["title"],
                    "tagline": blog_row["tagline"],
                    "home_content": blog_row["home_content"],
                    "nav_links": blog_row["nav_links"],
                    "footer_text": blog_row["footer_text"],
                    "language": blog_row["language"],
                    "theme": blog_row["theme"],
                    "color_mode": blog_row["color_mode"],
                    "footer_fox_mark": blog_row["footer_fox_mark"],
                    "custom_css": blog_row["custom_css"],
                    "show_reading_time": bool(blog_row["show_reading_time"]),
                    "show_nods": bool(blog_row["show_nods"]),
                    "show_views": bool(blog_row["show_views"]),
                },
            )

            synced_posts = 0
            for p in post_rows:
                Post.objects.update_or_create(
                    blog=blog,
                    slug=p["slug"],
                    defaults={
                        "title": p["title"],
                        "content": p["content"],
                        "tags": p["tags"],
                        "language": p["language"],
                        "meta_description": p["meta_description"],
                        "canonical_url": p["canonical_url"],
                        "published_at": _parse_dt(p["published_at"]),
                        "is_page": bool(p["is_page"]),
                        "is_published": bool(p["is_published"]),
                        "is_pinned": bool(p["is_pinned"]),
                        "show_in_discover": bool(p["show_in_discover"]),
                    },
                )
                synced_posts += 1

        action_word = "Created" if blog_created else "Updated"
        self.stdout.write(
            self.style.SUCCESS(
                f"{action_word} blog /@{blog.slug}/ (owner: {user.username}) with {synced_posts} posts/pages."
            )
        )

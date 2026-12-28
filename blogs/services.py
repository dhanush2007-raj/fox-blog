from __future__ import annotations

import hashlib
import hmac
import io
import re
import secrets
import time
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone as dt_timezone
from email.utils import format_datetime
from typing import Iterable
from xml.sax.saxutils import escape

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import HttpRequest
from django.utils import timezone
from django.utils.text import slugify

from .markdown_utils import render_markdown
from .models import Attachment, Blog, BlogDailyHit, DailyHit, FoxNod, Post, RESERVED_BLOG_SLUGS

ALLOWED_UPLOAD_EXTENSIONS: dict[str, tuple[str, str]] = {
    # Inline-safe media
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".webp": ("image", "image/webp"),
    ".gif": ("image", "image/gif"),
    ".mp4": ("video", "video/mp4"),
    ".webm": ("video", "video/webm"),
    # Download-only developer datasets, archives, code, and docs (never executed inline)
    ".csv": ("dataset", "text/csv; charset=utf-8"),
    ".tsv": ("dataset", "text/tab-separated-values; charset=utf-8"),
    ".json": ("dataset", "application/json"),
    ".jsonl": ("dataset", "application/x-ndjson"),
    ".parquet": ("dataset", "application/octet-stream"),
    ".zip": ("archive", "application/zip"),
    ".gz": ("archive", "application/gzip"),
    ".tgz": ("archive", "application/gzip"),
    ".tar": ("archive", "application/x-tar"),
    ".py": ("code", "text/plain; charset=utf-8"),
    ".c": ("code", "text/plain; charset=utf-8"),
    ".cpp": ("code", "text/plain; charset=utf-8"),
    ".h": ("code", "text/plain; charset=utf-8"),
    ".rs": ("code", "text/plain; charset=utf-8"),
    ".go": ("code", "text/plain; charset=utf-8"),
    ".js": ("code", "text/plain; charset=utf-8"),
    ".ts": ("code", "text/plain; charset=utf-8"),
    ".sql": ("code", "text/plain; charset=utf-8"),
    ".sh": ("code", "text/plain; charset=utf-8"),
    ".yaml": ("code", "text/plain; charset=utf-8"),
    ".yml": ("code", "text/plain; charset=utf-8"),
    ".toml": ("code", "text/plain; charset=utf-8"),
    ".md": ("document", "text/plain; charset=utf-8"),
    ".txt": ("document", "text/plain; charset=utf-8"),
    ".pdf": ("document", "application/pdf"),
}

INLINE_SAFE_CATEGORIES = {"image", "video"}


def classify_and_validate_upload(filename: str, size_bytes: int) -> tuple[str, str, str]:
    """Return (safe_filename, category, safe_content_type) or raise ValueError."""
    raw_name = (filename or "").replace("\\", "/").split("/")[-1].strip()
    if not raw_name or "." not in raw_name:
        raise ValueError("File must have a valid extension.")

    max_bytes = getattr(settings, "FOX_MAX_UPLOAD_MB", 15) * 1024 * 1024
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        raise ValueError(f"File exceeds the {getattr(settings, 'FOX_MAX_UPLOAD_MB', 15)} MB upload limit.")

    lower = raw_name.lower()
    ext = "." + lower.rsplit(".", 1)[-1]
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext}'. Allowed: images (png/jpg/webp/gif), videos (mp4/webm), "
            "datasets (csv/tsv/json/jsonl/parquet), archives (zip/tar/gz), code files, and pdf/txt/md."
        )

    stem = raw_name.rsplit(".", 1)[0]
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-.")[:80] or "file"
    category, mime = ALLOWED_UPLOAD_EXTENSIONS[ext]
    return f"{safe_stem}{ext}", category, mime


class LoginRateLimiter:
    """In-memory sliding-window rate limiter for brute-force protection."""

    def __init__(self, max_attempts: int = 8, window_seconds: int = 300) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def _prune(self, key: str, now: float) -> list[float]:
        cutoff = now - self.window_seconds
        fresh = [t for t in self._attempts[key] if t > cutoff]
        self._attempts[key] = fresh
        return fresh

    def is_blocked(self, key: str) -> bool:
        return len(self._prune(key, time.time())) >= self.max_attempts

    def record_failure(self, key: str) -> None:
        now = time.time()
        self._prune(key, now)
        self._attempts[key].append(now)

    def reset(self, key: str) -> None:
        self._attempts.pop(key, None)


LOGIN_LIMITER = LoginRateLimiter()


def client_ip(request: HttpRequest) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
    return forwarded or request.META.get("REMOTE_ADDR", "0.0.0.0")


def privacy_visitor_hash(request: HttpRequest, scope: str) -> str:
    """Daily-salted one-way hash; zero IPs or cookies stored."""
    day = date.today().isoformat()
    ip = client_ip(request)
    ua = request.META.get("HTTP_USER_AGENT", "")
    msg = f"{day}:{scope}:{ip}:{ua}".encode("utf-8", errors="ignore")
    key = settings.SECRET_KEY.encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:24]


def make_nod_token(post_id: int) -> str:
    day = date.today().isoformat()
    msg = f"nod:{post_id}:{day}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:24]


def verify_nod_token(post_id: int, submitted: str) -> bool:
    if not submitted:
        return False
    return hmac.compare_digest(make_nod_token(post_id), submitted)


def toggle_fox_nod(post: Post, visitor_hash: str) -> bool:
    """Atomically toggle a post nod ON or OFF (un-nod) for today."""
    today = timezone.localdate()
    with transaction.atomic():
        deleted, _ = FoxNod.objects.filter(
            post=post,
            visitor_hash=visitor_hash,
            nod_date=today,
        ).delete()
        if deleted:
            Post.objects.filter(pk=post.pk, nods__gt=0).update(nods=F("nods") - 1)
            return False
        FoxNod.objects.create(post=post, visitor_hash=visitor_hash, nod_date=today)
        Post.objects.filter(pk=post.pk).update(nods=F("nods") + 1)
        return True


def has_nodded_today(post: Post, visitor_hash: str) -> bool:
    return FoxNod.objects.filter(
        post=post,
        visitor_hash=visitor_hash,
        nod_date=timezone.localdate(),
    ).exists()


def record_daily_hit(post: Post, visitor_hash: str) -> None:
    today = timezone.localdate()
    try:
        with transaction.atomic():
            DailyHit.objects.create(post=post, visitor_hash=visitor_hash, hit_date=today)
            Post.objects.filter(pk=post.pk).update(views=F("views") + 1)
    except IntegrityError:
        pass


def record_blog_home_hit(blog: Blog, visitor_hash: str) -> None:
    today = timezone.localdate()
    try:
        with transaction.atomic():
            BlogDailyHit.objects.create(blog=blog, visitor_hash=visitor_hash, hit_date=today)
            Blog.objects.filter(pk=blog.pk).update(home_views=F("home_views") + 1)
    except IntegrityError:
        pass


def unique_blog_slug(raw: str) -> str:
    base = slugify(raw)[:50] or f"fox-{secrets.token_hex(3)}"
    if base in RESERVED_BLOG_SLUGS:
        base = f"{base}-blog"
    candidate = base
    n = 2
    while Blog.objects.filter(slug=candidate).exists():
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def unique_post_slug(blog: Blog, raw: str, exclude_id: int | None = None) -> str:
    base = slugify(raw)[:100] or f"post-{secrets.token_hex(3)}"
    if base in {"blog", "rss.xml", "atom.xml", "feed"}:
        base = f"{base}-post"
    candidate = base
    n = 2
    while True:
        qs = Post.objects.filter(blog=blog, slug=candidate)
        if exclude_id is not None:
            qs = qs.exclude(pk=exclude_id)
        if not qs.exists():
            return candidate
        candidate = f"{base}-{n}"
        n += 1


def clean_tags(raw: str) -> str:
    seen: list[str] = []
    for item in (raw or "").split(","):
        tag = re.sub(r"[^a-z0-9\-_+ ]+", "", item.strip().lower()).strip()
        if tag and tag not in seen:
            seen.append(tag)
    return ", ".join(seen)


def human_time_ago(dt: datetime) -> str:
    """Format timestamps like Bear Discover: '1 day, 5 hours ago' or '17 hours, 53 minutes ago'."""
    now = timezone.now()
    target = dt if timezone.is_aware(dt) else timezone.make_aware(dt, dt_timezone.utc)
    delta = max(timedelta(0), now - target)
    total_minutes = int(delta.total_seconds() // 60)
    days, rem_min = divmod(total_minutes, 1440)
    hours, minutes = divmod(rem_min, 60)

    if days >= 30:
        months = days // 30
        unit = "month" if months == 1 else "months"
        return f"{months} {unit} ago"
    if days >= 1:
        d_unit = "day" if days == 1 else "days"
        if hours:
            h_unit = "hour" if hours == 1 else "hours"
            return f"{days} {d_unit}, {hours} {h_unit} ago"
        return f"{days} {d_unit} ago"
    if hours >= 1:
        h_unit = "hour" if hours == 1 else "hours"
        if minutes:
            m_unit = "minute" if minutes == 1 else "minutes"
            return f"{hours} {h_unit}, {minutes} {m_unit} ago"
        return f"{hours} {h_unit} ago"
    if minutes >= 1:
        m_unit = "minute" if minutes == 1 else "minutes"
        return f"{minutes} {m_unit} ago"
    return "just now"


def build_rss_xml(title: str, link: str, self_url: str, description: str, lang: str, posts: Iterable[Post], root_url: str) -> str:
    now_rfc = format_datetime(datetime.now(dt_timezone.utc))
    items: list[str] = []
    for p in list(posts)[:25]:
        item_url = f"{root_url.rstrip('/')}{p.get_absolute_url()}"
        pub = p.published_at
        if timezone.is_naive(pub):
            pub = timezone.make_aware(pub, dt_timezone.utc)
        html_body = render_markdown(p.content)
        cats = "".join(f"<category>{escape(t)}</category>" for t in p.tag_list())
        items.append(
            "  <item>\n"
            f"    <title>{escape(p.title)}</title>\n"
            f"    <link>{escape(item_url)}</link>\n"
            f"    <guid isPermaLink=\"true\">{escape(item_url)}</guid>\n"
            f"    <pubDate>{format_datetime(pub)}</pubDate>\n"
            f"    {cats}\n"
            f"    <description><![CDATA[{html_body.replace(']]>', ']]]]><![CDATA[>')}]]></description>\n"
            "  </item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "<channel>\n"
        f"  <title>{escape(title)}</title>\n"
        f"  <link>{escape(link)}</link>\n"
        f"  <atom:link href=\"{escape(self_url)}\" rel=\"self\" type=\"application/rss+xml\"/>\n"
        f"  <description>{escape(description)}</description>\n"
        f"  <language>{escape(lang)}</language>\n"
        f"  <lastBuildDate>{now_rfc}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n</channel>\n</rss>\n"
    )


def build_atom_xml(blog: Blog, posts: Iterable[Post], root_url: str) -> str:
    root = root_url.rstrip("/")
    blog_url = f"{root}/@{blog.slug}/"
    updated = datetime.now(dt_timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries: list[str] = []
    for p in list(posts)[:25]:
        item_url = f"{root}{p.get_absolute_url()}"
        pub = p.published_at
        if timezone.is_naive(pub):
            pub = timezone.make_aware(pub, dt_timezone.utc)
        entries.append(
            "  <entry>\n"
            f"    <title>{escape(p.title)}</title>\n"
            f"    <link href=\"{escape(item_url)}\"/>\n"
            f"    <id>{escape(item_url)}</id>\n"
            f"    <updated>{pub.strftime('%Y-%m-%dT%H:%M:%SZ')}</updated>\n"
            f"    <content type=\"html\">{escape(render_markdown(p.content))}</content>\n"
            "  </entry>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"  <title>{escape(blog.title)}</title>\n"
        f"  <subtitle>{escape(blog.tagline)}</subtitle>\n"
        f"  <link href=\"{escape(blog_url)}atom.xml\" rel=\"self\"/>\n"
        f"  <link href=\"{escape(blog_url)}\"/>\n"
        f"  <id>{escape(blog_url)}</id>\n"
        f"  <updated>{updated}</updated>\n"
        f"  <author><name>{escape(blog.owner.username)}</name></author>\n"
        + "\n".join(entries)
        + "\n</feed>\n"
    )


def build_sitemap_xml(blogs: Iterable[Blog], posts: Iterable[Post], root_url: str) -> str:
    root = root_url.rstrip("/")
    urls = [
        f"  <url><loc>{escape(root)}/</loc></url>",
        f"  <url><loc>{escape(root)}/discover/</loc></url>",
    ]
    for b in blogs:
        urls.append(f"  <url><loc>{escape(root)}/@{escape(b.slug)}/</loc></url>")
    for p in posts:
        urls.append(
            f"  <url><loc>{escape(root)}{escape(p.get_absolute_url())}</loc>"
            f"<lastmod>{p.published_at.strftime('%Y-%m-%d')}</lastmod></url>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )


def build_markdown_zip(blog: Blog) -> bytes:
    """Export the user's entire blog (home, posts, pages, drafts, and CSS) into a clean .zip archive."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("home.md", (blog.home_content or "") + "\n")
        if blog.custom_css.strip():
            zf.writestr("custom.css", blog.custom_css.strip() + "\n")
        for p in blog.posts.all().order_by("-published_at"):
            safe_title = p.title.replace('"', '\\"')
            safe_desc = p.meta_description.replace('"', '\\"')
            frontmatter = (
                "---\n"
                f'title: "{safe_title}"\n'
                f"slug: {p.slug}\n"
                f"published_date: {p.published_at.strftime('%Y-%m-%d')}\n"
                f"tags: {p.tags}\n"
                f"language: {p.language}\n"
                f'meta_description: "{safe_desc}"\n'
                f"is_page: {'true' if p.is_page else 'false'}\n"
                f"is_published: {'true' if p.is_published else 'false'}\n"
                f"show_in_discover: {'true' if p.show_in_discover else 'false'}\n"
                "---\n\n"
            )
            folder = "pages" if p.is_page else ("posts" if p.is_published else "drafts")
            zf.writestr(f"{folder}/{p.slug}.md", frontmatter + (p.content or "") + "\n")
    return buf.getvalue()

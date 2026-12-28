from __future__ import annotations

import math
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

RESERVED_BLOG_SLUGS = {
    "admin", "discover", "dashboard", "login", "logout", "signup",
    "healthz", "static", "robots.txt", "sitemap.xml", "rss.xml",
    "atom.xml", "nod", "blog", "feed",
}

DISCOVER_EPOCH = datetime(2020, 1, 1, 0, 0, 0, tzinfo=dt_timezone.utc)
DISCOVER_BUOYANCY = 3.0


def validate_blog_slug(value: str) -> None:
    if value.lower() in RESERVED_BLOG_SLUGS:
        raise ValidationError(f"'{value}' is reserved and cannot be used as a blog handle.")


class Blog(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blog",
    )
    slug = models.SlugField(max_length=60, unique=True, validators=[validate_blog_slug])
    title = models.CharField(max_length=80, default="Fox Blog")
    tagline = models.CharField(max_length=200, blank=True, default="Personal notes and projects.")
    home_content = models.TextField(
        blank=True,
        default="Welcome to my blog.",
    )
    nav_links = models.TextField(
        blank=True,
        default="Home|/\nBlog|/blog/\nRSS|/rss.xml",
    )
    footer_text = models.CharField(
        max_length=240,
        blank=True,
        default="Built on Fox Blog.",
    )
    language = models.CharField(max_length=12, default="en")
    theme = models.CharField(max_length=20, default="fox")
    color_mode = models.CharField(max_length=10, default="auto")
    footer_fox_mark = models.CharField(max_length=16, default="^•ᴥ•^")
    custom_css = models.TextField(blank=True, default="")
    show_reading_time = models.BooleanField(default=True)
    show_nods = models.BooleanField(default=True)
    show_views = models.BooleanField(default=False)
    home_views = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slug"]

    def __str__(self) -> str:
        return f"{self.title} (@{self.slug})"

    def parsed_nav_links(self) -> list[tuple[str, str]]:
        base = f"/@{self.slug}"
        links: list[tuple[str, str]] = []
        for raw_line in (self.nav_links or "").splitlines():
            line = raw_line.strip()
            if not line or "|" not in line:
                continue
            label, target = line.split("|", 1)
            label, target = label.strip(), target.strip()
            if not label or not target:
                continue
            if target.startswith(("http://", "https://")):
                links.append((label, target))
            elif target == "/":
                links.append((label, f"{base}/"))
            elif target.startswith("/@"):
                links.append((label, target))
            elif target.startswith("/"):
                links.append((label, f"{base}{target}"))
        return links


class Post(models.Model):
    blog = models.ForeignKey(Blog, on_delete=models.CASCADE, related_name="posts")
    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=120)
    content = models.TextField(blank=True, default="")
    tags = models.CharField(max_length=240, blank=True, default="")
    language = models.CharField(max_length=12, default="en")
    meta_description = models.CharField(max_length=240, blank=True, default="")
    canonical_url = models.URLField(blank=True, default="")
    published_at = models.DateTimeField(default=timezone.now)
    is_page = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    is_pinned = models.BooleanField(default=False)
    show_in_discover = models.BooleanField(default=True)
    views = models.PositiveIntegerField(default=0)
    nods = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_pinned", "-published_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["blog", "slug"], name="unique_post_slug_per_blog"),
        ]

    def __str__(self) -> str:
        return f"{self.title} (@{self.blog.slug})"

    def tag_list(self) -> list[str]:
        seen: list[str] = []
        for item in (self.tags or "").split(","):
            t = item.strip().lower()
            if t and t not in seen:
                seen.append(t)
        return seen

    def discover_score(self, buoyancy: float = DISCOVER_BUOYANCY) -> float:
        """Bear Blog transparent time-decay score: log10(max(U, 1)) + S / (B * 86400)."""
        upvotes = max(self.nods, 1)
        pub = self.published_at
        if timezone.is_naive(pub):
            pub = timezone.make_aware(pub, dt_timezone.utc)
        seconds_since_epoch = max(0.0, (pub - DISCOVER_EPOCH).total_seconds())
        return math.log10(upvotes) + (seconds_since_epoch / (buoyancy * 86400.0))

    def get_absolute_url(self) -> str:
        return f"/@{self.blog.slug}/{self.slug}/"


class FoxNod(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="fox_nods")
    visitor_hash = models.CharField(max_length=32)
    nod_date = models.DateField(default=timezone.localdate)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["post", "visitor_hash", "nod_date"],
                name="unique_daily_fox_nod",
            ),
        ]

    def __str__(self) -> str:
        return f"Nod on {self.post_id} ({self.nod_date})"


class DailyHit(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="daily_hits")
    visitor_hash = models.CharField(max_length=32)
    hit_date = models.DateField(default=timezone.localdate)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["post", "visitor_hash", "hit_date"],
                name="unique_daily_post_hit",
            ),
        ]

    def __str__(self) -> str:
        return f"Hit on {self.post_id} ({self.hit_date})"


class BlogDailyHit(models.Model):
    blog = models.ForeignKey(Blog, on_delete=models.CASCADE, related_name="blog_daily_hits")
    visitor_hash = models.CharField(max_length=32)
    hit_date = models.DateField(default=timezone.localdate)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["blog", "visitor_hash", "hit_date"],
                name="unique_daily_blog_home_hit",
            ),
        ]

    def __str__(self) -> str:
        return f"Home hit on {self.blog_id} ({self.hit_date})"


def attachment_upload_path(instance: "Attachment", filename: str) -> str:
    return f"uploads/{instance.blog.slug}/{filename}"


class Attachment(models.Model):
    """Developer assets & media: images, videos, datasets, code files, and ZIP archives."""

    CATEGORY_CHOICES = [
        ("image", "Image"),
        ("video", "Video"),
        ("dataset", "Dataset"),
        ("code", "Code"),
        ("archive", "Archive"),
        ("document", "Document"),
    ]

    blog = models.ForeignKey(Blog, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to=attachment_upload_path)
    original_name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="document")
    content_type = models.CharField(max_length=120, default="application/octet-stream")
    size_bytes = models.PositiveBigIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at", "-id"]

    def __str__(self) -> str:
        return f"{self.original_name} (@{self.blog.slug})"

    def human_size(self) -> str:
        size = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024.0 or unit == "GB":
                return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{self.size_bytes} B"

    def serve_url(self) -> str:
        return f"/files/{self.pk}/"

    def embed_snippet(self) -> str:
        url = self.serve_url()
        if self.category == "image":
            return f"![{self.original_name}]({url})"
        if self.category == "video":
            return f'<video controls preload="metadata" src="{url}"></video>'
        return f"[{self.original_name} ({self.human_size()})]({url})"


from __future__ import annotations

import io
import re
import zipfile
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

from blogs.markdown_utils import render_markdown
from blogs.models import Blog, Post
from blogs.services import LOGIN_LIMITER
from blogs.themes import sanitize_css

User = get_user_model()


@pytest.mark.django_db
def test_platform_home_security_headers_and_removed_copy():
    client = Client()
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.content.decode("utf-8")

    # Removed, Bear-clone & over-PR lines must not appear on main landing page
    assert "A privacy-first, no-nonsense, super-fast blogging platform" not in body
    assert "Automatic light & dark mode (plus 5 built-in themes and custom CSS)" not in body
    assert "one-click Markdown ZIP export" not in body
    assert "no trackers" not in body.lower()
    assert "no bloat" not in body.lower()
    assert "zero surveillance" not in body.lower()
    assert "A simple home for writing and sharing code." in body
    assert "--background-color: #161412;" in body  # Default Fox Classic preserved
    assert "Built and maintained by Dhanush Raj." in body
    assert "/privacy/" in body and "/terms/" in body and "/code-of-conduct/" in body

    # Legal & Code of Conduct pages render cleanly and omit NSFW section
    for route in ("/privacy/", "/terms/", "/code-of-conduct/"):
        lr = client.get(route)
        assert lr.status_code == 200
        assert "Dhanush Raj" in lr.content.decode("utf-8")
    conduct_html = client.get("/code-of-conduct/").content.decode("utf-8")
    assert "nsfw" not in conduct_html.lower()
    assert "Discovery feed" in conduct_html

    # Zero cookies on public pages + strict security headers
    assert len(resp.cookies) == 0
    assert "default-src 'none'" in resp["Content-Security-Policy"]
    assert "media-src 'self' https:" in resp["Content-Security-Policy"]
    assert resp["X-Frame-Options"] == "DENY"
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert resp["Cross-Origin-Opener-Policy"] == "same-origin"
    assert resp["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "camera=()" in resp["Permissions-Policy"]
    assert "<script src=" not in body


@pytest.mark.django_db
def test_markdown_xss_strikethrough_and_css_sanitization():
    dirty = 'Hi ~~gone~~ <script>alert(1)</script><img src=x onerror=alert(2)>[bad](javascript:alert(3))'
    html = render_markdown(dirty)
    assert "<del>gone</del>" in html
    assert "<script" not in html.lower()
    assert "onerror" not in html.lower()
    assert "javascript:" not in html.lower()

    dirty_css = 'body { color: red; } </style><script>alert(1)</script> @import url("https://evil.test/a.css");'
    cleaned = sanitize_css(dirty_css)
    assert "</style" not in cleaned.lower()
    assert "@import" not in cleaned.lower()


@pytest.mark.django_db
def test_signup_multiuser_isolation_crud_themes_and_real_markdown_zip_export():
    client_a = Client()
    r_signup = client_a.post(
        "/signup/",
        {
            "username": "alice",
            "blog_slug": "alice",
            "password": "alice-strong-password",
            "confirm_password": "alice-strong-password",
        },
    )
    assert r_signup.status_code == 302
    assert Blog.objects.filter(slug="alice").exists()

    # Save theme, dark mode, animated footer mark, and custom CSS
    r_theme = client_a.post(
        "/dashboard/theme/",
        {
            "theme": "bear",
            "color_mode": "dark",
            "footer_fox_mark": "^•ᴥ•^",
            "custom_css": ":root { --width: 740px; }",
            "show_reading_time": "1",
            "show_nods": "1",
        },
    )
    assert r_theme.status_code == 302

    # Publish a post + save a draft
    r_pub = client_a.post(
        "/dashboard/posts/new/",
        {
            "action": "publish",
            "title": "Alice First Note",
            "slug": "",
            "published_date": "2026-12-28",
            "tags": "django, fox",
            "language": "en",
            "is_published": "1",
            "show_in_discover": "1",
            "content": "Hello **Django** and ~~old~~ `code`.",
        },
    )
    assert r_pub.status_code == 302
    post = Post.objects.get(blog__slug="alice", slug="alice-first-note")

    client_a.post(
        "/dashboard/posts/new/",
        {
            "action": "draft",
            "title": "Alice Secret Draft",
            "slug": "secret-draft",
            "published_date": "2026-12-28",
            "language": "en",
            "content": "Private draft body.",
        },
    )

    # Real Markdown ZIP export works and contains real frontmatter files + custom.css
    zip_resp = client_a.get("/dashboard/export/markdown.zip")
    assert zip_resp.status_code == 200
    assert zip_resp["Content-Type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as zf:
        names = set(zf.namelist())
        assert "home.md" in names
        assert "custom.css" in names
        assert "posts/alice-first-note.md" in names
        assert "drafts/secret-draft.md" in names
        exported_post = zf.read("posts/alice-first-note.md").decode("utf-8")
        assert 'title: "Alice First Note"' in exported_post
        assert "Hello **Django**" in exported_post

    # Second user CANNOT edit or delete Alice's post and cannot read Alice's draft
    client_b = Client()
    client_b.post(
        "/signup/",
        {
            "username": "bob",
            "blog_slug": "bob",
            "password": "bob-strong-password",
            "confirm_password": "bob-strong-password",
        },
    )
    assert client_b.get(f"/dashboard/posts/{post.pk}/edit/").status_code == 404
    assert client_b.post(f"/dashboard/posts/{post.pk}/delete/").status_code == 404
    assert client_b.get("/@alice/secret-draft/").status_code == 404


@pytest.mark.django_db
def test_dot_fox_nod_toggle_discover_ranking_and_feeds():
    user = User.objects.create_user(username="writer1", password="writer1-strong-password")
    blog = Blog.objects.create(owner=user, slug="writer1", title="Writer Fox")

    now = timezone.now()
    # Post A: 3 days old with 100 nods -> score boost log10(100) = +2
    old_viral = Post.objects.create(
        blog=blog,
        title="Old Viral Post",
        slug="old-viral",
        content="Popular older essay.",
        language="en",
        published_at=now - timedelta(days=3),
        nods=100,
    )
    # Post B: Today with 1 nod -> score boost log10(1) = 0, time +1 day-unit ahead (+1) -> total lower than +2!
    fresh_quiet = Post.objects.create(
        blog=blog,
        title="Fresh Quiet Post",
        slug="fresh-quiet",
        content="Brand new quiet note.",
        language="kn",
        published_at=now,
        nods=1,
    )
    # Hidden from Discover
    Post.objects.create(
        blog=blog,
        title="Unlisted Post",
        slug="unlisted",
        content="Not in discover.",
        show_in_discover=False,
    )

    assert old_viral.discover_score() > fresh_quiet.discover_score()

    # Discover Trending puts old_viral (#1) above fresh_quiet (#2) and hides Unlisted
    anon = Client()
    disc = anon.get("/discover/?tab=trending")
    assert disc.status_code == 200
    disc_html = disc.content.decode("utf-8")
    assert "Unlisted Post" not in disc_html
    assert disc_html.index("Old Viral Post") < disc_html.index("Fresh Quiet Post")

    # Language filter works
    kn_disc = anon.get("/discover/?tab=recent&lang=kn").content.decode("utf-8")
    assert "Fresh Quiet Post" in kn_disc
    assert "Old Viral Post" not in kn_disc

    # Dot-only Fox Nod toggle (nod & un-nod) with zero cookies on public post page
    post_resp = anon.get("/@writer1/fresh-quiet/")
    assert post_resp.status_code == 200
    assert len(post_resp.cookies) == 0
    html = post_resp.content.decode("utf-8")
    assert '<span class="nod-dot" aria-hidden="true"></span></button>' in html
    assert 'data-tooltip="Fox Nod (1)"' in html
    assert 'content: "^•ᴥ•^"' in html and 'content: "^-ᴥ-^"' in html

    m = re.search(r'action="/nod/(\d+)/".*?name="nod_token" value="([^"]+)"', html, flags=re.DOTALL)
    assert m is not None
    pid, token = m.group(1), m.group(2)

    # Forged token rejected
    assert anon.post(f"/nod/{pid}/", {"nod_token": "forged"}).status_code == 403

    # Click 1 -> Nod (1 -> 2)
    assert anon.post(f"/nod/{pid}/", {"nod_token": token}).status_code == 302
    after_nod = anon.get("/@writer1/fresh-quiet/").content.decode("utf-8")
    assert 'class="nod-button nodded"' in after_nod
    assert 'data-tooltip="Fox Nod (2) · Un-nod"' in after_nod

    # Click 2 -> Un-nod (2 -> 1)
    assert anon.post(f"/nod/{pid}/", {"nod_token": token}).status_code == 302
    after_unnod = anon.get("/@writer1/fresh-quiet/").content.decode("utf-8")
    assert 'aria-pressed="false"' in after_unnod
    assert 'data-tooltip="Fox Nod (1)"' in after_unnod

    # Feeds, sitemap, robots, healthz
    assert "Fresh Quiet Post" in anon.get("/@writer1/rss.xml").content.decode("utf-8")
    assert "Fresh Quiet Post" in anon.get("/@writer1/atom.xml").content.decode("utf-8")
    assert "Old Viral Post" in anon.get("/discover/rss.xml").content.decode("utf-8")
    assert "/@writer1/fresh-quiet/" in anon.get("/sitemap.xml").content.decode("utf-8")
    assert "Disallow: /admin/" in anon.get("/robots.txt").content.decode("utf-8")
    assert anon.get("/healthz/").content == b"ok"
    head_hz = anon.head("/healthz/")
    assert head_hz.status_code == 200 and head_hz.content == b""


@pytest.mark.django_db
def test_login_rate_limiter_blocks_after_repeated_failures():
    LOGIN_LIMITER.reset("127.0.0.1")
    User.objects.create_user(username="ratelimituser", password="very-strong-password")
    client = Client()
    for _ in range(8):
        r = client.post("/login/", {"username": "ratelimituser", "password": "wrong-password"})
        assert r.status_code == 200
    blocked = client.post("/login/", {"username": "ratelimituser", "password": "very-strong-password"})
    assert "Too many failed login attempts" in blocked.content.decode("utf-8")
    LOGIN_LIMITER.reset("127.0.0.1")


@pytest.mark.django_db
def test_signup_and_login_csrf_with_same_origin_referrer_policy():
    csrf_client = Client(enforce_csrf_checks=True)
    get_signup = csrf_client.get("/signup/")
    assert get_signup.status_code == 200
    assert get_signup["Referrer-Policy"] == "same-origin"

    m = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', get_signup.content.decode("utf-8"))
    assert m is not None
    csrf_tok = m.group(1)

    post_signup = csrf_client.post(
        "/signup/",
        {
            "csrfmiddlewaretoken": csrf_tok,
            "username": "csrfuser",
            "blog_slug": "csrfuser",
            "password": "csrf-strong-password",
            "confirm_password": "csrf-strong-password",
        },
        HTTP_ORIGIN="http://testserver",
    )
    assert post_signup.status_code == 302
    assert post_signup["Location"] == "/dashboard/"


@pytest.mark.django_db
def test_write_now_preview_without_login_and_one_step_claim_publish():
    csrf_client = Client(enforce_csrf_checks=True)
    get_w = csrf_client.get("/write/")
    assert get_w.status_code == 200
    assert get_w["Referrer-Policy"] == "same-origin"

    m = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', get_w.content.decode("utf-8"))
    assert m is not None
    tok = m.group(1)

    # Preview works with ZERO account and writes ZERO posts to DB
    prev = csrf_client.post(
        "/write/",
        {
            "csrfmiddlewaretoken": tok,
            "action": "preview",
            "title": "Instant Draft",
            "tags": "fox, notes",
            "language": "en",
            "content": "Writing **immediately** without signing up <script>alert(1)</script>.",
        },
        HTTP_ORIGIN="http://testserver",
    )
    assert prev.status_code == 200
    prev_html = prev.content.decode("utf-8")
    assert "<strong>immediately</strong>" in prev_html
    assert "<script>alert(1)</script>" not in prev_html
    assert Post.objects.filter(title="Instant Draft").count() == 0

    # Claim handle & publish in one single step
    pub = csrf_client.post(
        "/write/",
        {
            "csrfmiddlewaretoken": tok,
            "action": "publish",
            "title": "Instant Draft",
            "tags": "fox, notes",
            "language": "en",
            "content": "Writing **immediately** without signing up.",
            "username": "quickwriter",
            "blog_slug": "quickfox",
            "blog_title": "Quick Fox Notes",
            "password": "quick-strong-password",
        },
        HTTP_ORIGIN="http://testserver",
    )
    assert pub.status_code == 302
    assert pub["Location"] == "/@quickfox/instant-draft/"
    live_post = csrf_client.get("/@quickfox/instant-draft/")
    assert live_post.status_code == 200
    assert "Instant Draft" in live_post.content.decode("utf-8")


@pytest.mark.django_db
def test_developer_file_uploads_video_embed_security_and_isolation(tmp_path, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path / "media"

    client_a = Client()
    client_a.post(
        "/signup/",
        {
            "username": "dev1",
            "blog_slug": "dev1",
            "password": "dev1-strong-password",
            "confirm_password": "dev1-strong-password",
        },
    )

    # Valid CSV dataset upload -> served as safe download attachment with nosniff
    csv_file = SimpleUploadedFile("bench.csv", b"model,ms\nfox,12\n", content_type="text/csv")
    r_csv = client_a.post("/dashboard/files/", {"asset_file": csv_file})
    assert r_csv.status_code == 302

    # Valid ZIP archive upload
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("main.py", "print('hello fox')\n")
    zip_file = SimpleUploadedFile("demo.zip", zip_buf.getvalue(), content_type="application/zip")
    assert client_a.post("/dashboard/files/", {"asset_file": zip_file}).status_code == 302

    # Valid MP4 video upload -> served inline cleanly and allowed by Markdown sanitizer
    mp4_file = SimpleUploadedFile("clip.mp4", b"\x00\x00\x00\x18ftypmp42", content_type="video/mp4")
    assert client_a.post("/dashboard/files/", {"asset_file": mp4_file}).status_code == 302

    # Dangerous HTML & SVG XSS uploads MUST be rejected
    html_file = SimpleUploadedFile("evil.html", b"<script>alert(1)</script>", content_type="text/html")
    r_bad_html = client_a.post("/dashboard/files/", {"asset_file": html_file})
    assert r_bad_html.status_code == 200
    assert "Unsupported file type" in r_bad_html.content.decode("utf-8")

    svg_file = SimpleUploadedFile("evil.svg", b"<svg onload=alert(1)></svg>", content_type="image/svg+xml")
    r_bad_svg = client_a.post("/dashboard/files/", {"asset_file": svg_file})
    assert r_bad_svg.status_code == 200
    assert "Unsupported file type" in r_bad_svg.content.decode("utf-8")

    # Verify attachment serving headers
    from blogs.models import Attachment

    csv_att = Attachment.objects.get(original_name="bench.csv")
    mp4_att = Attachment.objects.get(original_name="clip.mp4")

    anon = Client()
    dl_csv = anon.get(csv_att.serve_url())
    assert dl_csv.status_code == 200
    assert "attachment;" in dl_csv["Content-Disposition"]
    assert dl_csv["X-Content-Type-Options"] == "nosniff"
    dl_csv.close()

    dl_mp4 = anon.get(mp4_att.serve_url())
    assert dl_mp4.status_code == 200
    assert "inline;" in dl_mp4["Content-Disposition"]
    dl_mp4.close()

    # Verify HTML5 video embed survives Markdown nh3 sanitization cleanly
    rendered_vid = render_markdown(mp4_att.embed_snippet())
    assert "<video " in rendered_vid and "controls" in rendered_vid

    # Cross-user delete protection
    client_b = Client()
    client_b.post(
        "/signup/",
        {
            "username": "dev2",
            "blog_slug": "dev2",
            "password": "dev2-strong-password",
            "confirm_password": "dev2-strong-password",
        },
    )
    assert client_b.post(f"/dashboard/files/{csv_att.pk}/delete/").status_code == 404


@pytest.mark.django_db
def test_live_dynamic_stats_and_created_blog_visibility():
    client = Client()
    client.post(
        "/signup/",
        {
            "username": "oleduser",
            "blog_slug": "oled-dev",
            "password": "oled-strong-password",
            "confirm_password": "oled-strong-password",
        },
    )

    # Newly created blog appears immediately on / and /discover/?tab=blogs even with 0 posts
    home_html = client.get("/").content.decode("utf-8")
    assert "/@oled-dev/" in home_html
    blogs_tab = client.get("/discover/?tab=blogs").content.decode("utf-8")
    assert "/@oled-dev/" in blogs_tab

    # Live dynamic stats start at 0 views, then update immediately after visiting /@oled-dev/
    stats_before = client.get("/dashboard/stats/").json()
    assert stats_before["total_views"] == 0
    assert stats_before["home_views"] == 0

    assert client.get("/@oled-dev/").status_code == 200
    stats_after = client.get("/dashboard/stats/").json()
    assert stats_after["home_views"] == 1
    assert stats_after["total_views"] == 1

    # Switch to True OLED Black theme option and verify pitch-black #000000 background
    r_oled = client.post(
        "/dashboard/theme/",
        {"theme": "oled", "color_mode": "dark", "footer_fox_mark": "^•ᴥ•^", "custom_css": ""},
    )
    assert r_oled.status_code == 302
    oled_html = client.get("/@oled-dev/").content.decode("utf-8")
    assert "--background-color: #000000;" in oled_html

    # Visiting again same day deduplicates cleanly (remains 1)
    assert client.get("/@oled-dev/").status_code == 200
    assert client.get("/dashboard/stats/").json()["home_views"] == 1


@pytest.mark.django_db
def test_push_local_blog_management_command(tmp_path):
    import sqlite3
    from django.contrib.auth.hashers import make_password
    from django.core.management import call_command

    src_db = tmp_path / "source.sqlite3"
    conn = sqlite3.connect(str(src_db))
    conn.executescript(
        """
        CREATE TABLE auth_user (
            id INTEGER PRIMARY KEY, password TEXT, last_login TEXT, is_superuser INTEGER,
            username TEXT, first_name TEXT, last_name TEXT, email TEXT, is_staff INTEGER,
            is_active INTEGER, date_joined TEXT
        );
        CREATE TABLE blogs_blog (
            id INTEGER PRIMARY KEY, owner_id INTEGER, slug TEXT, title TEXT, tagline TEXT,
            home_content TEXT, nav_links TEXT, footer_text TEXT, language TEXT, theme TEXT,
            color_mode TEXT, footer_fox_mark TEXT, custom_css TEXT, show_reading_time INTEGER,
            show_nods INTEGER, show_views INTEGER, home_views INTEGER, created_at TEXT
        );
        CREATE TABLE blogs_post (
            id INTEGER PRIMARY KEY, blog_id INTEGER, title TEXT, slug TEXT, content TEXT,
            tags TEXT, language TEXT, meta_description TEXT, canonical_url TEXT,
            published_at TEXT, is_page INTEGER, is_published INTEGER, is_pinned INTEGER,
            show_in_discover INTEGER, views INTEGER, nods INTEGER, created_at TEXT, updated_at TEXT
        );
        """
    )
    pw_hash = make_password("synced-secret-password")
    conn.execute(
        "INSERT INTO auth_user VALUES (1, ?, NULL, 0, 'migrated_user', '', '', '', 0, 1, '2026-12-28T00:00:00Z')",
        (pw_hash,),
    )
    conn.execute(
        "INSERT INTO blogs_blog VALUES (1, 1, 'migrated-fox', 'Migrated Fox', 'Notes', 'Hello home', 'Home|/', 'Footer', 'en', 'oled', 'dark', '^•ᴥ•^', '', 1, 1, 0, 0, '2026-12-28T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO blogs_post VALUES (1, 1, 'Synced Hello', 'synced-hello', 'Body text', 'intro', 'en', '', '', '2026-12-28T10:00:00+00:00', 0, 1, 0, 1, 0, 0, '2026-12-28T10:00:00Z', '2026-12-28T10:00:00Z')"
    )
    conn.commit()
    conn.close()

    call_command("push_local_blog", slug="migrated-fox", source=str(src_db), allow_sqlite_target=True)
    blog = Blog.objects.get(slug="migrated-fox")
    assert blog.title == "Migrated Fox"
    assert blog.owner.check_password("synced-secret-password")
    assert blog.posts.filter(slug="synced-hello", is_published=True).exists()


from __future__ import annotations

import json
import random
from datetime import datetime, timezone as dt_timezone
from typing import Any

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login as auth_login, logout as auth_logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .markdown_utils import (
    estimate_reading_minutes,
    parse_markdown_with_frontmatter,
    plain_excerpt,
    render_markdown,
)
from .models import Attachment, Blog, DISCOVER_BUOYANCY, Post
from .services import (
    INLINE_SAFE_CATEGORIES,
    LOGIN_LIMITER,
    build_atom_xml,
    build_markdown_zip,
    build_rss_xml,
    build_sitemap_xml,
    classify_and_validate_upload,
    clean_tags,
    client_ip,
    has_nodded_today,
    human_time_ago,
    make_nod_token,
    privacy_visitor_hash,
    record_blog_home_hit,
    record_daily_hit,
    toggle_fox_nod,
    unique_blog_slug,
    unique_post_slug,
    verify_nod_token,
)
from .themes import FOX_FAVICON_SVG, FOX_FOOTER_MARKS, FOX_SVG_ICON, THEMES, build_inline_css, sanitize_css

User = get_user_model()


def _safe_jsonld(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _platform_ctx(request: HttpRequest, *, include_admin: bool = False, blog: Blog | None = None) -> dict[str, Any]:
    if blog is not None:
        inline_css = build_inline_css(
            theme_key=blog.theme,
            color_mode=blog.color_mode,
            custom_css=blog.custom_css,
            include_admin=include_admin,
            footer_fox_mark=blog.footer_fox_mark,
        )
    else:
        inline_css = build_inline_css(
            theme_key="fox",
            color_mode="auto",
            custom_css="",
            include_admin=include_admin,
            footer_fox_mark="^•ᴥ•^",
        )
    root_url = request.build_absolute_uri("/").rstrip("/")
    return {
        "inline_css": inline_css,
        "fox_svg": FOX_SVG_ICON,
        "root_url": root_url,
        "blog": blog,
        "maintainer_name": getattr(settings, "FOX_MAINTAINER_NAME", "Dhanush Raj"),
    }


def _get_or_create_user_blog(user: Any) -> Blog:
    blog = Blog.objects.filter(owner=user).first()
    if blog is not None:
        return blog
    slug = unique_blog_slug(user.username)
    return Blog.objects.create(
        owner=user,
        slug=slug,
        title=f"{user.username}'s Fox Blog",
    )


def healthz(request: HttpRequest) -> HttpResponse:
    if request.method == "HEAD":
        return HttpResponse(status=200, content_type="text/plain; charset=utf-8")
    return HttpResponse("ok", content_type="text/plain; charset=utf-8")


def favicon_svg(_request: HttpRequest) -> HttpResponse:
    resp = HttpResponse(FOX_FAVICON_SVG, content_type="image/svg+xml")
    resp["Cache-Control"] = "public, max-age=86400"
    return resp


def robots_txt(request: HttpRequest) -> HttpResponse:
    root = request.build_absolute_uri("/").rstrip("/")
    body = (
        "User-agent: *\nAllow: /\n"
        "Disallow: /dashboard/\nDisallow: /admin/\nDisallow: /login/\nDisallow: /signup/\n\n"
        f"Sitemap: {root}/sitemap.xml\n"
    )
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def sitemap_xml(request: HttpRequest) -> HttpResponse:
    root = request.build_absolute_uri("/").rstrip("/")
    blogs = Blog.objects.all()
    posts = Post.objects.filter(is_published=True).select_related("blog")
    xml = build_sitemap_xml(blogs, posts, root)
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


# ---------------------------------------------------------------------------
# Platform Landing & Discovery Feed (Bear Blog parity)
# ---------------------------------------------------------------------------

def platform_home(request: HttpRequest) -> HttpResponse:
    recent_blogs = Blog.objects.annotate(
        pub_count=Count("posts", filter=Q(posts__is_published=True, posts__is_page=False))
    ).order_by("-created_at")[:12]
    user_blog = Blog.objects.filter(owner=request.user).first() if request.user.is_authenticated else None
    ctx = _platform_ctx(request)
    ctx.update(
        {
            "recent_blogs": recent_blogs,
            "user_blog": user_blog,
            "page_title": "Fox Blog",
            "meta_description": "A simple home for writing, code, datasets, and files.",
            "jsonld": _safe_jsonld(
                {
                    "@context": "https://schema.org",
                    "@type": "WebSite",
                    "name": "Fox Blog",
                    "url": ctx["root_url"],
                    "description": "A simple home for writing, code, datasets, and files.",
                }
            ),
        }
    )
    return render(request, "platform_home.html", ctx)


def _discover_queryset(lang: str | None = None, query: str | None = None):
    qs = Post.objects.filter(
        is_published=True,
        is_page=False,
        show_in_discover=True,
    ).select_related("blog")
    if lang and lang != "all":
        qs = qs.filter(language__iexact=lang)
    if query:
        qs = qs.filter(
            Q(title__icontains=query)
            | Q(content__icontains=query)
            | Q(tags__icontains=query)
            | Q(blog__slug__icontains=query)
        )
    return qs


def discover(request: HttpRequest) -> HttpResponse:
    tab = request.GET.get("tab", "trending").strip().lower()
    if tab not in {"trending", "recent", "random", "search", "blogs"}:
        tab = "trending"
    lang = request.GET.get("lang", "all").strip().lower() or "all"
    query = request.GET.get("q", "").strip()
    if query and tab != "blogs":
        tab = "search"

    blog_entries: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []
    page_obj = None
    all_languages = sorted(
        {
            code.lower()
            for code in Post.objects.filter(
                is_published=True, is_page=False, show_in_discover=True
            ).values_list("language", flat=True)
            if code
        }
    )

    if tab == "blogs":
        blogs_qs = Blog.objects.annotate(
            pub_count=Count("posts", filter=Q(posts__is_published=True, posts__is_page=False))
        ).order_by("-created_at")
        if query:
            blogs_qs = blogs_qs.filter(Q(title__icontains=query) | Q(slug__icontains=query) | Q(tagline__icontains=query))
        paginator = Paginator(list(blogs_qs), 20)
        page_obj = paginator.get_page(request.GET.get("page", "1"))
        start_rank = (page_obj.number - 1) * paginator.per_page
        root = request.build_absolute_uri("/").rstrip("/")
        blog_entries = [
            {
                "rank": start_rank + idx + 1,
                "blog": b,
                "display_url": f"{root}/@{b.slug}/",
                "time_ago": human_time_ago(b.created_at),
            }
            for idx, b in enumerate(page_obj.object_list)
        ]
    else:
        qs = _discover_queryset(lang=lang, query=query if query else None)
        posts_list = list(qs)
        if tab == "trending":
            posts_list.sort(key=lambda p: p.discover_score(DISCOVER_BUOYANCY), reverse=True)
        elif tab == "recent":
            posts_list.sort(key=lambda p: p.published_at, reverse=True)
        elif tab == "random":
            random.shuffle(posts_list)
        else:
            posts_list.sort(key=lambda p: p.published_at, reverse=True)

        paginator = Paginator(posts_list, 20)
        page_obj = paginator.get_page(request.GET.get("page", "1"))
        start_rank = (page_obj.number - 1) * paginator.per_page
        entries = [
            {
                "rank": start_rank + idx + 1,
                "post": p,
                "time_ago": human_time_ago(p.published_at),
                "display_url": f"{request.build_absolute_uri('/').rstrip('/')}/@{p.blog.slug}",
            }
            for idx, p in enumerate(page_obj.object_list)
        ]

    ctx = _platform_ctx(request)
    ctx.update(
        {
            "tab": tab,
            "lang": lang,
            "query": query,
            "all_languages": all_languages,
            "entries": entries,
            "blog_entries": blog_entries,
            "page_obj": page_obj,
            "buoyancy": int(DISCOVER_BUOYANCY),
            "page_title": "Discovery feed | Fox Blog",
            "meta_description": "Discover blogs and writing across Fox Blog.",
        }
    )
    return render(request, "discover.html", ctx)


def discover_rss(request: HttpRequest) -> HttpResponse:
    root = request.build_absolute_uri("/").rstrip("/")
    posts = list(_discover_queryset())
    posts.sort(key=lambda p: p.discover_score(DISCOVER_BUOYANCY), reverse=True)
    xml = build_rss_xml(
        title="Fox Blog Discovery Feed",
        link=f"{root}/discover/",
        self_url=f"{root}/discover/rss.xml",
        description="Trending independent posts on Fox Blog.",
        lang="en",
        posts=posts[:25],
        root_url=root,
    )
    return HttpResponse(xml, content_type="application/rss+xml; charset=utf-8")


# ---------------------------------------------------------------------------
# Public Multi-Blog Routes (/@<blog_slug>/...)
# ---------------------------------------------------------------------------

def blog_home(request: HttpRequest, blog_slug: str) -> HttpResponse:
    blog = get_object_or_404(Blog, slug=blog_slug)
    record_blog_home_hit(blog, privacy_visitor_hash(request, f"blog:{blog.pk}"))
    blog.refresh_from_db(fields=["home_views"])
    recent_posts = blog.posts.filter(is_published=True, is_page=False)[:10]
    ctx = _platform_ctx(request, blog=blog)
    ctx.update(
        {
            "home_html": render_markdown(blog.home_content),
            "posts": recent_posts,
            "nav_links": blog.parsed_nav_links(),
            "page_title": blog.title,
            "meta_description": blog.tagline,
            "jsonld": _safe_jsonld(
                {
                    "@context": "https://schema.org",
                    "@type": "Blog",
                    "name": blog.title,
                    "description": blog.tagline,
                    "url": f"{ctx['root_url']}/@{blog.slug}/",
                }
            ),
        }
    )
    return render(request, "blog_home.html", ctx)


def blog_archive(request: HttpRequest, blog_slug: str) -> HttpResponse:
    blog = get_object_or_404(Blog, slug=blog_slug)
    active_tag = request.GET.get("tag", "").strip().lower() or None
    query = request.GET.get("q", "").strip()

    all_posts = list(blog.posts.filter(is_published=True, is_page=False))
    tag_counts: dict[str, int] = {}
    for p in all_posts:
        for t in p.tag_list():
            tag_counts[t] = tag_counts.get(t, 0) + 1
    tags = sorted(tag_counts.items(), key=lambda kv: (-kv[1], kv[0]))

    filtered = all_posts
    if active_tag:
        filtered = [p for p in filtered if active_tag in p.tag_list()]
    if query:
        q_low = query.lower()
        filtered = [
            p for p in filtered
            if q_low in p.title.lower() or q_low in p.content.lower() or q_low in p.tags.lower()
        ]

    ctx = _platform_ctx(request, blog=blog)
    ctx.update(
        {
            "posts": filtered,
            "tags": tags,
            "active_tag": active_tag,
            "query": query,
            "nav_links": blog.parsed_nav_links(),
            "page_title": f"Blog | {blog.title}",
            "meta_description": f"All posts from {blog.title}",
        }
    )
    return render(request, "blog_archive.html", ctx)


def blog_rss(request: HttpRequest, blog_slug: str) -> HttpResponse:
    blog = get_object_or_404(Blog, slug=blog_slug)
    root = request.build_absolute_uri("/").rstrip("/")
    posts = blog.posts.filter(is_published=True, is_page=False)[:25]
    xml = build_rss_xml(
        title=blog.title,
        link=f"{root}/@{blog.slug}/",
        self_url=f"{root}/@{blog.slug}/rss.xml",
        description=blog.tagline,
        lang=blog.language or "en",
        posts=posts,
        root_url=root,
    )
    return HttpResponse(xml, content_type="application/rss+xml; charset=utf-8")


def blog_atom(request: HttpRequest, blog_slug: str) -> HttpResponse:
    blog = get_object_or_404(Blog, slug=blog_slug)
    root = request.build_absolute_uri("/").rstrip("/")
    posts = blog.posts.filter(is_published=True, is_page=False)[:25]
    xml = build_atom_xml(blog, posts, root)
    return HttpResponse(xml, content_type="application/atom+xml; charset=utf-8")


def post_detail(request: HttpRequest, blog_slug: str, post_slug: str) -> HttpResponse:
    blog = get_object_or_404(Blog, slug=blog_slug)
    post = get_object_or_404(Post, blog=blog, slug=post_slug)
    is_owner = request.user.is_authenticated and request.user.pk == blog.owner_id
    if not post.is_published and not is_owner:
        raise Http404("Post not found")

    if post.is_published:
        hit_hash = privacy_visitor_hash(request, f"hit:{post.pk}")
        record_daily_hit(post, hit_hash)
        post.refresh_from_db(fields=["views", "nods"])

    nod_hash = privacy_visitor_hash(request, f"nod:{post.pk}")
    already_nodded = has_nodded_today(post, nod_hash)
    nod_token = make_nod_token(post.pk)

    newer_post = None
    older_post = None
    if not post.is_page:
        siblings = list(blog.posts.filter(is_published=True, is_page=False))
        for idx, item in enumerate(siblings):
            if item.pk == post.pk:
                newer_post = siblings[idx - 1] if idx > 0 else None
                older_post = siblings[idx + 1] if idx + 1 < len(siblings) else None
                break

    ctx = _platform_ctx(request, blog=blog)
    ctx.update(
        {
            "post": post,
            "is_owner": is_owner,
            "html_body": render_markdown(post.content),
            "reading_minutes": estimate_reading_minutes(post.content),
            "already_nodded": already_nodded,
            "nod_token": nod_token,
            "newer_post": newer_post,
            "older_post": older_post,
            "nav_links": blog.parsed_nav_links(),
            "page_title": f"{post.title} | {blog.title}",
            "meta_description": post.meta_description or plain_excerpt(post.content),
        }
    )
    return render(request, "post_detail.html", ctx)


@csrf_exempt
@require_POST
def nod_post(request: HttpRequest, post_id: int) -> HttpResponse:
    post = get_object_or_404(Post.objects.select_related("blog"), pk=post_id, is_published=True)
    token = request.POST.get("nod_token", "")
    if not verify_nod_token(post.pk, token):
        return HttpResponseForbidden("Invalid Fox Nod token.")
    visitor = privacy_visitor_hash(request, f"nod:{post.pk}")
    toggle_fox_nod(post, visitor)
    return redirect(post.get_absolute_url() + "#nod")


# ---------------------------------------------------------------------------
# Authentication (Django Built-in Auth + Rate Limiting)
# ---------------------------------------------------------------------------

def write_now_view(request: HttpRequest) -> HttpResponse:
    """Bear-style zero-login composer: write & preview immediately, claim handle on publish."""
    blog = _get_or_create_user_blog(request.user) if request.user.is_authenticated else None
    preview_html = ""
    error = ""
    form_state: dict[str, str] = {
        "title": "",
        "tags": "",
        "language": blog.language if blog else "en",
        "content": "",
        "username": "",
        "blog_slug": "",
        "blog_title": "",
    }

    if request.method == "POST":
        action = request.POST.get("action", "preview")
        for key in form_state:
            form_state[key] = request.POST.get(key, "").strip() if key != "content" else request.POST.get(key, "")
        if not form_state["language"]:
            form_state["language"] = "en"

        if action == "preview":
            preview_html = render_markdown(form_state["content"])
        elif action == "publish":
            title = form_state["title"] or "Untitled"
            if not form_state["content"].strip():
                error = "Write at least a few words before publishing."
            elif request.user.is_authenticated and blog is not None:
                slug = unique_post_slug(blog, title)
                post = Post.objects.create(
                    blog=blog,
                    title=title[:180],
                    slug=slug,
                    content=form_state["content"],
                    tags=clean_tags(form_state["tags"]),
                    language=form_state["language"][:12],
                    is_published=True,
                    show_in_discover=True,
                )
                return redirect(post.get_absolute_url())
            else:
                username = form_state["username"]
                password = request.POST.get("password", "")
                handle = form_state["blog_slug"] or username
                blog_title = form_state["blog_title"] or f"{username}'s Fox Blog"
                if len(username) < 2 or len(username) > 40:
                    error = "Pick a username (2 to 40 characters) to claim your blog and publish."
                elif User.objects.filter(username__iexact=username).exists():
                    error = "That username is already taken — pick another or log in first."
                elif len(password) < 10:
                    error = "Pick a password of at least 10 characters to claim your blog."
                else:
                    with transaction.atomic():
                        user = User.objects.create_user(username=username, password=password)
                        new_blog = Blog.objects.create(
                            owner=user,
                            slug=unique_blog_slug(handle),
                            title=blog_title[:80],
                            language=form_state["language"][:12],
                        )
                        post = Post.objects.create(
                            blog=new_blog,
                            title=title[:180],
                            slug=unique_post_slug(new_blog, title),
                            content=form_state["content"],
                            tags=clean_tags(form_state["tags"]),
                            language=form_state["language"][:12],
                            is_published=True,
                            show_in_discover=True,
                        )
                    auth_login(request, user)
                    return redirect(post.get_absolute_url())

    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update(
        {
            "form_state": form_state,
            "preview_html": preview_html,
            "error": error,
            "page_title": "Start Writing | Fox Blog",
            "meta_description": "Write and preview a post immediately on Fox Blog — claim your blog handle only when ready to publish.",
        }
    )
    return render(request, "write_now.html", ctx)


def signup_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("dashboard")

    error = ""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        blog_handle = request.POST.get("blog_slug", "").strip() or username
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")

        if len(username) < 2 or len(username) > 40:
            error = "Username must be between 2 and 40 characters."
        elif User.objects.filter(username__iexact=username).exists():
            error = "That username is already taken."
        elif len(password) < 10:
            error = "Password must be at least 10 characters long."
        elif password != confirm:
            error = "Passwords do not match."
        else:
            user = User.objects.create_user(username=username, password=password)
            slug = unique_blog_slug(blog_handle)
            Blog.objects.create(owner=user, slug=slug, title=f"{username}'s Fox Blog")
            auth_login(request, user)
            return redirect("dashboard")

    ctx = _platform_ctx(request, include_admin=True)
    ctx.update({"error": error, "page_title": "Sign up | Fox Blog"})
    return render(request, "auth_signup.html", ctx)


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("dashboard")

    ip = client_ip(request)
    error = ""
    if request.method == "POST":
        if LOGIN_LIMITER.is_blocked(ip):
            error = "Too many failed login attempts. Wait 5 minutes and try again."
        else:
            username = request.POST.get("username", "").strip()
            password = request.POST.get("password", "")
            user = authenticate(request, username=username, password=password)
            if user is not None:
                LOGIN_LIMITER.reset(ip)
                auth_login(request, user)
                next_url = request.POST.get("next", "")
                if not next_url.startswith("/") or next_url.startswith("//"):
                    next_url = "/dashboard/"
                return redirect(next_url)
            LOGIN_LIMITER.record_failure(ip)
            error = "Invalid username or password."

    next_param = request.GET.get("next", "/dashboard/")
    if not next_param.startswith("/") or next_param.startswith("//"):
        next_param = "/dashboard/"
    ctx = _platform_ctx(request, include_admin=True)
    ctx.update({"error": error, "next_url": next_param, "page_title": "Log in | Fox Blog"})
    return render(request, "auth_login.html", ctx)


@login_required
@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    auth_logout(request)
    return redirect("platform_home")


# ---------------------------------------------------------------------------
# Owner Dashboard (Posts, Theme & CSS, Analytics, Real Markdown ZIP Export)
# ---------------------------------------------------------------------------

def _live_blog_totals(blog: Blog) -> dict[str, int]:
    blog.refresh_from_db(fields=["home_views"])
    agg = blog.posts.aggregate(post_views=Sum("views"), total_nods=Sum("nods"))
    post_views = int(agg["post_views"] or 0)
    return {
        "published_posts": blog.posts.filter(is_page=False, is_published=True).count(),
        "drafts": blog.posts.filter(is_page=False, is_published=False).count(),
        "pages": blog.posts.filter(is_page=True).count(),
        "files": blog.attachments.count(),
        "home_views": int(blog.home_views or 0),
        "post_views": post_views,
        "total_views": int(blog.home_views or 0) + post_views,
        "total_nods": int(agg["total_nods"] or 0),
    }


@login_required
def dashboard_stats_json(request: HttpRequest) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    return JsonResponse(_live_blog_totals(blog))


@login_required
def dashboard_home(request: HttpRequest) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    notice = ""
    if request.method == "POST":
        blog.title = (request.POST.get("title", "").strip() or "Fox Blog")[:80]
        blog.tagline = request.POST.get("tagline", "").strip()[:200]
        blog.language = (request.POST.get("language", "en").strip() or "en")[:12]
        blog.nav_links = request.POST.get("nav_links", "").strip()[:1000]
        blog.home_content = request.POST.get("home_content", "").strip()[:30000]
        blog.footer_text = request.POST.get("footer_text", "").strip()[:240]
        blog.save()
        return redirect("/dashboard/?saved=1")

    if request.GET.get("saved") == "1":
        notice = "Home page and blog identity saved."

    totals = _live_blog_totals(blog)
    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update({"totals": totals, "notice": notice, "active_tab": "home", "page_title": "Dashboard | Fox Blog"})
    return render(request, "dashboard/home.html", ctx)


@login_required
def dashboard_posts(request: HttpRequest) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    posts = blog.posts.filter(is_page=False)
    pages = blog.posts.filter(is_page=True)
    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update(
        {
            "posts": posts,
            "pages": pages,
            "notice": request.GET.get("msg", ""),
            "active_tab": "posts",
            "page_title": "Posts & Pages | Fox Blog",
        }
    )
    return render(request, "dashboard/posts.html", ctx)


@login_required
def dashboard_edit_post(request: HttpRequest, post_id: int | None = None) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    post = get_object_or_404(Post, pk=post_id, blog=blog) if post_id is not None else None
    preview_html = ""
    notice = ""

    form_state: dict[str, Any] = {
        "id": post.pk if post else None,
        "title": post.title if post else "",
        "slug": post.slug if post else "",
        "content": post.content if post else "",
        "tags": post.tags if post else "",
        "language": post.language if post else blog.language,
        "meta_description": post.meta_description if post else "",
        "canonical_url": post.canonical_url if post else "",
        "published_date": (post.published_at if post else timezone.now()).strftime("%Y-%m-%d"),
        "is_page": post.is_page if post else False,
        "is_published": post.is_published if post else True,
        "is_pinned": post.is_pinned if post else False,
        "show_in_discover": post.show_in_discover if post else True,
    }

    if request.method == "POST":
        action = request.POST.get("action", "publish")
        form_state.update(
            {
                "title": request.POST.get("title", "").strip(),
                "slug": request.POST.get("slug", "").strip(),
                "content": request.POST.get("content", ""),
                "tags": request.POST.get("tags", "").strip(),
                "language": (request.POST.get("language", blog.language).strip() or "en")[:12],
                "meta_description": request.POST.get("meta_description", "").strip()[:240],
                "canonical_url": request.POST.get("canonical_url", "").strip()[:200],
                "published_date": request.POST.get("published_date", "").strip() or timezone.now().strftime("%Y-%m-%d"),
                "is_page": request.POST.get("is_page") == "1",
                "is_published": False if action == "draft" else (request.POST.get("is_published") == "1" or action == "publish"),
                "is_pinned": request.POST.get("is_pinned") == "1",
                "show_in_discover": request.POST.get("show_in_discover") == "1",
            }
        )

        if action == "preview":
            preview_html = render_markdown(form_state["content"])
            notice = "Live server-rendered preview (unsaved)."
        else:
            title = form_state["title"] or "Untitled"
            slug = unique_post_slug(blog, form_state["slug"] or title, exclude_id=post.pk if post else None)
            try:
                parsed_date = datetime.strptime(form_state["published_date"], "%Y-%m-%d").replace(tzinfo=dt_timezone.utc)
                if post and post.published_at.strftime("%Y-%m-%d") == form_state["published_date"]:
                    pub_dt = post.published_at
                else:
                    now_t = timezone.now()
                    pub_dt = parsed_date.replace(hour=now_t.hour, minute=now_t.minute, second=now_t.second)
            except ValueError:
                pub_dt = timezone.now()

            if post is None:
                post = Post.objects.create(
                    blog=blog,
                    title=title[:180],
                    slug=slug,
                    content=form_state["content"],
                    tags=clean_tags(form_state["tags"]),
                    language=form_state["language"],
                    meta_description=form_state["meta_description"],
                    canonical_url=form_state["canonical_url"],
                    published_at=pub_dt,
                    is_page=form_state["is_page"],
                    is_published=form_state["is_published"],
                    is_pinned=form_state["is_pinned"],
                    show_in_discover=form_state["show_in_discover"] and not form_state["is_page"],
                )
            else:
                post.title = title[:180]
                post.slug = slug
                post.content = form_state["content"]
                post.tags = clean_tags(form_state["tags"])
                post.language = form_state["language"]
                post.meta_description = form_state["meta_description"]
                post.canonical_url = form_state["canonical_url"]
                post.published_at = pub_dt
                post.is_page = form_state["is_page"]
                post.is_published = form_state["is_published"]
                post.is_pinned = form_state["is_pinned"]
                post.show_in_discover = form_state["show_in_discover"] and not form_state["is_page"]
                post.save()
            return redirect(f"/dashboard/posts/{post.pk}/edit/?saved=1")

    if request.GET.get("saved") == "1":
        notice = "Post saved."

    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update(
        {
            "post_form": form_state,
            "preview_html": preview_html,
            "notice": notice,
            "active_tab": "posts",
            "page_title": ("Edit Post" if post else "New Post") + " | Fox Blog",
        }
    )
    return render(request, "dashboard/editor.html", ctx)


@login_required
@require_POST
def dashboard_delete_post(request: HttpRequest, post_id: int) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    post = get_object_or_404(Post, pk=post_id, blog=blog)
    post.delete()
    return redirect("/dashboard/posts/?msg=Post+deleted.")


@login_required
def dashboard_theme(request: HttpRequest) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    notice = ""
    if request.method == "POST":
        chosen_theme = request.POST.get("theme", "fox")
        blog.theme = chosen_theme if chosen_theme in THEMES else "fox"
        mode = request.POST.get("color_mode", "auto")
        blog.color_mode = mode if mode in {"auto", "light", "dark"} else "auto"
        mark = request.POST.get("footer_fox_mark", "^•ᴥ•^")
        blog.footer_fox_mark = mark if mark in FOX_FOOTER_MARKS else "^•ᴥ•^"
        blog.custom_css = sanitize_css(request.POST.get("custom_css", ""))
        blog.show_reading_time = request.POST.get("show_reading_time") == "1"
        blog.show_nods = request.POST.get("show_nods") == "1"
        blog.show_views = request.POST.get("show_views") == "1"
        blog.save()
        return redirect("/dashboard/theme/?saved=1")

    if request.GET.get("saved") == "1":
        notice = "Theme and display settings saved."

    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update(
        {
            "themes": THEMES,
            "fox_marks": FOX_FOOTER_MARKS,
            "notice": notice,
            "active_tab": "theme",
            "page_title": "Theme & CSS | Fox Blog",
        }
    )
    return render(request, "dashboard/theme.html", ctx)


@login_required
def dashboard_analytics(request: HttpRequest) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    totals = _live_blog_totals(blog)
    top_views = blog.posts.filter(is_published=True).order_by("-views", "-id")[:15]
    top_nods = blog.posts.filter(is_published=True).order_by("-nods", "-id")[:15]
    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update(
        {
            "totals": totals,
            "total_views": totals["total_views"],
            "total_nods": totals["total_nods"],
            "published_count": totals["published_posts"],
            "top_views": top_views,
            "top_nods": top_nods,
            "active_tab": "analytics",
            "page_title": "Analytics | Fox Blog",
        }
    )
    return render(request, "dashboard/analytics.html", ctx)


@login_required
def dashboard_export(request: HttpRequest) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    notice = ""
    error = ""

    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "import_md":
            raw_md = ""
            uploaded = request.FILES.get("md_file")
            if uploaded is not None:
                raw_md = uploaded.read().decode("utf-8", errors="replace")
            else:
                raw_md = request.POST.get("md_paste", "")
            if not raw_md.strip():
                error = "Upload a Markdown file or paste Markdown content to import."
            else:
                parsed = parse_markdown_with_frontmatter(raw_md)
                slug = unique_post_slug(blog, parsed["slug"] or parsed["title"])
                post = Post.objects.create(
                    blog=blog,
                    title=parsed["title"][:180],
                    slug=slug,
                    content=parsed["content"],
                    tags=clean_tags(parsed["tags"]),
                    meta_description=parsed["meta_description"][:240],
                    is_page=parsed["is_page"],
                    is_published=parsed["is_published"],
                    show_in_discover=not parsed["is_page"],
                )
                return redirect(f"/dashboard/posts/{post.pk}/edit/?saved=1")

        elif action == "change_password":
            current_pw = request.POST.get("current_password", "")
            new_pw = request.POST.get("new_password", "")
            confirm_pw = request.POST.get("confirm_password", "")
            if not request.user.check_password(current_pw):
                error = "Current password is incorrect."
            elif len(new_pw) < 10:
                error = "New password must be at least 10 characters long."
            elif new_pw != confirm_pw:
                error = "New password confirmation does not match."
            else:
                request.user.set_password(new_pw)
                request.user.save()
                update_session_auth_hash(request, request.user)
                notice = "Password updated."

    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update(
        {
            "notice": notice,
            "error": error,
            "active_tab": "export",
            "page_title": "Export, Import & Account | Fox Blog",
        }
    )
    return render(request, "dashboard/export.html", ctx)


def privacy_view(request: HttpRequest) -> HttpResponse:
    ctx = _platform_ctx(request)
    ctx.update({"page_title": "Privacy Policy | Fox Blog", "meta_description": "How Fox Blog protects reader and author privacy."})
    return render(request, "legal_privacy.html", ctx)


def terms_view(request: HttpRequest) -> HttpResponse:
    ctx = _platform_ctx(request)
    ctx.update({"page_title": "Terms of Service | Fox Blog", "meta_description": "Terms of Service for Fox Blog."})
    return render(request, "legal_terms.html", ctx)


def code_of_conduct_view(request: HttpRequest) -> HttpResponse:
    ctx = _platform_ctx(request)
    ctx.update({"page_title": "Code of Conduct | Fox Blog", "meta_description": "Fox Blog Code of Conduct and Developer Clubhouse principles."})
    return render(request, "legal_conduct.html", ctx)


def serve_attachment(request: HttpRequest, attachment_id: int) -> HttpResponse:
    att = get_object_or_404(Attachment, pk=attachment_id)
    if not att.file or not att.file.storage.exists(att.file.name):
        raise Http404("File not found")
    is_inline = att.category in INLINE_SAFE_CATEGORIES
    resp = FileResponse(
        att.file.open("rb"),
        content_type=att.content_type,
        as_attachment=not is_inline,
        filename=att.original_name,
    )
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "public, max-age=3600"
    return resp


@login_required
def dashboard_files(request: HttpRequest) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    notice = request.GET.get("msg", "")
    error = ""

    if request.method == "POST":
        uploaded = request.FILES.get("asset_file")
        if uploaded is None:
            error = "Choose a file to upload."
        else:
            try:
                safe_name, category, mime = classify_and_validate_upload(uploaded.name, uploaded.size)
            except ValueError as exc:
                error = str(exc)
            else:
                uploaded.name = safe_name
                Attachment.objects.create(
                    blog=blog,
                    file=uploaded,
                    original_name=safe_name,
                    category=category,
                    content_type=mime,
                    size_bytes=uploaded.size,
                )
                return redirect("/dashboard/files/?msg=File+uploaded.")

    attachments = blog.attachments.all()
    ctx = _platform_ctx(request, include_admin=True, blog=blog)
    ctx.update(
        {
            "attachments": attachments,
            "notice": notice,
            "error": error,
            "active_tab": "files",
            "page_title": "Files & Datasets | Fox Blog",
        }
    )
    return render(request, "dashboard/files.html", ctx)


@login_required
@require_POST
def dashboard_delete_file(request: HttpRequest, attachment_id: int) -> HttpResponse:
    blog = _get_or_create_user_blog(request.user)
    att = get_object_or_404(Attachment, pk=attachment_id, blog=blog)
    if att.file:
        att.file.delete(save=False)
    att.delete()
    return redirect("/dashboard/files/?msg=File+deleted.")


@login_required
def download_markdown_zip(request: HttpRequest) -> HttpResponse:
    """Real one-click Markdown ZIP export of every post, page, draft, home.md, and custom.css."""
    blog = _get_or_create_user_blog(request.user)
    zip_bytes = build_markdown_zip(blog)
    resp = HttpResponse(zip_bytes, content_type="application/zip")
    resp["Content-Disposition"] = f'attachment; filename="{blog.slug}-fox-blog-markdown.zip"'
    return resp

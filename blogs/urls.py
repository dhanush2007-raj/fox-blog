from __future__ import annotations

from django.urls import path

from . import views

urlpatterns = [
    path("", views.platform_home, name="platform_home"),
    path("healthz/", views.healthz, name="healthz"),
    path("static/favicon.svg", views.favicon_svg, name="favicon_svg"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap_xml"),
    path("privacy/", views.privacy_view, name="privacy"),
    path("terms/", views.terms_view, name="terms"),
    path("code-of-conduct/", views.code_of_conduct_view, name="code_of_conduct"),
    path("files/<int:attachment_id>/", views.serve_attachment, name="serve_attachment"),

    # Discovery feed
    path("discover/", views.discover, name="discover"),
    path("discover/rss.xml", views.discover_rss, name="discover_rss"),

    # Cookie-free dot Fox Nod toggle
    path("nod/<int:post_id>/", views.nod_post, name="nod_post"),

    # Authentication & Bear-style Write Now flow
    path("write/", views.write_now_view, name="write_now"),
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Owner Dashboard
    path("dashboard/", views.dashboard_home, name="dashboard"),
    path("dashboard/stats/", views.dashboard_stats_json, name="dashboard_stats"),
    path("dashboard/posts/", views.dashboard_posts, name="dashboard_posts"),
    path("dashboard/posts/new/", views.dashboard_edit_post, name="dashboard_new_post"),
    path("dashboard/posts/<int:post_id>/edit/", views.dashboard_edit_post, name="dashboard_edit_post"),
    path("dashboard/posts/<int:post_id>/delete/", views.dashboard_delete_post, name="dashboard_delete_post"),
    path("dashboard/files/", views.dashboard_files, name="dashboard_files"),
    path("dashboard/files/<int:attachment_id>/delete/", views.dashboard_delete_file, name="dashboard_delete_file"),
    path("dashboard/theme/", views.dashboard_theme, name="dashboard_theme"),
    path("dashboard/analytics/", views.dashboard_analytics, name="dashboard_analytics"),
    path("dashboard/export/", views.dashboard_export, name="dashboard_export"),
    path("dashboard/export/markdown.zip", views.download_markdown_zip, name="download_markdown_zip"),

    # Multi-user public blogs (/@<blog_slug>/...)
    path("@<slug:blog_slug>/", views.blog_home, name="blog_home"),
    path("@<slug:blog_slug>/blog/", views.blog_archive, name="blog_archive"),
    path("@<slug:blog_slug>/rss.xml", views.blog_rss, name="blog_rss"),
    path("@<slug:blog_slug>/atom.xml", views.blog_atom, name="blog_atom"),
    path("@<slug:blog_slug>/<slug:post_slug>/", views.post_detail, name="post_detail"),
]

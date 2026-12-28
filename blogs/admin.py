from __future__ import annotations

from django.contrib import admin

from .models import Attachment, Blog, BlogDailyHit, DailyHit, FoxNod, Post


@admin.register(BlogDailyHit)
class BlogDailyHitAdmin(admin.ModelAdmin):
    list_display = ("blog", "hit_date", "visitor_hash")
    list_filter = ("hit_date",)


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "blog", "category", "size_bytes", "uploaded_at")
    list_filter = ("category",)
    search_fields = ("original_name", "blog__slug")


@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ("slug", "title", "owner", "theme", "color_mode", "created_at")
    search_fields = ("slug", "title", "owner__username")
    list_filter = ("theme", "color_mode")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "blog", "language", "is_published", "is_page", "show_in_discover", "views", "nods", "published_at")
    list_filter = ("is_published", "is_page", "show_in_discover", "language")
    search_fields = ("title", "slug", "tags", "blog__slug")
    ordering = ("-published_at",)


@admin.register(FoxNod)
class FoxNodAdmin(admin.ModelAdmin):
    list_display = ("post", "nod_date", "visitor_hash")
    list_filter = ("nod_date",)


@admin.register(DailyHit)
class DailyHitAdmin(admin.ModelAdmin):
    list_display = ("post", "hit_date", "visitor_hash")
    list_filter = ("hit_date",)

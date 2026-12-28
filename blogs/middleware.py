from __future__ import annotations

from typing import Callable

from django.http import HttpRequest, HttpResponse

PUBLIC_CSP = (
    "default-src 'none'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' https: data:; "
    "media-src 'self' https:; "
    "font-src 'self'; "
    "form-action 'self'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)

# Django's built-in /admin/ needs first-party admin scripts and styles
ADMIN_CSP = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "form-action 'self'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)

PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), interest-cohort=(), payment=(), usb=()"


class FoxSecurityHeadersMiddleware:
    """Apply strict Bear-plus security headers on every response."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)

        is_django_admin = request.path.startswith("/admin/")
        is_private = (
            is_django_admin
            or request.path.startswith("/dashboard")
            or request.path.startswith("/write")
            or request.path.startswith("/login")
            or request.path.startswith("/signup")
            or request.path.startswith("/logout")
        )

        response["Content-Security-Policy"] = ADMIN_CSP if is_django_admin else PUBLIC_CSP
        response["X-Frame-Options"] = "DENY"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cross-Origin-Opener-Policy"] = "same-origin"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
        response["Permissions-Policy"] = PERMISSIONS_POLICY

        if is_private:
            # Use same-origin (not no-referrer): keeps outbound links private while letting
            # browsers send a valid Origin header on same-origin POSTs so Django CSRF passes.
            response["Referrer-Policy"] = "same-origin"
            response["Cache-Control"] = "no-store, private"
        else:
            response["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.setdefault("Cache-Control", "public, max-age=60")

        return response

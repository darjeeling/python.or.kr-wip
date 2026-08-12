from urllib.parse import SplitResult, urlsplit, urlunsplit
from xml.etree import ElementTree

from bakery.views import BuildableTemplateView
from django.conf import settings
from django.http import HttpResponse
from django.test.client import RequestFactory
from wagtail.contrib.sitemaps.views import sitemap


def parse_public_origin(public_url: str) -> SplitResult:
    """Parse and validate the public origin used by baked crawler metadata."""
    public = urlsplit(public_url)
    try:
        public.port
    except ValueError as exc:
        raise ValueError("BAKERY_PUBLIC_URL must be an HTTP(S) origin") from exc
    if (
        public.scheme not in {"http", "https"}
        or not public.netloc
        or public.username is not None
        or public.password is not None
        or public.path not in {"", "/"}
        or public.query
        or public.fragment
    ):
        raise ValueError("BAKERY_PUBLIC_URL must be an HTTP(S) origin")

    return public


def rewrite_sitemap_urls(content: bytes, public_url: str) -> bytes:
    """Replace sitemap origins while preserving each generated URL path."""
    public = parse_public_origin(public_url)

    root = ElementTree.fromstring(content)
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] != "loc" or not element.text:
            continue
        current = urlsplit(element.text)
        element.text = urlunsplit(
            (
                public.scheme,
                public.netloc,
                current.path,
                current.query,
                current.fragment,
            )
        )

    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)


def sitemap_request_host() -> str:
    """Choose a concrete host accepted by the current Django settings."""
    public_host = urlsplit(settings.BAKERY_PUBLIC_URL).hostname
    allowed_hosts = settings.ALLOWED_HOSTS
    if public_host and ("*" in allowed_hosts or public_host in allowed_hosts):
        return public_host
    for allowed_host in allowed_hosts:
        candidate = allowed_host.removeprefix(".")
        if candidate and candidate != "*":
            return candidate
    raise ValueError("ALLOWED_HOSTS must contain a concrete sitemap request host")


class SitemapTemplateView(BuildableTemplateView):
    build_path = "sitemap.xml"

    def get(self, request):
        return sitemap(request)

    def get_content(self):
        request = RequestFactory().get("/sitemap.xml", HTTP_HOST=sitemap_request_host())
        response = sitemap(request)
        response.render()
        return rewrite_sitemap_urls(response.content, settings.BAKERY_PUBLIC_URL)


class RobotsTemplateView(BuildableTemplateView):
    """Block crawlers at runtime and bake the production Static HTML policy."""

    build_path = "robots.txt"

    def get(self, request):
        return HttpResponse(
            "User-agent: *\nDisallow: /",
            content_type="text/plain",
        )

    def get_content(self):
        public = parse_public_origin(settings.BAKERY_PUBLIC_URL)
        sitemap_url = urlunsplit((public.scheme, public.netloc, "/sitemap.xml", "", ""))
        return f"User-agent: *\nAllow: /\nSitemap: {sitemap_url}".encode()

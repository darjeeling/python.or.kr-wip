import pytest

from pythonkr.views import (
    RobotsTemplateView,
    SitemapTemplateView,
    rewrite_sitemap_urls,
    sitemap_request_host,
)


def test_rewrite_sitemap_urls_replaces_only_the_origin():
    source = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>http://pk-staging.iz4u.net/events/example/?page=2</loc></url>
</urlset>"""

    result = rewrite_sitemap_urls(source, "https://www.python.or.kr")

    assert b"https://www.python.or.kr/events/example/?page=2" in result
    assert b"pk-staging.iz4u.net" not in result


@pytest.mark.parametrize(
    "public_url",
    [
        "www.python.or.kr",
        "ftp://www.python.or.kr",
        "https://www.python.or.kr/path",
        "https://user@example.test",
        "https://www.python.or.kr:invalid",
    ],
)
def test_rewrite_sitemap_urls_rejects_non_origin_values(public_url):
    with pytest.raises(ValueError):
        rewrite_sitemap_urls(b"<urlset />", public_url)


def test_static_html_robots_content_is_production_policy(settings):
    settings.BAKERY_PUBLIC_URL = "https://www.python.or.kr"

    assert RobotsTemplateView().get_content() == (
        b"User-agent: *\nAllow: /\nSitemap: https://www.python.or.kr/sitemap.xml"
    )


def test_static_html_robots_uses_custom_bakery_origin(settings):
    settings.BAKERY_PUBLIC_URL = "https://preview.example.test:8443/"

    assert RobotsTemplateView().get_content() == (
        b"User-agent: *\nAllow: /\n"
        b"Sitemap: https://preview.example.test:8443/sitemap.xml"
    )


def test_sitemap_request_uses_runtime_allowed_host(settings):
    settings.ALLOWED_HOSTS = ["pk-staging.iz4u.net"]
    settings.BAKERY_PUBLIC_URL = "https://www.python.or.kr"

    assert sitemap_request_host() == "pk-staging.iz4u.net"


@pytest.mark.django_db
def test_static_sitemap_works_with_restrictive_allowed_hosts(settings):
    settings.ALLOWED_HOSTS = ["pk-staging.iz4u.net"]
    settings.BAKERY_PUBLIC_URL = "https://www.python.or.kr"

    content = SitemapTemplateView().get_content()

    assert b"https://www.python.or.kr/" in content
    assert b"pk-staging.iz4u.net" not in content


def test_dynamic_robots_blocks_staging_crawlers(client):
    response = client.get("/robots.txt")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    assert response.content == b"User-agent: *\nDisallow: /"

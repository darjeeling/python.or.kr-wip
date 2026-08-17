from datetime import date, timedelta

import pytest
from django.test import RequestFactory
from wagtail.models import Page, Site

from .models import PKBlog, PKBlogMain, PKHomePage


def create_blog_tree(suffix="test"):
    root = Page.get_first_root_node()
    home = PKHomePage(title="Home", slug=f"home-{suffix}")
    root.add_child(instance=home)
    blog_main = PKBlogMain(title="블로그", slug=f"blog-{suffix}")
    home.add_child(instance=blog_main)
    return home, blog_main


def create_post(parent, title, slug, post_date=None, **kwargs):
    post = PKBlog(
        title=title,
        slug=slug,
        date=post_date or date.today(),
        content="<p>테스트 블로그 본문입니다.</p>",
        **kwargs,
    )
    parent.add_child(instance=post)
    return post


@pytest.mark.django_db
class TestPKBlogModels:
    def test_page_type_hierarchy(self):
        assert PKBlogMain.parent_page_types == ["pythonkr.PKHomePage"]
        assert PKBlogMain.subpage_types == ["pythonkr.PKBlog"]
        assert PKBlog.parent_page_types == ["pythonkr.PKBlogMain"]
        assert PKBlog.subpage_types == []
        assert "pythonkr.PKBlogMain" in PKHomePage.subpage_types

    def test_reading_time_is_calculated_with_one_minute_minimum(self):
        _, blog_main = create_blog_tree("reading-time")
        post = create_post(blog_main, "짧은 글", "short-post")

        assert post.reading_time == 1

    def test_seo_description_prefers_explicit_value_then_summary(self):
        _, blog_main = create_blog_tree("seo")
        post = create_post(
            blog_main,
            "SEO 글",
            "seo-post",
            summary="목록과 검색에 사용할 요약",
        )

        assert post.get_seo_description() == "목록과 검색에 사용할 요약"
        assert post.get_social_description() == "목록과 검색에 사용할 요약"

        post.search_description = "직접 입력한 SEO 설명"
        assert post.get_seo_description() == "직접 입력한 SEO 설명"

    def test_summary_is_truncated_for_seo_description(self):
        _, blog_main = create_blog_tree("long-summary")
        post = create_post(
            blog_main,
            "긴 요약 글",
            "long-summary-post",
            summary="가" * 200,
        )

        assert post.get_seo_description() == ("가" * 160) + "…"


@pytest.mark.django_db
class TestPKBlogPages:
    def test_context_scopes_live_posts_and_orders_newest_first(self):
        home, blog_main = create_blog_tree("context")
        old_post = create_post(
            blog_main,
            "오래된 글",
            "old-post",
            post_date=date.today() - timedelta(days=1),
        )
        newest_post = create_post(blog_main, "최신 글", "newest-post")
        draft_post = create_post(
            blog_main,
            "비공개 글",
            "draft-post",
            post_date=date.today() + timedelta(days=1),
            live=False,
        )

        other_main = PKBlogMain(title="다른 블로그", slug="other-blog")
        home.add_child(instance=other_main)
        create_post(
            other_main,
            "다른 목록의 글",
            "other-post",
            post_date=date.today() + timedelta(days=2),
        )

        context = blog_main.get_context(RequestFactory().get("/blog/"))

        assert context["blog_hero"] == newest_post
        assert list(context["blog_posts"]) == [old_post]
        assert draft_post not in context["blog_posts"]

    def test_empty_context_has_no_hero(self):
        _, blog_main = create_blog_tree("empty")

        context = blog_main.get_context(RequestFactory().get("/blog/"))

        assert context["blog_hero"] is None
        assert list(context["blog_posts"]) == []

    def test_list_and_detail_templates_render_fallbacks_and_metadata(self):
        home, blog_main = create_blog_tree("render")
        post = create_post(
            blog_main,
            "렌더링할 글",
            "render-post",
            author="파이썬 사용자",
            summary="렌더링 테스트 요약",
        )
        Site.objects.update_or_create(
            hostname="testserver",
            port=80,
            defaults={"root_page": home, "site_name": "Python Korea"},
        )
        request = RequestFactory().get("/blog/", HTTP_HOST="testserver")

        list_response = blog_main.serve(request)
        list_response.render()
        detail_response = post.serve(request)
        detail_response.render()

        list_html = list_response.content.decode()
        detail_html = detail_response.content.decode()
        assert "렌더링할 글" in list_html
        assert "pythonkr/pythonkr-badge.png" in list_html
        assert '<meta name="description" content="렌더링 테스트 요약">' in detail_html
        assert 'property="og:type" content="article"' in detail_html
        assert "Facebook에 공유" in detail_html
        assert "블로그 목록으로 돌아가기" in detail_html

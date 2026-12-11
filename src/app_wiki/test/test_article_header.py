from datetime import datetime, timezone
from types import SimpleNamespace

from django.template.loader import render_to_string
from django.test import SimpleTestCase
from django.utils.formats import localize
from django.utils.timezone import template_localtime


class WikiArticleHeaderTests(SimpleTestCase):
    def setUp(self):
        self.article = SimpleNamespace(
            date=datetime(2026, 12, 6, 17, 7, tzinfo=timezone.utc),
            user="article-header-author",
        )

    def test_view_header_shows_muted_metadata_before_menu(self):
        html = render_to_string(
            "app_wiki/common/page-header.html",
            {"active": "view", "article": self.article},
        )
        self.assertIn('class="wiki-article-meta text-muted"', html)
        self.assertIn(localize(template_localtime(self.article.date)), html)
        self.assertIn(self.article.user, html)
        self.assertLess(html.index("wiki-article-meta"), html.index("wiki-page-menu"))

    def test_other_modes_do_not_show_metadata(self):
        for active in ["edit", "history", "images", "files", ""]:
            with self.subTest(active=active):
                html = render_to_string(
                    "app_wiki/common/page-header.html",
                    {"active": active, "article": self.article},
                )
                self.assertNotIn("wiki-article-meta", html)
                self.assertNotIn(self.article.user, html)

    def test_article_card_has_no_footer(self):
        html = render_to_string("app_wiki/details/block.html")
        self.assertNotIn("card-footer", html)

from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from app_wiki.models import Article, ArticleBody, Struct


class WikiDesignTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="wiki-design-test", is_staff=True
        )
        cls.struct = Struct.objects.create()
        cls.article = Article.objects.create(
            struct=cls.struct,
            user=cls.user,
            title="Проверка дизайна",
            body=ArticleBody.objects.create(body="Содержимое страницы"),
        )

    def test_design_container_on_all_document_pages(self):
        self.client.force_login(self.user)
        for name in ["view", "edit", "history", "images-index", "files-index"]:
            with self.subTest(page=name):
                response = self.client.get(
                    reverse(f"app_wiki:{name}", args=[self.struct.pk])
                )
                self.assertContains(response, 'data-wiki-design="adminlte"', count=1)
                self.assertContains(response, "app_wiki/css/wiki-design.css", count=1)
                self.assertContains(response, 'class="app-footer"')
                self.assertContains(response, 'class="app-main"')

    def test_editor_uses_one_form_and_current_markdown_editor_for_both_designs(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("app_wiki:edit", args=[self.struct.pk]))
        self.assertContains(response, 'id="wikiEditorForm"', count=1)
        self.assertContains(response, 'id="id_body"', count=1)
        self.assertContains(response, 'id="editorSave"', count=1)
        self.assertContains(response, 'class="wiki-admin-editor-title"')
        self.assertContains(response, 'class="wiki-editor-field-label" for="id_title"')
        self.assertContains(response, 'class="wiki-editor-field-label" for="id_body"')
        self.assertContains(response, "wiki-admin-editor-cancel")
        self.assertContains(response, "node_modules/markdown-text-editor/dist/markdown-text-editor.min.js")
        self.assertContains(response, "Содержимое страницы</textarea>")

    def test_editor_status_precedes_right_aligned_menu(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("app_wiki:edit", args=[self.struct.pk]))
        html = response.content.decode()
        self.assertLess(html.index('id="editorSaveStatus"'), html.index('class="wiki-admin-editor-title"'))

    def test_editor_preserves_document_columns(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("app_wiki:edit", args=[self.struct.pk]))
        self.assertContains(response, 'class="col-12 col-lg-9 mb-3 wiki-main"')
        self.assertContains(response, 'class="col-12 col-lg-3 wiki-navigation"')

    def test_editor_keeps_page_actions(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("app_wiki:edit", args=[self.struct.pk]))
        self.assertContains(response, '>Изменить</button>')
        self.assertContains(response, reverse("app_wiki:move", args=[self.struct.pk]))
        self.assertContains(response, reverse("app_wiki:delete", args=[self.struct.pk]))

    def test_document_pages_share_card_header(self):
        self.client.force_login(self.user)
        for name in ["view", "history", "images-index", "files-index"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(f"app_wiki:{name}", args=[self.struct.pk]))
                self.assertContains(response, "wiki-page-card")
                self.assertContains(response, "wiki-page-header-row", count=1)
                self.assertContains(response, 'class="wiki-page-menu"', count=1)


class WikiDesignTemplateTests(SimpleTestCase):
    def test_search_and_first_article_templates_have_design_container(self):
        request = RequestFactory().get("/wiki/")
        for template in ["search/index.html", "create_root.html"]:
            with self.subTest(template=template):
                html = render_to_string(f"app_wiki/{template}", {"request": request})
                self.assertIn('data-wiki-design="adminlte"', html)

    def test_styles_do_not_target_site_shell(self):
        for asset in ["wiki-design.css", "confluence-editor.css"]:
            css = Path(finders.find(f"app_wiki/css/{asset}")).read_text()
            for selector in [".app-sidebar", ".app-header", ".app-footer", ".app-main", "body."]:
                self.assertNotIn(selector, css)

    def test_focus_is_limited_to_editor_shell(self):
        script = Path(finders.find("app_wiki/js/confluence-editor.js")).read_text()
        self.assertNotIn("document.body.classList", script)
        self.assertIn("form.closest('.wiki-editor-shell')", script)

    def test_package_base_does_not_add_switch_or_touch_navbar(self):
        import app_wiki

        template = (Path(app_wiki.__file__).parent / "templates/app_wiki/base.html").read_text()
        self.assertIn("block wiki_design_controls", template)
        self.assertNotIn("design-switch.html", template)
        self.assertNotIn("wiki-design.js", template)

    def test_editor_height_is_recalculated_without_changing_markdown(self):
        script = Path(finders.find("app_wiki/js/confluence-editor.js")).read_text()
        self.assertIn("window.addEventListener('resize', fitEditor)", script)
        self.assertIn("--wiki-editor-input-height", script)
        self.assertIn("Math.max(120, available - otherHeight)", script)
        self.assertIn("form.querySelector('.markdown-editor-wrapper')", script)
        self.assertIn("sizeObserver.observe(form)", script)

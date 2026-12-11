from app_wiki.models import Article, ArticleBody, Struct
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class WikiBodyEditorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            username="wiki-body-editor", is_staff=True
        )
        cls.struct = Struct.objects.create()
        cls.article = Article.objects.create(
            struct=cls.struct,
            user=cls.staff,
            title="Статья",
            body=ArticleBody.objects.create(body="Исходный текст"),
        )

    def test_edit_page_has_large_modal_editor_without_extra_form_field(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("app_wiki:edit", args=[self.struct.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="wikiBodyEditorModal"', count=1)
        self.assertContains(response, 'modal-dialog-centered modal-fullscreen-sm-down wiki-body-editor-dialog')
        self.assertContains(response, 'id="wikiBodyEditorApply"')
        self.assertContains(response, 'data-bs-dismiss="modal">Отмена')
        self.assertContains(response, 'name="body"', count=1)
        self.assertContains(response, 'id="wikiBodyEditorText"')
        self.assertContains(response, 'id="wikiBodyEditorTitle">Статья</h2>')
        self.assertContains(response, 'class="btn-close" data-bs-dismiss="modal" aria-label="Закрыть"')
        html = response.content.decode()
        footer = html.index('class="modal-footer gap-3 flex-wrap"')
        self.assertGreater(html.index('id="wikiBodyEditorApply"'), footer)
        self.assertGreater(html.index('id="wikiBodyEditorHint"'), footer)
        for asset in ("app_wiki/js/wiki-body-editor.js", "app_wiki/css/wiki-body-editor.css"):
            self.assertContains(response, asset)
            self.assertIsNotNone(finders.find(asset))
        self.assertEqual(Article.objects.count(), 1)
        self.article.refresh_from_db()
        self.assertEqual(self.article.body_text, "Исходный текст")

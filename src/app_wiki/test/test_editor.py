from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from app_wiki.models import Article, ArticleBody, Struct


class ConfluenceEditorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="editor-test", is_staff=True)
        cls.struct = Struct.objects.create()
        cls.article = Article.objects.create(
            struct=cls.struct, user=cls.user, title='Тест <страницы>',
            body=ArticleBody.objects.create(body='**Текст**')
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse('app_wiki:edit', args=[self.struct.pk])

    def test_editor_has_controls_and_escaped_content(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'id="wikiEditorForm"')
        self.assertContains(response, 'id="editorFocus"')
        self.assertContains(response, 'id="previewBtn"')
        self.assertContains(response, 'app_wiki/css/wiki-content.css')
        self.assertContains(response, 'id="previewContent" class="wiki-content"')
        self.assertContains(response, 'Тест &lt;страницы&gt;')
        self.assertNotContains(response, 'value="delete"')
        self.assertContains(response, 'nav nav-tabs')
        self.assertContains(response, 'nav-link active" aria-current="page" href="' + self.url)

    def test_save_creates_version_and_returns_to_document(self):
        response = self.client.post(self.url, {
            'title': 'Новое название', 'body': 'Новый текст', 'changes': 'Уточнение',
        })
        self.assertRedirects(response, reverse('app_wiki:view', args=[self.struct.pk]))
        self.assertEqual(self.struct.article_set.count(), 2)
        self.article.refresh_from_db()
        self.assertEqual(self.article.body_text, '**Текст**')

    def test_invalid_title_preserves_body(self):
        response = self.client.post(self.url, {'title': '', 'body': 'Не потерять текст'})
        self.assertContains(response, 'Не удалось сохранить страницу')
        self.assertContains(response, 'Не потерять текст')
        self.assertEqual(self.struct.article_set.count(), 1)

    def test_static_assets_available(self):
        for asset in [
            'app_wiki/css/confluence-editor.css',
            'app_wiki/js/confluence-editor.js',
            'app_wiki/css/wiki-content.css',
            'node_modules/markdown-text-editor/dist/markdown-text-editor.css',
            'node_modules/markdown-text-editor/dist/markdown-text-editor.min.js',
            'node_modules/markdown-text-editor/locale/ru.js',
        ]:
            self.assertIsNotNone(finders.find(asset))

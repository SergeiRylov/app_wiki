from app_wiki.models import Article, ArticleBody, Struct
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import Client, TestCase
from django.urls import reverse


class WikiPreviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(username="wiki-preview", is_staff=True)
        cls.reader = get_user_model().objects.create_user(username="wiki-preview-reader")
        cls.struct = Struct.objects.create()
        cls.article = Article.objects.create(
            struct=cls.struct, user=cls.staff, title="Исходный заголовок",
            body=ArticleBody.objects.create(body="Исходный текст")
        )

    def setUp(self):
        self.client.force_login(self.staff)
        self.url = reverse("app_wiki:preview", args=[self.struct.pk])

    def test_preview_renders_unsaved_markdown_without_writing(self):
        response = self.client.post(self.url, {"body": "## Новый текст\n\n**Важно**"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("<h2>Новый текст</h2>", response.json()["html"])
        self.assertIn("<strong>Важно</strong>", response.json()["html"])
        self.assertEqual(Article.objects.count(), 1)
        self.article.refresh_from_db()
        self.assertEqual(self.article.body_text, "Исходный текст")

    def test_empty_preview(self):
        self.assertEqual(self.client.post(self.url, {"body": ""}).json(), {"html": ""})

    def test_unsafe_html_and_links_are_not_rendered(self):
        response = self.client.post(self.url, {
            "body": '<script>alert(1)</script>\n\n[x](javascript:alert(1))',
        })
        html = response.json()["html"]
        self.assertNotIn("<script>", html)
        self.assertNotIn('href="javascript:', html)

    def test_only_post_is_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_access_requires_staff(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url, {"body": "text"}).status_code, 302)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(self.url, {"body": "text"}).status_code, 403)

    def test_missing_and_inactive_struct(self):
        self.assertEqual(self.client.post(
            reverse("app_wiki:preview", args=[999999]), {"body": "text"}
        ).status_code, 404)
        self.struct.is_active = False
        self.struct.save()
        self.assertEqual(self.client.post(self.url, {"body": "text"}).status_code, 404)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(client.post(self.url, {"body": "text"}).status_code, 403)

    def test_edit_page_has_preview_controls(self):
        response = self.client.get(reverse("app_wiki:edit", args=[self.struct.pk]))
        self.assertContains(response, f'data-preview-url="{self.url}"')
        self.assertContains(response, 'id="previewModal"')
        self.assertContains(response, 'class="modal-title text-break" id="previewModalLabel"')
        self.assertNotContains(response, 'id="previewTitle"')
        self.assertContains(response, 'id="previewClose"')
        self.assertContains(response, 'class="p-5 text-center text-body-secondary"')
        self.assertContains(response, "app_wiki/js/article-preview.js")
        self.assertIsNotNone(finders.find("app_wiki/js/article-preview.js"))

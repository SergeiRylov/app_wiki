from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image as PillowImage
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from app_wiki.models import Article, ArticleBody, File, Image, Struct


class ArticleBodyTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="body-editor", is_staff=True)
        self.client.force_login(self.user)
        self.page = Struct.objects.create()
        self.body = ArticleBody.objects.create(body="## Исходный текст\n\nТекст  ")
        self.article = Article.objects.create(
            struct=self.page, user=self.user, title="Статья", body=self.body,
            data={"oper": "move"}, changes="Перенос",
        )
        self.file = File.objects.create(article=self.article, user=self.user, file="test/file.txt")
        self.image = Image.objects.create(article=self.article, user=self.user, file="test/image.png")
        self.url = reverse("app_wiki:edit", args=[self.page.pk])
        self.media = TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def save_article(self, **changes):
        data = {"title": "Статья", "body": self.body.body, "changes": ""}
        data.update(changes)
        return self.client.post(self.url, data)

    def assert_same_body(self):
        latest = self.page.get_article()
        self.assertEqual(latest.body_id, self.body.pk)
        self.assertEqual(ArticleBody.objects.count(), 1)
        return latest

    def test_copy_keeps_source_object_and_shares_text(self):
        original_pk = self.article.pk
        new = self.article.copy(user=self.user)
        self.assertEqual(self.article.pk, original_pk)
        self.assertNotEqual(new.pk, original_pk)
        self.assertIsNone(new.data)
        self.assertIsNone(new.changes)
        self.assert_same_body()
        self.assertEqual(new.file_set.get().file.name, self.file.file.name)
        self.assertEqual(new.image_set.get().file.name, self.image.file.name)

    def test_text_change_preserves_previous_text_and_attachments(self):
        self.assertEqual(self.save_article(body="Новый текст").status_code, 302)
        latest = self.page.get_article()
        self.assertNotEqual(latest.body_id, self.body.pk)
        self.assertEqual(latest.body_text, "Новый текст")
        self.body.refresh_from_db()
        self.assertEqual(self.body.body, "## Исходный текст\n\nТекст  ")
        self.assertEqual(latest.file_set.get().file.name, self.file.file.name)
        self.assertEqual(latest.image_set.get().file.name, self.image.file.name)
        self.assertEqual(ArticleBody.objects.count(), 2)

    def test_title_change_reuses_text(self):
        self.save_article(title="Новое имя")
        self.assertEqual(self.assert_same_body().title, "Новое имя")

    def test_unchanged_submission_creates_nothing(self):
        self.save_article()
        self.assertEqual(Article.objects.count(), 1)
        self.assert_same_body()

    def test_clear_text_keeps_old_body(self):
        self.save_article(body="")
        self.assertEqual(self.page.get_article().body_text, "")
        self.assertEqual(ArticleBody.objects.count(), 2)
        self.body.refresh_from_db()
        self.assertTrue(self.body.body)

    def test_attachment_operations_reuse_text(self):
        for kind, model, original in (("files", File, self.file), ("images", Image, self.image)):
            with self.subTest(kind=kind):
                buffer = BytesIO()
                PillowImage.new("RGB", (1, 1)).save(buffer, format="PNG")
                upload = SimpleUploadedFile("upload.png", buffer.getvalue(), content_type="image/png")
                response = self.client.post(
                    reverse(f"app_wiki:{kind}-add", args=[self.page.pk]),
                    {"files": upload, "description": "Добавлено"}, HTTP_REFERER=self.url,
                )
                self.assertEqual(response.status_code, 302)
                latest = self.assert_same_body()
                attachment = model.objects.get(article=latest, file=original.file.name)
                url = reverse(f"app_wiki:{kind}-edit", args=[self.page.pk, attachment.pk])
                self.assertEqual(self.client.post(url, {"description": "Описание"},
                                                 HTTP_REFERER=self.url).status_code, 302)
                latest = self.assert_same_body()
                attachment = model.objects.get(article=latest, file=original.file.name)
                self.assertEqual(attachment.description, "Описание")
                url = reverse(f"app_wiki:{kind}-edit", args=[self.page.pk, attachment.pk])
                self.client.post(url, {"submit": "delete"}, HTTP_REFERER=self.url)
                latest = self.assert_same_body()
                self.assertFalse(model.objects.filter(article=latest, file=original.file.name).exists())
                self.assertTrue(model.objects.filter(pk=original.pk).exists())

    def test_move_reuses_text(self):
        parent = Struct.objects.create()
        Article.objects.create(struct=parent, user=self.user, title="Родитель")
        response = self.client.post(reverse("app_wiki:move", args=[self.page.pk]), {"parent": parent.pk})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.assert_same_body().data["oper"], "move")

    def test_delete_root_reuses_text_and_redirects(self):
        response = self.client.post(reverse("app_wiki:delete", args=[self.page.pk]))
        self.assertRedirects(response, reverse("app_wiki:root"), fetch_redirect_response=False)
        self.assertEqual(self.assert_same_body().data, {"oper": "delete"})
        self.page.refresh_from_db()
        self.assertFalse(self.page.is_active)

    def test_failed_save_rolls_back_snapshot_and_text(self):
        with patch.object(ArticleBody.objects, "create", side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                self.save_article(body="Новый текст")
        self.assertEqual(Article.objects.count(), 1)
        self.assertEqual(File.objects.count(), 1)
        self.assertEqual(Image.objects.count(), 1)
        self.assert_same_body()

    def test_view_search_and_root_creation(self):
        self.article.file_set.all().delete()
        self.article.image_set.all().delete()
        self.assertContains(self.client.get(reverse("app_wiki:view", args=[self.page.pk])),
                            "<h2>Исходный текст</h2>", html=True)
        self.assertContains(self.client.get(reverse("app_wiki:search"), {"search": "Исходный"}),
                            "Статья")
        self.assertEqual(ArticleBody.objects.count(), 1)

    def test_root_form_creates_text(self):
        from app_wiki.forms import ArticleCreateRootForm

        form = ArticleCreateRootForm({"title": "Корень", "body": "Первый текст"},
                                     instance=Article(struct=self.page, user=self.user))
        self.assertTrue(form.is_valid(), form.errors)
        article = form.save()
        self.assertEqual(article.body_text, "Первый текст")

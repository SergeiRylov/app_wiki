from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image as PillowImage
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from app_wiki.models import Article, File, Image, Struct


class AttachmentTests(TestCase):
    def setUp(self):
        media = TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.user = get_user_model().objects.create_user(username="attachments", is_staff=True)
        self.client.force_login(self.user)
        self.struct = Struct.objects.create()
        self.article = Article.objects.create(struct=self.struct, user=self.user, title="Статья")

    def upload(self, route="files-add"):
        buffer = BytesIO()
        PillowImage.new("RGB", (10, 10)).save(buffer, format="PNG")
        return self.client.post(reverse(f"app_wiki:{route}", args=[self.struct.pk]), {
            "files": [
                SimpleUploadedFile("picture.png", buffer.getvalue(), content_type="text/plain"),
                SimpleUploadedFile("document.pdf", b"%PDF-test"),
                SimpleUploadedFile("fake.png", b"not an image", content_type="image/png"),
            ],
            "description": "Полная подпись вложения",
        })

    def test_mixed_upload_detects_content_and_preserves_history(self):
        self.assertEqual(self.upload().status_code, 302)
        article = self.struct.get_article()
        self.assertEqual(article.image_set.count(), 1)
        self.assertEqual(article.file_set.count(), 2)
        self.assertEqual(self.article.file_set.count(), 0)
        self.assertEqual(self.article.image_set.count(), 0)
        self.assertEqual(article.image_set.get().description, "Полная подпись вложения")

    def test_legacy_upload_uses_same_detection(self):
        self.upload("images-add")
        self.assertEqual(Image.objects.count(), 1)
        self.assertEqual(File.objects.count(), 2)

    def test_shared_gallery_and_compact_view(self):
        self.upload()
        page = self.client.get(reverse("app_wiki:files-index", args=[self.struct.pk]))
        self.assertNotContains(page, f'href="{reverse("app_wiki:images-index", args=[self.struct.pk])}"')
        self.assertContains(page, "picture.png")
        self.assertContains(page, "document.pdf")
        view = self.client.get(reverse("app_wiki:view", args=[self.struct.pk]))
        self.assertContains(view, "row-cols-xl-6")
        self.assertContains(view, "object-fit: contain")
        self.assertContains(view, 'title="Полная подпись вложения"')
        self.assertContains(view, f'title="http://testserver{settings.MEDIA_URL}')

    def test_gallery_uses_direct_file_urls(self):
        self.upload()
        image = Image.objects.get()
        response = self.client.get(reverse("app_wiki:view", args=[self.struct.pk]))
        self.assertContains(response, f'href="{image.file.url}"')
        self.assertContains(response, f'src="{image.file.url}"')
        self.assertContains(response, 'target="_blank"')

    def test_caption_prefers_description_and_falls_back_to_filename(self):
        from django.template.loader import render_to_string

        self.upload()
        for attachment, template, key in (
            (Image.objects.get(), "images/card.html", "image"),
            (File.objects.first(), "files/card.html", "file"),
        ):
            for description in ("Описание вложения", "", None):
                with self.subTest(kind=key, description=description):
                    attachment.description = description
                    html = render_to_string(f"app_wiki/{template}", {
                        key: attachment, "struct": self.struct, "url": "view",
                    })
                    caption = html.split("<figcaption", 1)[1].split("</figcaption>", 1)[0]
                    expected = description or attachment.file.name.rsplit("/", 1)[-1]
                    self.assertIn(f'title="{expected}"', caption)
                    self.assertIn(f'>{expected}</p>', caption)
                    self.assertEqual(caption.count("<p "), 1)
                    if description:
                        self.assertNotIn(attachment.file.name.rsplit("/", 1)[-1], caption)

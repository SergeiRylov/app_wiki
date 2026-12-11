from app_wiki.models import Article, ArticleBody, Struct
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class WikiTableTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(username="wiki-tables", is_staff=True)
        cls.page = Struct.objects.create()
        cls.key = "v=DKIM1; p=" + "A" * 600
        cls.article = Article.objects.create(
            struct=cls.page,
            user=cls.staff,
            title="DNS",
            body=ArticleBody.objects.create(
                body="Текст перед таблицей.\n\n"
                "| Поддомен | Тип | Значение |\n"
                "| --- | --- | --- |\n"
                f"| `retail._domainkey` | TXT | `{cls.key}` |\n\n"
                "Текст после таблицы."
            ),
        )

    def test_article_uses_scoped_table_styles_without_changing_content(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("app_wiki:view", args=[self.page.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "app_wiki/details/block.html")
        self.assertContains(response, 'class="card-body m-0 p-0"')
        self.assertContains(response, 'class="wiki-content"')
        self.assertContains(response, "app_wiki/css/wiki-content.css")
        self.assertContains(response, "<table>")
        self.assertContains(response, f"<code>{self.key}</code>")
        self.assertContains(response, "Текст перед таблицей.")
        self.assertContains(response, "Текст после таблицы.")
        self.assertContains(response, reverse("app_wiki:edit", args=[self.page.pk]))
        self.assertIsNotNone(finders.find("app_wiki/css/wiki-content.css"))
        self.assertEqual(Article.objects.count(), 1)

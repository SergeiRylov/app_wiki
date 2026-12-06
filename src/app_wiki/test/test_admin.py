from django.apps import apps
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app_wiki.models import Article, ArticleBody, Struct


class WikiAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(
            username="wiki-admin", email="admin@example.test", password="test-password"
        )
        cls.body = ArticleBody.objects.create(body="Текст для просмотра в админке")
        cls.page = Struct.objects.create()
        cls.article = Article.objects.create(
            struct=cls.page, user=cls.user, title="Административная статья", body=cls.body
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_all_wiki_models_registered_and_accessible(self):
        response = self.client.get(reverse("admin:app_list", args=["app_wiki"]))
        self.assertEqual(response.status_code, 200)
        for model in apps.get_app_config("app_wiki").get_models():
            with self.subTest(model=model.__name__):
                self.assertTrue(admin.site.is_registered(model))
                url = reverse(f"admin:app_wiki_{model._meta.model_name}_changelist")
                self.assertContains(response, url)
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_article_and_body_details(self):
        for obj in (self.article, self.body):
            with self.subTest(model=obj._meta.model_name):
                url = reverse(f"admin:app_wiki_{obj._meta.model_name}_change", args=[obj.pk])
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_body_search(self):
        response = self.client.get(reverse("admin:app_wiki_articlebody_changelist"),
                                   {"q": "просмотра"})
        self.assertContains(response, self.body.body)

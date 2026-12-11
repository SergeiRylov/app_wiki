from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from app_wiki.models import Article, ArticleBody, Struct


class ArticleMenuTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(username="menu-staff", is_staff=True)
        cls.reader = get_user_model().objects.create_user(username="menu-reader")
        cls.page = Struct.objects.create()
        Article.objects.create(
            struct=cls.page, user=cls.staff, title="Статья",
            body=ArticleBody.objects.create(body="Текст"),
        )

    def setUp(self):
        self.client.force_login(self.staff)
        self.url = reverse("app_wiki:delete", args=[self.page.pk])

    def test_article_menu_has_dropdown_and_red_delete(self):
        response = self.client.get(reverse("app_wiki:view", args=[self.page.pk]))
        self.assertContains(response, 'aria-expanded="false">Изменить</button>')
        self.assertContains(response, 'class="dropdown-item modal-link" href="{}"'.format(
            reverse("app_wiki:move", args=[self.page.pk]),
        ))
        self.assertContains(response, f'class="dropdown-item text-danger modal-link" href="{self.url}"')

    def test_editor_delete_uses_confirmation_link_not_form_submit(self):
        response = self.client.get(reverse("app_wiki:edit", args=[self.page.pk]))
        self.assertContains(response, f'class="dropdown-item text-danger modal-link" href="{self.url}"')
        self.assertNotContains(response, 'value="delete"')
        self.assertNotContains(response, '>Удалить</button>')

    def test_confirmation_does_not_delete(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Удалить статью")
        self.page.refresh_from_db()
        self.assertTrue(self.page.is_active)
        self.assertEqual(self.page.article_set.count(), 1)

    def test_post_soft_deletes_and_records_history(self):
        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("app_wiki:root"), fetch_redirect_response=False)
        self.page.refresh_from_db()
        self.assertFalse(self.page.is_active)
        self.assertEqual(self.page.article_set.count(), 2)
        self.assertEqual(self.page.get_article().data, {"oper": "delete"})

    def test_children_prevent_deletion(self):
        Struct.objects.create(parent=self.page)
        response = self.client.post(self.url)
        self.assertContains(response, "Нельзя удалить статью с дочерними страницами")
        self.assertNotContains(response, 'class="btn btn-danger"')
        self.page.refresh_from_db()
        self.assertTrue(self.page.is_active)
        self.assertEqual(self.page.article_set.count(), 1)

    def test_delete_requires_staff_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(client.post(self.url).status_code, 403)
        self.client.force_login(self.reader)
        for method in (self.client.get, self.client.post):
            self.assertEqual(method(self.url).status_code, 403)
        self.client.logout()
        for method in (self.client.get, self.client.post):
            self.assertEqual(method(self.url).status_code, 302)

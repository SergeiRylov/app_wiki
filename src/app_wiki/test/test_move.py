from unittest.mock import patch

from app_wiki.forms import ArticleMoveForm
from app_wiki.models import Article, ArticleBody, File, Image, Struct
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class WikiArticleMoveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(username="wiki-mover", is_staff=True)
        cls.user = get_user_model().objects.create_user(username="wiki-reader")
        cls.old_parent = cls.make_page("Старый родитель")
        cls.new_parent = cls.make_page("Новый родитель")
        cls.page = cls.make_page("Статья", cls.old_parent)
        cls.child = cls.make_page("Дочерняя", cls.page)
        cls.inactive = cls.make_page("Удалённая")
        cls.inactive.is_active = False
        cls.inactive.save()

    @classmethod
    def make_page(cls, title, parent=None):
        struct = Struct.objects.create(parent=parent)
        Article.objects.create(struct=struct, user=cls.staff, title=title,
                               body=ArticleBody.objects.create(body="Содержимое"))
        return struct

    def setUp(self):
        self.client.force_login(self.staff)
        self.url = reverse("app_wiki:move", args=[self.page.pk])

    def test_get_does_not_move_and_offers_only_valid_parents(self):
        count = Article.objects.count()
        response = self.client.get(self.url)
        self.assertContains(response, "Переместить статью")
        form = response.context["form"]
        self.assertEqual(form["parent"].value(), self.old_parent.pk)
        self.assertCountEqual(
            form.fields["parent"].queryset, [self.old_parent, self.new_parent]
        )
        self.page.refresh_from_db()
        self.assertEqual(self.page.parent_id, self.old_parent.pk)
        self.assertEqual(Article.objects.count(), count)

    def test_menu_contains_move_link(self):
        response = self.client.get(reverse("app_wiki:view", args=[self.page.pk]))
        self.assertContains(response, f'href="{self.url}"')

    def test_navigation_includes_other_active_roots(self):
        self.page.refresh_from_db()
        navigation = self.page.get_navigation()
        self.assertIn(self.new_parent, navigation)
        self.assertNotIn(self.inactive, navigation)

    def test_wiki_entry_skips_inactive_first_root(self):
        self.old_parent.is_active = False
        self.old_parent.save()
        response = self.client.get(reverse("app_wiki:root"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["struct"].is_active)
        self.assertNotEqual(response.context["struct"].pk, self.old_parent.pk)

    def test_move_preserves_branch_content_history_and_attachments(self):
        original = self.page.get_article()
        file = File.objects.create(article=original, user=self.staff, file="test/document.txt")
        image = Image.objects.create(article=original, user=self.staff, file="test/image.png")
        response = self.client.post(self.url, {"parent": self.new_parent.pk})
        self.assertRedirects(
            response, reverse("app_wiki:view", args=[self.page.pk]), fetch_redirect_response=False
        )
        self.page.refresh_from_db()
        self.child.refresh_from_db()
        self.new_parent.refresh_from_db()
        self.assertEqual(self.page.parent_id, self.new_parent.pk)
        self.assertEqual(self.child.parent_id, self.page.pk)
        self.assertTrue(self.child.is_descendant_of(self.new_parent))
        self.assertEqual(self.page.article_set.count(), 2)
        latest = self.page.get_article()
        self.assertEqual((latest.title, latest.body), (original.title, original.body))
        self.assertEqual(latest.user, self.staff)
        self.assertEqual(latest.data, {
            "oper": "move", "old_parent_id": self.old_parent.pk,
            "new_parent_id": self.new_parent.pk,
            "old_parent_title": "Старый родитель",
            "new_parent_title": "Новый родитель",
        })
        self.assertIn("Статья перемещена", latest.changes)
        self.assertEqual(latest.file_set.get().file.name, file.file.name)
        self.assertEqual(latest.image_set.get().file.name, image.file.name)
        self.assertEqual(original.file_set.count(), 1)
        self.assertEqual(original.image_set.count(), 1)

    def test_move_to_top_level(self):
        response = self.client.post(self.url, {"parent": ""})
        self.assertEqual(response.status_code, 302)
        self.page.refresh_from_db()
        self.child.refresh_from_db()
        self.assertIsNone(self.page.parent_id)
        self.assertEqual(self.page.level, 0)
        self.assertEqual(self.child.level, 1)
        self.assertTrue(self.child.is_descendant_of(self.page))

    def test_move_root_to_another_tree(self):
        response = self.client.post(
            reverse("app_wiki:move", args=[self.old_parent.pk]),
            {"parent": self.new_parent.pk},
        )
        self.assertEqual(response.status_code, 302)
        self.old_parent.refresh_from_db()
        self.child.refresh_from_db()
        self.new_parent.refresh_from_db()
        self.assertEqual(self.old_parent.parent_id, self.new_parent.pk)
        self.assertTrue(self.child.is_descendant_of(self.new_parent))

    def test_invalid_parents_are_rejected_without_changes(self):
        count = Article.objects.count()
        for parent in (self.page.pk, self.child.pk, self.inactive.pk, 999999, "invalid"):
            with self.subTest(parent=parent):
                response = self.client.post(self.url, {"parent": parent})
                self.assertEqual(response.status_code, 200)
                self.assertIn("parent", response.context["form"].errors)
                self.page.refresh_from_db()
                self.assertEqual(self.page.parent_id, self.old_parent.pk)
                self.assertEqual(Article.objects.count(), count)

    def test_unchanged_parent_does_not_create_version(self):
        count = Article.objects.count()
        self.client.post(self.url, {"parent": self.old_parent.pk})
        self.assertEqual(Article.objects.count(), count)

    def test_failed_version_rolls_back_tree_move(self):
        with patch.object(Article, "copy", side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, {"parent": self.new_parent.pk})
        self.page.refresh_from_db()
        self.child.refresh_from_db()
        self.old_parent.refresh_from_db()
        self.assertEqual(self.page.parent_id, self.old_parent.pk)
        self.assertTrue(self.child.is_descendant_of(self.old_parent))

    def test_access_requires_staff(self):
        self.client.logout()
        for method in (self.client.get, self.client.post):
            self.assertEqual(method(self.url).status_code, 302)
        self.client.force_login(self.user)
        for method in (self.client.get, self.client.post):
            self.assertEqual(method(self.url).status_code, 403)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(client.post(self.url, {"parent": self.new_parent.pk}).status_code, 403)

    def test_missing_or_inactive_page_is_not_found(self):
        for pk in (self.inactive.pk, 999999):
            self.assertEqual(self.client.get(reverse("app_wiki:move", args=[pk])).status_code, 404)

    def test_form_revalidates_descendants(self):
        form = ArticleMoveForm(data={"parent": self.child.pk}, struct=self.page)
        self.assertFalse(form.is_valid())

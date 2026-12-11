from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app_wiki.history import describe
from app_wiki.models import Article, Struct
from app_wiki.views.functions import get_children


class ArticleSortorderTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="sort-editor", is_staff=True)
        self.client.force_login(self.user)
        self.root = self.page("Раздел")
        self.first = self.page("Первая", self.root, 10)
        self.second = self.page("Вторая", self.root, 20)
        self.child = self.page("Вложенная", self.second)

    def page(self, title, parent=None, order=1000):
        page = Struct.objects.create(parent=parent, sortorder=order)
        Article.objects.create(struct=page, title=title, user=self.user)
        return page

    def edit(self, page, order, **extra):
        return self.client.post(reverse("app_wiki:edit", args=[page.pk]), {
            "title": page.get_article().title, "body": "", "changes": "",
            "sortorder": order, **extra,
        })

    def test_field_and_branch_reordering_are_logged(self):
        url = reverse("app_wiki:edit", args=[self.second.pk])
        self.assertContains(self.client.get(url), 'name="sortorder"')
        self.assertContains(self.client.get(url), '<option value="2" selected>2 (сейчас)</option>', html=True)
        self.assertEqual(self.edit(self.second, 1).status_code, 302)
        self.second.refresh_from_db()
        self.child.refresh_from_db()
        self.assertEqual(self.second.sortorder, 1)
        self.assertEqual(list(self.root.get_children()), [self.second, self.first])
        self.assertTrue(self.child.is_descendant_of(self.second))
        self.assertEqual([row["id"] for row in get_children(self.root)],
                         [self.second.pk, self.first.pk])
        version = self.second.get_article()
        self.assertEqual(version.data, {"old_sortorder": 2, "new_sortorder": 1})
        self.assertEqual(version.user, self.user)
        self.assertEqual(version.changes, "")
        self.assertIn("2 → 1", " ".join(describe(version, None)))

    def test_first_and_last_positions(self):
        self.edit(self.first, "last")
        self.assertEqual(list(self.root.get_children()), [self.second, self.first])
        self.edit(self.first, 1)
        self.assertEqual(list(self.root.get_children()), [self.first, self.second])
        self.edit(self.second, 1)
        self.edit(self.second, 2)
        self.assertEqual(list(self.root.get_children()), [self.first, self.second])

    def test_root_order_moves_descendants(self):
        other = self.page("Другой раздел", order=2000)
        self.edit(other, 1)
        self.assertEqual(list(Struct.objects.filter(parent=None).order_by("tree_id")),
                         [other, self.root])
        self.child.refresh_from_db()
        self.root.refresh_from_db()
        self.assertTrue(self.child.is_descendant_of(self.root))

    def test_invalid_and_unchanged_values_do_not_create_versions(self):
        count = Article.objects.count()
        for value in ("", "1.5", "2147483648", "abc", "0", "3"):
            response = self.edit(self.second, value)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
        self.edit(self.second, 2)
        self.assertEqual(Article.objects.count(), count)

    def test_comment_does_not_hide_sortorder_history(self):
        self.edit(self.second, 1, changes="Мой комментарий")
        version = self.second.get_article()
        self.assertEqual("Мой комментарий", version.changes)
        self.assertIn("2 → 1", " ".join(describe(version, None)))

    def test_choices_show_actual_position_and_penultimate(self):
        third = self.page("Третья", self.root, 30)
        fourth = self.page("Четвёртая", self.root, 40)
        response = self.client.get(reverse("app_wiki:edit", args=[third.pk]))
        form = response.context["form"]
        self.assertEqual(form.fields["sortorder"].choices,
                         [("1", "1"), ("2", "2"), ("3", "3 (сейчас)"), ("4", "4"), ("last", "↓")])
        self.assertEqual(form.initial["sortorder"], "3")
        self.assertContains(response, '<option value="3" selected>3 (сейчас)</option>', html=True)
        self.edit(self.first, 3)
        self.assertEqual(list(self.root.get_children()),
                         [self.second, third, self.first, fourth])
        response = self.client.get(reverse("app_wiki:edit", args=[self.first.pk]))
        self.assertEqual(response.context["form"].initial["sortorder"], "3")

    def test_only_article_has_no_down_arrow_and_no_change(self):
        response = self.client.get(reverse("app_wiki:edit", args=[self.child.pk]))
        self.assertEqual(response.context["form"].fields["sortorder"].choices,
                         [("1", "1 (сейчас)")])
        count = Article.objects.count()
        self.edit(self.child, 1)
        self.assertEqual(Article.objects.count(), count)

    def test_inactive_sibling_keeps_its_slot(self):
        hidden = self.page("Скрытая", self.root, 15)
        hidden.is_active = False
        hidden.save()
        self.edit(self.second, 1)
        self.assertEqual(list(self.root.get_children()), [self.second, hidden, self.first])
        self.assertEqual(self.first.get_article().data, None)

    def test_number_sets_final_position_arrow_appends(self):
        third = self.page("Третья", self.root, 30)
        fourth = self.page("Четвёртая", self.root, 40)
        fifth = self.page("Пятая", self.root, 50)
        response = self.client.get(reverse("app_wiki:edit", args=[self.first.pk]))
        self.assertEqual([value for value, label in response.context["form"].fields["sortorder"].choices],
                         ["1", "2", "3", "4", "5", "last"])
        count = Article.objects.count()
        self.edit(self.first, 2)
        self.assertEqual(Article.objects.count(), count + 1)
        self.assertEqual(list(self.root.get_children()),
                         [self.second, self.first, third, fourth, fifth])
        self.assertEqual(self.first.get_article().data["new_sortorder"], 2)
        self.edit(self.first, 4)
        self.assertEqual(list(self.root.get_children()),
                         [self.second, third, fourth, self.first, fifth])
        self.assertEqual(self.first.get_article().data["new_sortorder"], 4)
        self.edit(self.first, "last")
        self.assertEqual(list(self.root.get_children()),
                         [self.second, third, fourth, fifth, self.first])
        count = Article.objects.count()
        response = self.client.get(reverse("app_wiki:edit", args=[self.first.pk]))
        self.assertNotIn("last", [value for value, label in
                                response.context["form"].fields["sortorder"].choices])
        self.edit(self.first, 5)
        self.assertEqual(Article.objects.count(), count)

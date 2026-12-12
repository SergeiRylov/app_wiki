from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app_wiki.history import describe, text_diff
from app_wiki.models import Article, ArticleBody, File, Struct


class HistoryTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="history", is_staff=True)
        self.client.force_login(self.user)
        self.struct = Struct.objects.create()
        self.first = Article.objects.create(
            struct=self.struct, user=self.user, title="Первая",
            body=ArticleBody.objects.create(body="Привет\n<script>alert(1)</script>"),
        )
        File.objects.create(article=self.first, user=self.user, file="app_wiki/report.pdf")
        self.second = self.first.copy(user=self.user)
        self.second.title = "Новая"
        self.second.body = ArticleBody.objects.create(body="Другой текст")
        self.second.save()
        self.second.file_set.all().delete()

    def url(self, name, *args):
        return reverse(f"app_wiki:{name}", args=[self.struct.pk, *args])

    def test_history_and_compare(self):
        response = self.client.get(self.url("history"))
        self.assertContains(response, "Удалён файл: report.pdf")
        self.assertContains(response, "Изменён текст статьи")
        self.assertNotContains(response, "Слева — исходная версия")
        self.assertNotContains(response, "data-wiki-compare")
        self.assertContains(response, 'data-history-version', count=2)
        self.assertContains(response, 'data-history-compare ')
        self.assertNotContains(response, 'Версия / дата')
        self.assertNotContains(response, '>Действия<')
        self.assertContains(response, 'disabled>Сравнить</button>')
        response = self.client.get(self.url("history-compare"), {"right": self.second.pk})
        self.assertContains(response, "wiki-compare-dialog")
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert")
        self.assertContains(response, "diff-replace")
        self.assertContains(response, 'class="diff-number-column"', count=2)
        self.assertContains(response, 'class="diff-text-column"', count=2)

    def test_compare_marks_missing_lines_as_empty(self):
        self.second.body = ArticleBody.objects.create(body="one\ntwo\nthree\nfour")
        self.second.save()
        response = self.client.get(self.url("history-compare"), {"right": self.second.pk})
        self.assertContains(response, 'class="diff-left diff-empty"', count=2)

    def test_rollback_creates_audited_snapshot(self):
        url = self.url("history-rollback", self.first.pk)
        self.client.get(url)
        self.assertEqual(Article.objects.count(), 2)
        response = self.client.post(url, {"current_version": self.second.pk})
        self.assertEqual(response.status_code, 302)
        restored = self.struct.get_article()
        self.assertEqual(restored.body_id, self.first.body_id)
        self.assertEqual(restored.title, self.first.title)
        self.assertEqual(restored.file_set.get().file.name, "app_wiki/report.pdf")
        self.assertEqual(restored.user, self.user)
        self.assertEqual(restored.data["oper"], "rollback")
        self.assertEqual(restored.data["target_version_id"], self.first.pk)
        self.assertEqual(restored.data["previous_version_id"], self.second.pk)
        self.assertEqual(Article.objects.count(), 3)

    def test_stale_rollback_is_rejected(self):
        self.second.copy(user=self.user)
        response = self.client.post(self.url("history-rollback", self.first.pk), {
            "current_version": self.second.pk,
        })
        self.assertContains(response, "Статья изменилась")
        self.assertEqual(Article.objects.count(), 3)

    def test_foreign_version_rejected(self):
        other = Struct.objects.create()
        foreign = Article.objects.create(struct=other, user=self.user, title="Чужая")
        self.assertEqual(self.client.get(self.url("history-compare"), {
            "right": foreign.pk,
        }).status_code, 404)
        self.assertEqual(self.client.post(self.url("history-rollback", foreign.pk)).status_code, 404)

    def test_move_rollback_and_cycle_guard(self):
        parent = Struct.objects.create()
        Article.objects.create(struct=parent, user=self.user, title="Раздел")
        self.struct.parent = parent
        self.struct.save()
        moved = self.second.copy(user=self.user)
        moved.data = {"oper": "move", "old_parent_id": None, "new_parent_id": parent.pk}
        moved.save()
        self.assertIn("Раздел", " ".join(describe(moved, self.second)))
        self.client.post(self.url("history-rollback", self.first.pk), {"current_version": moved.pk})
        self.struct.refresh_from_db()
        self.assertIsNone(self.struct.parent_id)
        parent.parent = self.struct
        parent.save()
        latest = self.struct.get_article()
        response = self.client.post(self.url("history-rollback", moved.pk), {"current_version": latest.pk})
        self.assertContains(response, "цикл")
        self.assertEqual(self.struct.get_article().pk, latest.pk)

    def test_access_and_methods(self):
        self.assertEqual(self.client.post(self.url("history-compare")).status_code, 405)
        self.user.is_staff = False
        self.user.save()
        self.assertEqual(self.client.get(self.url("history")).status_code, 200)
        response = self.client.get(self.url("history-compare"), {"left": self.first.pk, "right": self.second.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(self.url("history-rollback", self.first.pk)).status_code, 403)
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.client.get(self.url("history")).status_code, 302)

    def test_empty_and_inserted_lines(self):
        self.assertEqual(text_diff("", ""), [])
        self.assertEqual(text_diff("", "new")[0]["kind"], "insert")

    def test_table_layout_and_pagination(self):
        Article.objects.bulk_create([
            Article(struct=self.struct, user=self.user, title="Версия") for _ in range(49)
        ])
        response = self.client.get(self.url("history"))
        self.assertContains(response, 'table table-sm align-top mb-0 wiki-history-table')
        self.assertNotContains(response, '>Выбрать</th>')
        self.assertNotContains(response, 'align-middle')
        self.assertContains(response, 'data-history-version', count=50)
        self.assertContains(response, 'class="pagination"')
        self.assertContains(response, 'Далее')
        response = self.client.get(self.url("history"), {"page": 2})
        self.assertContains(response, 'data-history-version', count=1)
        self.assertContains(response, 'Назад')

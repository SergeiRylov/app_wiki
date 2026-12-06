from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class ArticleBodyMigrationTests(TransactionTestCase):
    def test_existing_texts_become_shared_bodies(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        old_target = [("app_wiki", "0003_article_data_struct_is_active")]
        executor.migrate(old_target)
        try:
            apps = executor.loader.project_state(old_target).apps
            app_label, model_name = settings.AUTH_USER_MODEL.split(".")
            user = apps.get_model(app_label, model_name).objects.create(username="migration-user")
            page = apps.get_model("app_wiki", "Struct").objects.create(
                lft=1, rght=2, tree_id=1, level=0
            )
            Article = apps.get_model("app_wiki", "Article")
            first = Article.objects.create(struct=page, user=user, title="Один", body="Общий текст")
            second = Article.objects.create(struct=page, user=user, title="Два", body="Общий текст")
            empty = Article.objects.create(struct=page, user=user, title="Пустой", body=None)
            attachment = apps.get_model("app_wiki", "File").objects.create(
                article=first, user=user, file="migration/document.txt"
            )
            executor = MigrationExecutor(connection)
            executor.migrate(latest)
            apps = executor.loader.project_state(latest).apps
            Article = apps.get_model("app_wiki", "Article")
            Body = apps.get_model("app_wiki", "ArticleBody")
            self.assertEqual(Body.objects.count(), 1)
            self.assertEqual(Body.objects.get().body, "Общий текст")
            self.assertEqual(Article.objects.get(pk=first.pk).body_id,
                             Article.objects.get(pk=second.pk).body_id)
            self.assertIsNone(Article.objects.get(pk=empty.pk).body_id)
            self.assertEqual(apps.get_model("app_wiki", "File").objects.get(pk=attachment.pk).article_id,
                             first.pk)
            # Откат также возвращает исходные строки.
            executor = MigrationExecutor(connection)
            executor.migrate(old_target)
            apps = executor.loader.project_state(old_target).apps
            Article = apps.get_model("app_wiki", "Article")
            self.assertEqual(Article.objects.get(pk=first.pk).body, "Общий текст")
            self.assertEqual(Article.objects.get(pk=empty.pk).body, "")
        finally:
            MigrationExecutor(connection).migrate(latest)

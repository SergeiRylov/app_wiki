from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class SortorderMigrationTests(TransactionTestCase):
    def test_positions_and_tree_are_preserved(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        old = [("app_wiki", "0004_articlebody")]
        executor.migrate(old)
        try:
            Struct = executor.loader.project_state(old).apps.get_model("app_wiki", "Struct")
            # Порядок дерева намеренно не совпадает с ID и старыми числами.
            root = Struct.objects.create(tree_id=2, lft=1, rght=6, level=0, sortorder=-5)
            other = Struct.objects.create(tree_id=1, lft=1, rght=2, level=0, sortorder=77)
            last = Struct.objects.create(parent=root, tree_id=2, lft=4, rght=5,
                                         level=1, sortorder=1)
            first = Struct.objects.create(parent=root, tree_id=2, lft=2, rght=3,
                                          level=1, sortorder=999, is_active=False)
            before = list(Struct.objects.order_by("pk").values_list(
                "pk", "parent_id", "tree_id", "lft", "rght", "level", "is_active",
            ))
            executor = MigrationExecutor(connection)
            executor.migrate(latest)
            Struct = executor.loader.project_state(latest).apps.get_model("app_wiki", "Struct")
            after = list(Struct.objects.order_by("pk").values_list(
                "pk", "parent_id", "tree_id", "lft", "rght", "level", "is_active",
            ))
            self.assertEqual(before, after)
            self.assertEqual(dict(Struct.objects.values_list("pk", "sortorder")), {
                other.pk: 10, root.pk: 20, first.pk: 10, last.pk: 20,
            })
        finally:
            MigrationExecutor(connection).migrate(latest)

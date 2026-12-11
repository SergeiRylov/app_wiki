from django.db import migrations


def preserve_tree_order(apps, schema_editor):
    Struct = apps.get_model("app_wiki", "Struct")
    alias = schema_editor.connection.alias
    positions = {}
    nodes = list(Struct.objects.using(alias).order_by("tree_id", "lft"))
    for node in nodes:
        positions[node.parent_id] = positions.get(node.parent_id, 0) + 10
        node.sortorder = positions[node.parent_id]
    Struct.objects.using(alias).bulk_update(nodes, ["sortorder"])


class Migration(migrations.Migration):
    dependencies = [("app_wiki", "0004_articlebody")]

    operations = [
        migrations.RunPython(preserve_tree_order, migrations.RunPython.noop),
        migrations.AlterModelOptions(
            name="struct", options={"default_permissions": (), "ordering": ("sortorder", "id")},
        ),
    ]

from django.db import migrations, models
import django.db.models.deletion


def move_texts(apps, schema_editor):
    Article = apps.get_model("app_wiki", "Article")
    ArticleBody = apps.get_model("app_wiki", "ArticleBody")
    alias = schema_editor.connection.alias
    for article in Article.objects.using(alias).all().iterator():
        text = article.legacy_body or ""
        if text:
            body, _ = ArticleBody.objects.using(alias).get_or_create(body=text)
            Article.objects.using(alias).filter(pk=article.pk).update(body_id=body.pk)


def restore_texts(apps, schema_editor):
    Article = apps.get_model("app_wiki", "Article")
    alias = schema_editor.connection.alias
    for article in Article.objects.using(alias).select_related("body").iterator():
        Article.objects.using(alias).filter(pk=article.pk).update(
            legacy_body=article.body.body if article.body_id else ""
        )


class Migration(migrations.Migration):
    dependencies = [("app_wiki", "0003_article_data_struct_is_active")]

    operations = [
        migrations.CreateModel(
            name="ArticleBody",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("body", models.TextField(blank=True, default="", verbose_name="Content")),
            ],
            options={"default_permissions": ()},
        ),
        migrations.RenameField(model_name="article", old_name="body", new_name="legacy_body"),
        migrations.AddField(
            model_name="article", name="body",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                    to="app_wiki.articlebody", verbose_name="Content"),
        ),
        migrations.RunPython(move_texts, restore_texts),
        migrations.RemoveField(model_name="article", name="legacy_body"),
    ]

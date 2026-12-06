from django.contrib import admin
from mptt.admin import MPTTModelAdmin

from app_wiki.models import Article, ArticleBody, File, Image, Struct


class ArticleTabAdmin(admin.TabularInline):
    model = Article
    list_display = ("date", "user", "title")
    extra = 0
    show_change_link = True
    raw_id_fields = ("body", "user")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("id", "struct", "title", "body_id", "date", "user", "changes")
    list_display_links = ("id", "title")
    list_filter = ("date",)
    search_fields = ("title", "changes")
    raw_id_fields = ("struct", "body", "user")
    list_select_related = ("user",)
    readonly_fields = ("date",)


@admin.register(ArticleBody)
class ArticleBodyAdmin(admin.ModelAdmin):
    list_display = ("id", "text_preview")
    search_fields = ("body",)

    @admin.display(description="Текст")
    def text_preview(self, obj):
        text = " ".join(obj.body.split())
        return text[:120] + ("…" if len(text) > 120 else "")


@admin.register(Struct)
class StructAdmin(MPTTModelAdmin):
    list_display = ("id", "last_article_title", "is_active")
    inlines = (ArticleTabAdmin,)

    def get_queryset(self, request):
        # Оптимизация: подтягиваем статьи одним запросом
        qs = super().get_queryset(request)
        return qs.prefetch_related("article_set")

    @admin.display(description="Последняя статья")
    def last_article_title(self, obj):
        article = obj.article_set.order_by("-date").first()
        return article.title if article else "—"


@admin.register(Image)
class ImageAdmin(admin.ModelAdmin):
    list_display = ("date", "user", "article", "file")


@admin.register(File)
class FileAdmin(admin.ModelAdmin):
    list_display = ("date", "user", "article", "file")

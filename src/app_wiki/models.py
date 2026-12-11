from django.conf import settings
from django.db import models, transaction
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from mptt.models import MPTTModel, TreeForeignKey


class Struct(MPTTModel):
    parent = TreeForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        db_index=True,
        verbose_name="Parents articles",
    )

    sortorder = models.IntegerField(default=1000)
    is_active = models.BooleanField(default=True)

    class Meta:
        default_permissions = ()
        ordering = ("sortorder", "id")

    class MPTTMeta:
        order_insertion_by = ["sortorder"]

    def save(self, *args, **kwargs):
        # AutoField ещё не имеет ID при вставке, поэтому MPTT сортирует
        # по числу, а равные значения уточняем после сохранения.
        reposition = self.pk is not None and (
            self._mptt_cached_fields.get("sortorder") != self.sortorder
            or self._mptt_cached_fields.get("parent") != self.parent_id
        )
        if reposition:
            # Другие вставки/переносы могли изменить координаты экземпляра.
            self.refresh_from_db(fields=["tree_id", "lft", "rght", "level"])
        super().save(*args, **kwargs)
        if reposition:
            right = type(self).objects.filter(
                parent_id=self.parent_id, sortorder=self.sortorder, pk__gt=self.pk,
            ).order_by("pk").first()
            if right:
                self.move_to(right, "left")
                self.refresh_from_db()

    def __str__(self):
        return self.get_article().title

    def get_article(self):
        return Article.objects.filter(struct=self).select_related("body").last()

    def get_navigation(self):
        """
        Возвращает queryset для отрисовки текущего расположения статьи.
        """
        result = (
            Struct.objects.filter(is_active=True)
            .filter(
                Q(level=0)
                | (
                    Q(tree_id=self.tree_id)
                    & (
                        Q(id=self.id)
                        | Q(id__in=self.get_ancestors().values("id"))
                        | Q(id__in=self.get_children().values("id"))
                        | Q(id__in=self.get_siblings().values("id"))
                        | Q(level__in=[0, 1])
                    )
                ),
            )
            .distinct()
            .order_by("tree_id", "lft")
        )

        return result


class ArticleBody(models.Model):
    """Текст снимка статьи. При редактировании создаётся новая запись."""

    body = models.TextField(blank=True, default="", verbose_name=_("Content"))

    class Meta:
        default_permissions = ()


class Article(models.Model):
    struct = models.ForeignKey(Struct, on_delete=models.CASCADE)
    date = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="app_wiki_article_set",
    )
    title = models.CharField(max_length=1024, verbose_name=_("Title"))
    body = models.ForeignKey(
        ArticleBody, on_delete=models.PROTECT, null=True, blank=True,
        verbose_name=_("Content"),
    )
    
    changes = models.CharField(max_length=1024, null=True, blank=True, verbose_name=_("Changes"))
    data = models.JSONField(default=None, null=True, blank=True)

    class Meta:
        default_permissions = ()
        ordering = ("date", "id")

    def __str__(self):
        return self.title

    @property
    def body_text(self):
        return self.body.body if self.body_id else ""

    @transaction.atomic
    def copy(self, user=None):
        """Создание дубликата статьи"""
        article = Article.objects.create(
            struct_id=self.struct_id, user=user, title=self.title,
            body_id=self.body_id, changes=None, data=None,
        )

        for image in Image.objects.filter(article_id=self.pk):
            new = image
            new.pk = None
            new.article = article
            new.save()

        for file in File.objects.filter(article_id=self.pk):
            new = file
            new.pk = None
            new.article = article
            new.save()

        return article


class Image(models.Model):
    article = models.ForeignKey(Article, on_delete=models.CASCADE)
    date = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="app_wiki_image_set",
    )
    description = models.CharField(max_length=1024, null=True, blank=True, verbose_name=_("Description"))
    file = models.ImageField(upload_to="app_wiki/%Y/%m/%d")

    class Meta:
        default_permissions = ()
        ordering = ("id",)


class File(models.Model):
    article = models.ForeignKey(Article, on_delete=models.CASCADE)
    date = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="app_wiki_file_set",
    )
    description = models.CharField(max_length=1024, null=True, blank=True, verbose_name=_("Description"))
    file = models.FileField(upload_to="app_wiki/%Y/%m/%d")

    class Meta:
        default_permissions = ()
        ordering = ("id",)

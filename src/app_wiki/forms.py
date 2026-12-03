from django import forms
from django.utils.translation import gettext_lazy as _
from mptt.forms import TreeNodeChoiceField

from app_wiki.models import Article, Struct


class ArticleCreateRootForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ("title", "body")
        widgets = {
            "title": forms.TextInput(attrs={"required": True}),
            "body": forms.Textarea(attrs={"required": False}),
        }


class ArticleCreateForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ("title",)
        widgets = {
            "title": forms.TextInput(attrs={"required": True}),
        }
        labels = {
            "struct": _("Parent article"),
        }

    parent = forms.ChoiceField(label=_("Parent article"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].choices = [("", "-")] + [
            (struct.pk, "{} {}".format("- " * struct.level, struct.get_article().title))
            for struct in Struct.objects.filter(is_active=True)
        ]


class ArticleMoveForm(forms.Form):
    parent = TreeNodeChoiceField(
        label="Новая родительская статья",
        queryset=Struct.objects.none(),
        required=False,
        empty_label="- (верхний уровень)",
    )

    def __init__(self, *args, struct, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].queryset = (
            Struct.objects.filter(is_active=True)
            .exclude(pk__in=struct.get_descendants(include_self=True).values("pk"))
            .order_by("tree_id", "lft")
        )
        self.initial.setdefault("parent", struct.parent_id)


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ("title", "body", "changes")
        widgets = (
            {
                "title": forms.TextInput(attrs={"required": True}),
                "body": forms.Textarea(attrs={"required": False, "class": "markdown-editor"}),
                "changes": forms.TextInput(attrs={"required": False}),
            },
        )
        help_texts = {
            "changes": "If field is empty, content will be created automatically",
        }


class AttachForm(forms.Form):
    description = forms.CharField(max_length=1024, required=False)


class SearchForm(forms.Form):
    search = forms.CharField()

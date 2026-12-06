from django import forms
from django.utils.translation import gettext_lazy as _
from mptt.forms import TreeNodeChoiceField

from app_wiki.models import Article, ArticleBody, Struct


class ArticleTextForm(forms.ModelForm):
    body = forms.CharField(
        label=_("Content"), required=False, strip=False,
        widget=forms.Textarea(attrs={"class": "markdown-editor"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["body"] = self.instance.body_text

    def save(self, commit=True):
        article = super().save(commit=False)
        text = self.cleaned_data["body"]
        if text != article.body_text:
            article.body = ArticleBody.objects.create(body=text)
        if commit:
            article.save()
        return article


class ArticleCreateRootForm(ArticleTextForm):
    class Meta:
        model = Article
        fields = ("title",)
        widgets = {
            "title": forms.TextInput(attrs={"required": True}),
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


class ArticleForm(ArticleTextForm):
    class Meta:
        model = Article
        fields = ("title", "changes")
        widgets = {
            "title": forms.TextInput(attrs={"required": True}),
            "changes": forms.TextInput(attrs={"required": False}),
        }
        help_texts = {
            "changes": "If field is empty, content will be created automatically",
        }


class AttachForm(forms.Form):
    description = forms.CharField(max_length=1024, required=False)


class SearchForm(forms.Form):
    search = forms.CharField()

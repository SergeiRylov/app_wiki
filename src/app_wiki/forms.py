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
    sortorder = forms.ChoiceField(
        label="Порядок",
        widget=forms.Select(attrs={"class": "form-select", "title": "Позиция в разделе; ↓ — последняя"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        struct = self.instance.struct
        self.siblings = list(Struct.objects.filter(
            parent_id=struct.parent_id, is_active=True,
        ).order_by("tree_id", "lft"))
        # Редактор может быть открыт и для неактивной страницы.
        if not any(node.pk == struct.pk for node in self.siblings):
            self.siblings.append(struct)
        count = len(self.siblings)
        self.fields["sortorder"].choices = [
            (str(position), str(position)) for position in range(1, count + 1)
        ] + [("last", "↓")]
        self.initial.setdefault("sortorder", str(next(
            index for index, node in enumerate(self.siblings, 1) if node.pk == struct.pk
        )))
        self.current_position = int(self.initial["sortorder"])
        self.position_count = count
        if self.current_position == count:
            self.fields["sortorder"].choices = [
                (value, label) for value, label in self.fields["sortorder"].choices
                if value != "last"
            ]
        self.fields["sortorder"].choices = [
            (value, f"{label} (сейчас)" if value == str(self.current_position) else label)
            for value, label in self.fields["sortorder"].choices
        ]
        # Совместимость с клиентами, ещё не передающими новое поле.
        if self.is_bound and "sortorder" not in self.data:
            self.data = self.data.copy()
            self.data["sortorder"] = self.initial["sortorder"]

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

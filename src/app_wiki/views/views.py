import cmarkgfm
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import OuterRef, Q, Subquery
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_http_methods

from app_wiki import forms
from app_wiki.models import Article, ArticleBody, Struct
from app_wiki.views import functions

TITLE = "app_wiki"


@transaction.atomic
def root(request):
    """Начальная страница"""

    if not Struct.objects.exists():
        content = None
        if request.user.is_authenticated:
            article = Article(user=request.user)
            if request.POST:
                form = forms.ArticleCreateRootForm(request.POST, instance=article)
                if form.is_valid():
                    struct = Struct.objects.create(parent=None)
                    article.struct = struct
                    form.save()
                    return redirect(request.META["HTTP_REFERER"])
            else:
                form = forms.ArticleCreateRootForm(instance=article)
                content = {"form": form}
        return render(request, "app_wiki/create_root.html", content)
    else:
        first_struct = (
            Struct.objects.filter(is_active=True, parent=None).order_by("tree_id").first()
            or Struct.objects.filter(is_active=True).order_by("tree_id", "lft").first()
        )
        if first_struct is None:
            return render(request, "app_wiki/create_root.html")
        id_struct = first_struct.id
        return details(request, id_struct)


@transaction.atomic
def create(request):
    """Создание статьи"""

    article = Article(user=request.user)
    initial = {"parent": request.GET.get("parent")}

    if request.POST:
        form = forms.ArticleCreateForm(request.POST, instance=article, initial=initial)
        if form.is_valid():
            struct = Struct.objects.create(parent_id=form.cleaned_data["parent"] or None)
            article.struct = struct
            form.save()

            return redirect("app_wiki:view", struct.id)
    else:
        form = forms.ArticleCreateForm(instance=article, initial=initial)

    content = {"form": form}

    return render(request, "app_wiki/common/modal-create.html", content)


@login_required
@require_http_methods(["GET", "POST"])
def move(request, id_struct):
    """Перенос статьи вместе с дочерней веткой без изменения постоянных ссылок."""
    if not request.user.is_active or not request.user.is_staff:
        raise PermissionDenied

    with transaction.atomic():
        if request.method == "POST":
            # MPTT меняет координаты соседних веток; переносы блокируют
            # всё дерево в одинаковом порядке, затем читают свежие координаты.
            list(Struct.objects.order_by("pk").select_for_update())
        struct = get_object_or_404(Struct, pk=id_struct, is_active=True)
        form = forms.ArticleMoveForm(
            request.POST if request.method == "POST" else None, struct=struct
        )
        if request.method == "POST" and form.is_valid():
            parent = form.cleaned_data["parent"]
            parent_id = parent.pk if parent else None
            if struct.parent_id != parent_id:
                old_parent_id = struct.parent_id
                old_parent = str(struct.parent) if old_parent_id else "Верхний уровень"
                new_parent = str(parent) if parent else "Верхний уровень"
                struct.parent = parent
                struct.save()
                article = struct.get_article().copy(user=request.user)
                article.changes = f"Статья перемещена: {old_parent} → {new_parent}"[:1024]
                article.data = {
                    "oper": "move",
                    "old_parent_id": old_parent_id,
                    "new_parent_id": parent_id,
                    "old_parent_title": old_parent,
                    "new_parent_title": new_parent,
                }
                article.save()
            return redirect("app_wiki:view", struct.pk)

    return render(request, "app_wiki/common/modal-move.html", {"form": form, "struct": struct})


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def delete(request, id_struct):
    """Подтверждение и мягкое удаление статьи без дочерних страниц."""
    if not request.user.is_active or not request.user.is_staff:
        raise PermissionDenied
    structs = Struct.objects.select_for_update() if request.method == "POST" else Struct.objects.all()
    struct = get_object_or_404(structs, pk=id_struct, is_active=True)
    has_children = struct.get_children().filter(is_active=True).exists()
    if request.method == "POST" and not has_children:
        article = struct.get_article().copy(user=request.user)
        article.data = {"oper": "delete"}
        article.save()
        struct.is_active = False
        struct.save()
        if struct.parent_id:
            return redirect("app_wiki:view", struct.parent_id)
        return redirect("app_wiki:root")
    return render(request, "app_wiki/common/modal-delete.html", {
        "struct": struct, "has_children": has_children,
    })


def details(request, id_struct):

    struct = get_object_or_404(Struct, id=id_struct)
    article = Article.objects.filter(struct=struct).select_related("body").last()

    article.rendered_body = cmarkgfm.github_flavored_markdown_to_html(article.body_text)

    content = {
        "title": article.title,
        "breadcrumbs": functions.get_breadcrumbs(struct),
        "struct": struct,
        "article": article,
    }
    return render(request, "app_wiki/details/index.html", content)


@transaction.atomic
def edit(request, id_struct):
    """Редактирование статьи"""

    structs = Struct.objects.select_for_update() if request.method == "POST" else Struct.objects.all()
    struct = get_object_or_404(structs, id=id_struct)
    article = Article.objects.filter(struct=struct).select_related("body").last()
    initial = {"changes": ""}

    if request.POST:
        form = forms.ArticleForm(request.POST, instance=article, initial=initial)
        if form.is_valid() and form.changed_data:
            if "changes" in form.changed_data:
                changes = form.cleaned_data["changes"]
            elif "title" in form.changed_data and "body" in form.changed_data:
                changes = "Изменены заголовок и текст статьи"
            elif "title" in form.changed_data:
                changes = "Изменён заголовок статьи"
            elif "body" in form.changed_data:
                changes = "Изменён текст статьи"
            else:
                changes = ""
            new_article = article.copy(user=request.user)
            new_article.title = form.cleaned_data["title"]
            text = form.cleaned_data["body"]
            if text != article.body_text:
                new_article.body = ArticleBody.objects.create(body=text)
            new_article.changes = changes
            new_article.save()
            return redirect("app_wiki:view", struct.pk)
    else:
        form = forms.ArticleForm(instance=article, initial=initial)

    content = {
        "title": article.title,
        "breadcrumbs": functions.get_breadcrumbs(struct),
        "struct": struct,
        "form": form,
    }
    return render(request, "app_wiki/edit/index.html", content)


@login_required
@require_http_methods(["POST"])
def preview(request, id_struct):
    """Преобразование несохранённого текста без создания версии статьи."""
    if not request.user.is_active or not request.user.is_staff:
        raise PermissionDenied
    get_object_or_404(Struct, pk=id_struct, is_active=True)
    return JsonResponse({
        "html": cmarkgfm.github_flavored_markdown_to_html(request.POST.get("body", "")),
    })


def history(request, id_struct):
    """Просмотр истории изменения статьи"""

    struct = get_object_or_404(Struct, id=id_struct)
    article = Article.objects.filter(struct=struct).last()

    content = {
        "title": article.title,
        "breadcrumbs": functions.get_breadcrumbs(struct),
        "struct": struct,
    }
    return render(request, "app_wiki/history/index.html", content)


def search(request):

    title = _("Search")
    breadcrumbs = (("/app_wiki/", TITLE), (None, title))

    search = request.GET.get("search", "")
    form = forms.SearchForm(initial={"search": search})

    results = []
    if search:
        latest_article = Article.objects.filter(struct=OuterRef("id")).order_by("-date", "-id")

        results = (
            Struct.objects.filter(is_active=True)
            .annotate(
                latest_article_id=Subquery(latest_article.values("id")[:1]),
                latest_article_title=Subquery(
                    Article.objects.filter(id=OuterRef("latest_article_id")).values("title")[:1]
                ),
                latest_article_body=Subquery(
                    Article.objects.filter(id=OuterRef("latest_article_id")).values("body__body")[:1]
                ),
                latest_article_date=Subquery(
                    Article.objects.filter(id=OuterRef("latest_article_id")).values("date")[:1]
                ),
            )
            .filter(Q(latest_article_body__icontains=search) | Q(latest_article_title__icontains=search))
        )

        # Пагинация ДО постобработки — QuerySet остаётся ленивым,
        # count() и LIMIT/OFFSET выполняются на уровне БД.
        paginator = Paginator(results, 10)  # 10 записей на страницу
        page_number = request.GET.get("page")
        results = paginator.get_page(page_number)

        # Постобработка только для записей текущей страницы (максимум 10).
        search_lower = search.lower()
        for struct in results:
            body = struct.latest_article_body or ""

            # Ищем первую строку, содержащую поисковый запрос.
            matching_line = ""
            for line in body.splitlines():
                if search_lower in line.lower():
                    matching_line = line.strip()
                    break

            # Если в body ничего не нашли (совпадение было в title),
            # показываем первые 200 символов тела.
            if not matching_line and body:
                matching_line = body[:200].strip()
                if len(body) > 200:
                    matching_line += "..."

            struct.body_snippet = matching_line

    content = {
        "title": _("Search"),
        "breadcrumbs": breadcrumbs,
        "form": form,
        "results": results,
    }
    return render(request, "app_wiki/search/index.html", content)


def search_modal(request):

    if request.POST:
        form = forms.SearchForm(request.POST)
        if form.is_valid():
            url = "{}?search={}".format(reverse("app_wiki:search"), form.cleaned_data["search"])
            return redirect(url)
    else:
        form = forms.SearchForm()

    content = {"form": form}
    return render(request, "app_wiki/search/modal-search.html", content)

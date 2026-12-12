from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from app_wiki.history import describe, parent_label, previous_version, text_diff, version_parent
from app_wiki.models import Article, Struct
from app_wiki.views.functions import get_breadcrumbs


def check_access(user, *, staff_required=False):
    if not user.is_authenticated or not user.is_active or (staff_required and not user.is_staff):
        raise PermissionDenied


@login_required
@require_http_methods(["GET"])
def index(request, id_struct):
    check_access(request.user)
    struct = get_object_or_404(Struct, pk=id_struct)
    versions = struct.article_set.select_related("user", "body").prefetch_related(
        "file_set", "image_set"
    ).order_by("-date", "-pk")
    page = Paginator(versions, 50).get_page(request.GET.get("page"))
    for version in page:
        before = previous_version(version)
        version.summary = describe(version, before)
        version.previous_id = before.pk if before else None
    latest = struct.get_article()
    return render(request, "app_wiki/history/index.html", {
        "struct": struct, "title": latest.title, "article": latest,
        "breadcrumbs": get_breadcrumbs(struct), "versions": page,
    })


@login_required
@require_http_methods(["GET"])
def compare(request, id_struct):
    check_access(request.user)
    struct = get_object_or_404(Struct, pk=id_struct)
    versions = Article.objects.filter(struct=struct).select_related("body", "user")
    try:
        right = get_object_or_404(versions, pk=int(request.GET.get("right", "")))
        left_id = request.GET.get("left")
        left = get_object_or_404(versions, pk=int(left_id)) if left_id else previous_version(right)
    except (ValueError, TypeError):
        return HttpResponseBadRequest("Некорректная версия")
    return render(request, "app_wiki/history/compare.html", {
        "struct": struct, "left": left, "right": right,
        "rows": text_diff(left.body_text if left else "", right.body_text),
        "summary": describe(right, left),
        "left_parent": parent_label(version_parent(struct, left)) if left else "—",
        "right_parent": parent_label(version_parent(struct, right)),
    })


@login_required
@require_http_methods(["GET", "POST"])
def rollback(request, id_struct, version_id):
    check_access(request.user, staff_required=True)
    with transaction.atomic():
        if request.method == "POST":
            list(Struct.objects.order_by("pk").select_for_update())
        struct = get_object_or_404(Struct, pk=id_struct, is_active=True)
        target = get_object_or_404(Article, pk=version_id, struct=struct)
        latest = struct.get_article()
        parent_id = version_parent(struct, target)
        parent = Struct.objects.filter(pk=parent_id, is_active=True).first() if parent_id else None
        error = None
        if parent_id and parent is None:
            error = "Исходный раздел удалён или недоступен. Откат невозможен."
        elif parent and (parent.pk == struct.pk or parent.is_descendant_of(struct)):
            error = "Откат создаст цикл в дереве статей. Сначала переместите раздел."
        elif target.pk == latest.pk:
            error = "Эта версия уже является текущей."
        if request.method == "POST" and not error:
            try:
                expected = int(request.POST.get("current_version", ""))
            except ValueError:
                expected = None
            if expected != latest.pk:
                error = "Статья изменилась после открытия окна. Проверьте новую версию и повторите откат."
            else:
                old_parent_id = struct.parent_id
                old_parent_title = parent_label(old_parent_id)
                struct.parent = parent
                struct.save()
                restored = target.copy(user=request.user)
                restored.changes = f"Откат к версии #{target.pk} от {target.date:%d.%m.%Y %H:%M}"
                restored.data = {
                    "oper": "rollback", "target_version_id": target.pk,
                    "previous_version_id": latest.pk,
                    "old_parent_id": old_parent_id, "new_parent_id": parent_id,
                    "old_parent_title": old_parent_title,
                    "new_parent_title": parent_label(parent_id),
                }
                restored.save()
                return redirect("app_wiki:history", struct.pk)
    return render(request, "app_wiki/history/rollback.html", {
        "struct": struct, "target": target, "latest": latest,
        "parent_title": parent_label(parent_id), "error": error,
    })

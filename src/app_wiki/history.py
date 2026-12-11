"""Описание и сравнение снимков Wiki."""
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import PurePosixPath

from django.db.models import Q

from app_wiki.models import Article


def previous_version(article):
    return Article.objects.filter(struct_id=article.struct_id).filter(
        Q(date__lt=article.date) | Q(date=article.date, pk__lt=article.pk)
    ).select_related("body").last()


def attachments(article):
    if article is None:
        return {}
    return {
        (kind, item.file.name): item.description or ""
        for kind, related in (("Файл", article.file_set), ("Изображение", article.image_set))
        for item in related.all()
    }


def parent_label(parent_id):
    if parent_id is None:
        return "Верхний уровень"
    article = Article.objects.filter(struct_id=parent_id).last()
    return article.title if article else f"Статья #{parent_id} (недоступна)"


def describe(article, before):
    changes = []
    data = article.data or {}
    if data.get("oper") == "rollback":
        changes.append(f"Откат к версии #{data.get('target_version_id')}")
    if before is None:
        changes.append("Создана статья")
    else:
        if before.title != article.title:
            changes.append(f"Изменён заголовок: {before.title} → {article.title}")
        if before.body_text != article.body_text:
            changes.append("Изменён текст статьи")
    old, new = attachments(before), attachments(article)
    for key in sorted(old.keys() | new.keys()):
        kind, path = key
        name = PurePosixPath(path).name
        if key not in old:
            changes.append(f"Добавлен {kind.lower()}: {name}")
        elif key not in new:
            changes.append(f"Удалён {kind.lower()}: {name}")
        elif old[key] != new[key]:
            changes.append(f"Изменено описание: {name} ({old[key] or '—'} → {new[key] or '—'})")
    if data.get("oper") == "move" or (
        "old_parent_id" in data and data.get("old_parent_id") != data.get("new_parent_id")
    ):
        old_parent = data.get("old_parent_title") or parent_label(data.get("old_parent_id"))
        new_parent = data.get("new_parent_title") or parent_label(data.get("new_parent_id"))
        changes.append(f"Статья «{article.title}» перемещена: {old_parent} → {new_parent}")
    if data.get("oper") == "delete":
        changes.append(f"Удалена статья «{article.title}»")
    if "old_sortorder" in data and data["old_sortorder"] != data.get("new_sortorder"):
        changes.append(
            f"Изменён порядок сортировки: {data['old_sortorder']} → {data['new_sortorder']}"
        )
    return changes or ["Сохранена версия статьи"]


def version_parent(struct, target):
    """Восстановить родителя по последующим перемещениям, включая откаты."""
    parent_id = struct.parent_id
    later = Article.objects.filter(struct=struct).filter(
        Q(date__gt=target.date) | Q(date=target.date, pk__gt=target.pk)
    ).order_by("-date", "-pk")
    for data in later.values_list("data", flat=True):
        if data and "old_parent_id" in data:
            parent_id = data["old_parent_id"]
    return parent_id


def text_diff(before, after):
    old, new = before.splitlines(), after.splitlines()
    rows = []
    for operation, i, end_i, j, end_j in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        for left, right in zip_longest(range(i, end_i), range(j, end_j)):
            rows.append({
                "kind": operation,
                "left_number": left + 1 if left is not None else "",
                "right_number": right + 1 if right is not None else "",
                "left": old[left] if left is not None else "",
                "right": new[right] if right is not None else "",
            })
    return rows

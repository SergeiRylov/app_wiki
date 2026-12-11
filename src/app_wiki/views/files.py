from pathlib import PurePosixPath

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from app_wiki import forms
from app_wiki.attachments import is_image
from app_wiki.models import Article, File, Image, Struct
from app_wiki.views import functions

TITLE = "app_wiki"


def index(request, id_struct):

    struct = get_object_or_404(Struct, id=id_struct)
    article = Article.objects.filter(struct=struct).last()

    content = {
        "title": article.title,
        "breadcrumbs": functions.get_breadcrumbs(struct),
        "struct": struct,
        "article": article,
    }
    return render(request, "app_wiki/files/index.html", content)


@transaction.atomic
def add(request, id_struct):
    """Общая загрузка файлов и изображений."""

    structs = Struct.objects.select_for_update() if request.method == "POST" else Struct.objects.all()
    struct = get_object_or_404(structs, id=id_struct)
    old_article = Article.objects.filter(struct=struct).last()

    if request.POST:
        form = forms.AttachForm(request.POST)
        if form.is_valid():
            files = request.FILES.getlist("files")
            if files:
                article = old_article.copy(user=request.user)
                article.changes = ("Добавлены файлы: " + ", ".join(fl.name for fl in files))[:1024]
                article.save()
                for fl in files:
                    model = Image if is_image(fl) else File
                    file = model.objects.create(
                        user=request.user, article=article, file=fl
                    )
                    if form.cleaned_data["description"]:
                        file.description = form.cleaned_data["description"]
                    file.save()

            return redirect("app_wiki:files-index", id_struct=struct.pk)
    else:
        form = forms.AttachForm()

    content = {"struct": struct, "form": form}
    return render(request, "app_wiki/files/modal-add.html", content)


@transaction.atomic
def edit(request, id_struct, id_file):
    """Редактирование файла."""

    structs = Struct.objects.select_for_update() if request.method == "POST" else Struct.objects.all()
    struct = get_object_or_404(structs, id=id_struct)
    article = Article.objects.filter(struct=struct).last()
    file = get_object_or_404(File, id=id_file, article=article)

    if request.POST:
        if request.POST.get("submit") == "delete":
            new_article = article.copy(user=request.user)
            new_article.changes = f"Удалён файл: {PurePosixPath(file.file.name).name}"[:1024]
            new_article.save()
            for fl in File.objects.filter(article=new_article):
                if fl.file.path == file.file.path:
                    fl.delete()
                    break
        else:
            form = forms.AttachForm(
                request.POST, initial={"description": file.description}
            )
            if form.is_valid() and form.changed_data:
                new_article = article.copy(user=request.user)
                new_article.changes = f"Изменено описание файла: {PurePosixPath(file.file.name).name}"[:1024]
                new_article.save()
                for fl in File.objects.filter(article=new_article):
                    if fl.file.path == file.file.path:
                        fl.description = form.cleaned_data["description"]
                        fl.save()
                        break
        return redirect("app_wiki:files-index", id_struct=struct.pk)
    else:
        form = forms.AttachForm(initial={"description": file.description})

    content = {"struct": struct, "file": file, "form": form}
    return render(request, "app_wiki/files/modal-edit.html", content)

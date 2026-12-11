from pathlib import PurePosixPath

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from app_wiki import forms
from app_wiki.models import Article, Image, Struct

TITLE = "app_wiki"


def index(request, id_struct):
    from app_wiki.views.files import index as files_index

    return files_index(request, id_struct)


@transaction.atomic
def image_add(request, id_struct):
    from app_wiki.views.files import add

    return add(request, id_struct)


@transaction.atomic
def image_edit(request, id_struct, id_image):
    """Редактирование фотографии"""

    structs = Struct.objects.select_for_update() if request.method == "POST" else Struct.objects.all()
    struct = get_object_or_404(structs, id=id_struct)
    article = Article.objects.filter(struct=struct).last()
    image = get_object_or_404(Image, id=id_image, article=article)

    if request.POST:
        if request.POST.get("submit") == "delete":
            new_article = article.copy(user=request.user)
            new_article.changes = f"Удалено изображение: {PurePosixPath(image.file.name).name}"[:1024]
            new_article.save()
            for img in Image.objects.filter(article=new_article):
                if img.file.path == image.file.path:
                    img.delete()
                    break
        else:
            form = forms.AttachForm(
                request.POST, initial={"description": image.description}
            )
            if form.is_valid() and form.changed_data:
                new_article = article.copy(user=request.user)
                new_article.changes = f"Изменено описание изображения: {PurePosixPath(image.file.name).name}"[:1024]
                new_article.save()
                for img in Image.objects.filter(article=new_article):
                    if img.file.path == image.file.path:
                        img.description = form.cleaned_data["description"]
                        img.save()
                        break
        return redirect("app_wiki:files-index", id_struct=struct.pk)
    else:
        form = forms.AttachForm(initial={"description": image.description})

    content = {"struct": struct, "image": image, "form": form}
    return render(request, "app_wiki/images/modal-edit.html", content)

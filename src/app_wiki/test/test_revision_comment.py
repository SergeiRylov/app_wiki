from html.parser import HTMLParser
from types import SimpleNamespace

from django import forms
from django.template.loader import render_to_string
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from app_wiki.models import Article, ArticleBody, Struct


class RevisionCommentForm(forms.Form):
    title = forms.CharField()
    body = forms.CharField(required=False)
    changes = forms.CharField(required=False, max_length=1024)


class TitleFieldParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.title_parent = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id") == "id_title":
            self.title_parent = self.stack[-1]
        if tag not in {"input", "br", "hr"}:
            self.stack.append((tag, attrs))

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()


class WikiRevisionCommentTests(SimpleTestCase):
    def render_editor(self, form):
        return render_to_string(
            "app_wiki/edit/block.html",
            {"form": form, "struct": SimpleNamespace(id=1)},
        )

    def test_empty_comment_is_collapsed(self):
        html = self.render_editor(RevisionCommentForm())
        self.assertIn('href="#wikiRevisionComment" role="button" data-bs-toggle="collapse"', html)
        self.assertIn('aria-expanded="false"', html)
        self.assertIn('id="wikiRevisionComment" class="collapse"', html)
        self.assertIn('aria-labelledby="wikiRevisionCommentToggle"', html)
        self.assertIn('name="changes"', html)
        self.assertIn('Комментарий к изменению<span class="wiki-revision-triangle" aria-hidden="true"></span>', html)
        self.assertNotIn('необязательно', html)
        self.assertNotIn('Например: уточнил порядок настройки', html)

    def test_title_has_required_marker_and_own_validation_container(self):
        html = self.render_editor(RevisionCommentForm())
        self.assertInHTML(
            '<label class="wiki-editor-field-label" for="id_title">'
            'Заголовок страницы <span class="text-danger" aria-hidden="true">*</span></label>',
            html,
        )
        parser = TitleFieldParser()
        parser.feed(html)
        self.assertEqual(parser.title_parent, ("div", {"class": "wiki-editor-title-field flex-grow-1"}))

    def test_title_server_error_is_below_title_before_body(self):
        form = RevisionCommentForm(data={"title": "", "body": "Текст"})
        self.assertFalse(form.is_valid())
        html = self.render_editor(form)
        self.assertIn('aria-invalid="true" aria-describedby="titleErrors"', html)
        title_error = html.index('<div id="titleErrors"')
        self.assertLess(html.index('id="id_title"'), title_error)
        self.assertLess(title_error, html.index('for="id_body"'))
        self.assertIn(str(form["title"].errors), html)

    def test_entered_comment_is_expanded(self):
        html = self.render_editor(RevisionCommentForm(initial={"changes": "Уточнение"}))
        self.assertIn('aria-expanded="true"', html)
        self.assertIn('id="wikiRevisionComment" class="collapse show"', html)
        self.assertIn('value="Уточнение"', html)

    def test_invalid_comment_is_expanded(self):
        form = RevisionCommentForm(data={"title": "Статья", "changes": "я" * 1025})
        self.assertFalse(form.is_valid())
        html = self.render_editor(form)
        self.assertIn('id="wikiRevisionComment" class="collapse show"', html)
        self.assertIn('aria-invalid="true" aria-describedby="changesErrors"', html)


class RevisionCommentSavingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="comment-editor", is_staff=True)
        self.client.force_login(self.user)
        self.struct = Struct.objects.create()
        Article.objects.create(
            struct=self.struct, user=self.user, title="Статья",
            body=ArticleBody.objects.create(body="Текст"), changes="Старый комментарий",
        )

    def test_empty_or_missing_comment_is_not_generated(self):
        for fields in ({"title": "Новое название"}, {"body": "Новый текст"},
                       {"title": "Другое название", "body": "Другой текст"}):
            for comment in ({}, {"changes": ""}, {"changes": "   "}):
                with self.subTest(fields=fields, comment=comment):
                    struct = Struct.objects.create()
                    Article.objects.create(
                        struct=struct, user=self.user, title="Статья",
                        body=ArticleBody.objects.create(body="Текст"), changes="Старый комментарий",
                    )
                    response = self.client.post(reverse("app_wiki:edit", args=[struct.pk]), {
                        "title": "Статья", "body": "Текст", "sortorder": "1", **fields, **comment,
                    })
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(struct.get_article().changes, "")

    def test_entered_comment_is_saved(self):
        response = self.client.post(reverse("app_wiki:edit", args=[self.struct.pk]), {
            "title": "Новое название", "body": "Новый текст", "sortorder": "1",
            "changes": "Уточнил инструкцию",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.struct.get_article().changes, "Уточнил инструкцию")

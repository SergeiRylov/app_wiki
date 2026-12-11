from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings


class EditorStaticTests(SimpleTestCase):
    def test_collectstatic_includes_editor_locale_module(self):
        with TemporaryDirectory() as directory, override_settings(STATIC_ROOT=directory):
            call_command('collectstatic', interactive=False, verbosity=0)
            root = Path(directory)
            script = (root / 'app_wiki/js/confluence-editor.js').read_text()
            self.assertIn("import ru from '../../node_modules/markdown-text-editor/locale/ru.js'", script)
            locale = root / 'node_modules/markdown-text-editor/locale/ru.js'
            self.assertTrue(locale.is_file())
            self.assertIn('export default', locale.read_text())

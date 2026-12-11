import ru from '../../node_modules/markdown-text-editor/locale/ru.js';

const form = document.getElementById('wikiEditorForm');
const modal = document.getElementById('wikiBodyEditorModal');
const label = form?.querySelector('label[for="id_body"]');

if (label && modal && window.MarkdownEditor && window.bootstrap) {
    const source = form.elements.body;
    const draft = document.getElementById('wikiBodyEditorText');
    const open = document.createElement('button');
    open.type = 'button';
    open.className = 'btn btn-link p-0 ms-2 align-baseline';
    open.textContent = 'Редактировать';
    open.setAttribute('data-bs-toggle', 'modal');
    open.setAttribute('data-bs-target', '#wikiBodyEditorModal');
    open.setAttribute('aria-haspopup', 'dialog');
    const caption = document.createElement('div');
    caption.className = 'wiki-body-editor-caption d-flex align-items-baseline gap-2 mb-2';
    label.before(caption);
    caption.append(label, open);

    let editor;
    modal.addEventListener('show.bs.modal', () => {
        document.getElementById('wikiBodyEditorTitle').textContent = form.elements.title.value;
        draft.value = source.value;
        if (editor) draft.dispatchEvent(new Event('input', { bubbles: true }));
    });
    modal.addEventListener('shown.bs.modal', () => {
        if (!editor) {
            editor = new MarkdownEditor('#wikiBodyEditorText', {
                mode: 'hybrid',
                locale: ru,
                footer: { words: true, chars: true },
                toolbar: ['heading', 'bold', 'italic', 'strikethrough', 'blockquote', 'ul', 'ol', 'checklist', 'code', 'codeblock', 'hr', 'table', 'link', 'undo', 'redo'],
            });
        }
        // Дождаться компоновки редактора и установки фокуса Bootstrap.
        requestAnimationFrame(() => {
            if (modal.classList.contains('show')) draft.focus({ preventScroll: true });
        });
    });
    document.getElementById('wikiBodyEditorApply').addEventListener('click', () => {
        source.value = draft.value;
        source.dispatchEvent(new Event('input', { bubbles: true }));
        bootstrap.Modal.getInstance(modal).hide();
    });
    modal.addEventListener('hidden.bs.modal', () => {
        // Новый редактор сбрасывает историю отмены, включая отброшенные правки.
        editor?.destroy();
        editor = undefined;
        draft.value = '';
        open.focus();
    });
}

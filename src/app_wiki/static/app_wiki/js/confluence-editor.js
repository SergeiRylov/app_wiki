import ru from '../../node_modules/markdown-text-editor/locale/ru.js';

const form = document.getElementById('wikiEditorForm');
if (form) {
    const fields = ['title', 'body', 'changes'];
    const values = () => JSON.stringify(fields.map(name => form.elements[name].value));
    const initial = values();
    const status = document.getElementById('editorSaveStatus');
    let submitting = false;
    const dirty = () => values() !== initial;
    const updateStatus = () => {
        status.textContent = dirty() ? 'Есть несохранённые изменения' : 'Изменений нет';
        status.classList.toggle('text-warning-emphasis', dirty());
    };
    new MarkdownEditor('#id_body', {
        mode: 'hybrid',
        locale: ru,
        placeholder: 'Начните писать или выберите инструмент на панели…',
        footer: { words: true, chars: true },
        toolbar: ['heading', 'bold', 'italic', 'strikethrough', 'blockquote', 'ul', 'ol', 'checklist', 'code', 'codeblock', 'hr', 'table', 'link', 'undo', 'redo'],
        onChange: updateStatus,
    });
    form.addEventListener('input', updateStatus);
    form.addEventListener('submit', () => {
        submitting = true;
        status.textContent = 'Сохранение…';
    });
    window.addEventListener('beforeunload', event => {
        if (!submitting && dirty()) {
            event.preventDefault();
            event.returnValue = '';
        }
    });
    document.addEventListener('keydown', event => {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
            event.preventDefault();
            if (!document.querySelector('.modal.show')) form.requestSubmit();
        }
    });
    const focus = document.getElementById('editorFocus');
    focus.addEventListener('click', () => {
        const active = document.body.classList.toggle('wiki-editor-focus');
        focus.setAttribute('aria-pressed', String(active));
        focus.title = active ? 'Вернуть меню Bakara' : 'Скрыть меню Bakara и расширить рабочую область';
    });
}

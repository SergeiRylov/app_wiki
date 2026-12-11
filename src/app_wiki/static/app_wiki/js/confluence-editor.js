import ru from '../../node_modules/markdown-text-editor/locale/ru.js';

const form = document.getElementById('wikiEditorForm');
if (form) {
    const fields = ['title', 'sortorder', 'body', 'changes'];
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
    const shell = form.closest('.wiki-editor-shell');
    const designRoot = form.closest('[data-wiki-design]');
    let fitFrame;
    const fitEditor = () => {
        cancelAnimationFrame(fitFrame);
        fitFrame = requestAnimationFrame(() => {
            if (designRoot.dataset.wikiDesign !== 'adminlte') return;
            const input = form.querySelector('.markdown-editor-wrapper') || form.elements.body;
            const footer = document.querySelector('.app-footer');
            const main = form.closest('.app-main');
            const bottomPadding = main ? parseFloat(getComputedStyle(main).paddingBottom) : 0;
            const available = window.innerHeight - (form.getBoundingClientRect().top + window.scrollY)
                - (footer ? footer.offsetHeight : 0) - bottomPadding;
            const otherHeight = form.offsetHeight - input.offsetHeight;
            shell.style.setProperty('--wiki-editor-input-height', `${Math.max(120, available - otherHeight)}px`);
        });
    };
    window.addEventListener('resize', fitEditor);
    new MutationObserver(fitEditor).observe(designRoot, {
        attributes: true, attributeFilter: ['data-wiki-design'],
    });
    const sizeObserver = new ResizeObserver(fitEditor);
    sizeObserver.observe(form);
    sizeObserver.observe(form.querySelector('.wiki-editor-actions'));
    document.fonts.ready.then(fitEditor);
    fitEditor();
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
        const active = form.closest('.wiki-editor-shell').classList.toggle('wiki-editor-focus');
        focus.setAttribute('aria-pressed', String(active));
        focus.title = active ? 'Вернуть подсказки редактора' : 'Расширить документ внутри Wiki';
    });
}

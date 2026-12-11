(() => {
    const modal = document.getElementById('previewModal');
    const button = document.getElementById('previewBtn');
    if (!modal || !button) return;

    const form = button.closest('form');
    const status = document.getElementById('previewStatus');
    const result = document.getElementById('previewResult');
    const content = document.getElementById('previewContent');
    let controller;

    modal.addEventListener('show.bs.modal', async () => {
        controller?.abort();
        const request = new AbortController();
        controller = request;
        result.hidden = true;
        content.replaceChildren();
        status.hidden = false;
        status.className = 'p-5 text-center text-body-secondary';
        status.textContent = 'Загрузка предпросмотра…';
        const data = new FormData();
        data.set('body', form.elements.body.value);
        document.getElementById('previewModalLabel').textContent = form.elements.title.value.trim() || 'Предпросмотр статьи';

        try {
            const response = await fetch(button.dataset.previewUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'X-CSRFToken': form.elements.csrfmiddlewaretoken.value,
                    'X-Requested-With': 'XMLHttpRequest',
                },
                body: data,
                signal: request.signal,
            });
            if (!response.ok || response.redirected) throw new Error('Preview failed');
            const payload = await response.json();
            if (typeof payload.html !== 'string') throw new Error('Invalid preview');
            if (request.signal.aborted) return;
            content.innerHTML = payload.html;
            status.textContent = data.get('body').trim() ? '' : 'Содержимое статьи пусто.';
            status.hidden = Boolean(data.get('body').trim());
            result.hidden = false;
        } catch (error) {
            if (request.signal.aborted) return;
            status.className = 'alert alert-danger mb-0';
            status.textContent = 'Не удалось загрузить предпросмотр. Закройте окно и попробуйте снова. Если сеанс истёк, войдите заново, сохранив введённый текст.';
        }
    });

    modal.addEventListener('shown.bs.modal', () => document.getElementById('previewClose').focus());
    modal.addEventListener('hide.bs.modal', () => controller?.abort());
})();

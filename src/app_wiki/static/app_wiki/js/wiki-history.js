// Флажки выглядят как радиокнопки, но позволяют выбрать ровно две версии.
(() => {
    const button = document.querySelector('[data-history-compare]');
    if (!button) return;
    const card = button.closest('.card');
    const inputs = Array.from(card.querySelectorAll('[data-history-version]'));
    const status = card.querySelector('[data-history-selection]');
    const link = card.querySelector('[data-history-compare-link]');
    const selected = () => inputs.filter(input => input.checked);

    card.addEventListener('change', event => {
        if (!event.target.matches('[data-history-version]')) return;
        const count = selected().length;
        inputs.forEach(input => { input.disabled = count === 2 && !input.checked; });
        button.disabled = count !== 2;
        status.textContent = count === 2
            ? 'Выбраны две записи. Можно сравнить.'
            : `Выбрано ${count} из 2`;
    });

    button.addEventListener('click', () => {
        const versions = selected();
        if (versions.length !== 2) return;
        // Строки отсортированы от новых к старым по дате и ID.
        link.href = button.dataset.compareUrl + '?' + new URLSearchParams({
            left: versions[1].value,
            right: versions[0].value,
        }).toString();
        link.click();
    });
})();

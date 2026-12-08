/** Affiche la section désignée par le hash de l'URL (index.html#sprint, etc.). */
document.addEventListener('DOMContentLoaded', () => {
    const panels = Array.from(document.querySelectorAll('.tab-content[id]'));

    function activate() {
        const hash = globalThis.location.hash.replace(/^#/, '');
        const tabId = panels.some(p => p.id === hash) ? hash : panels[0].id;

        panels.forEach(panel => {
            const isActive = panel.id === tabId;
            panel.classList.toggle('active', isActive);
            panel.hidden = !isActive;
        });

        document.dispatchEvent(new CustomEvent('f1:tab-activated', {
            detail: { tabId },
        }));
    }

    globalThis.addEventListener('hashchange', activate);
    activate();
});

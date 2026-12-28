/**
 * En-tête commun à toutes les pages : familles de classements et statistiques,
 * puis les classements de la famille en cours.
 */
document.addEventListener('DOMContentLoaded', () => {
    const GROUPS = [
        {
            label: 'Palmarès',
            items: [
                ['historique', 'Points cumulés', 'index.html#historique'],
                ['champions', 'Champions', 'champions.html'],
            ],
        },
        {
            label: 'Par saison',
            items: [
                ['qualifications', 'Qualifications', 'index.html#qualifications'],
                ['checkpoints', 'Moments de course', 'index.html#checkpoints'],
                ['sprint', 'Sprint', 'index.html#sprint'],
                ['deuxieme-pilote', '2es pilotes', 'index.html#deuxieme-pilote'],
            ],
        },
        {
            label: 'Niveau ELO',
            items: [
                ['elo', 'Pilotes', 'index.html#elo'],
                ['constructeurs', 'Écuries', 'elo_constructeurs.html'],
            ],
        },
        {
            label: 'Cartes',
            items: [
                ['cartes', 'Cartes de saison', 'cards.html'],
            ],
        },
        {
            label: 'Statistiques',
            items: [
                ['age-experience', 'Âge et expérience', 'stats.html'],
            ],
        },
    ];

    const header = document.getElementById('site-header');
    if (!header) return;

    function link(text, href, current, className) {
        const a = document.createElement('a');
        a.href = href;
        a.textContent = text;
        a.className = className;
        if (current) a.setAttribute('aria-current', current);
        return a;
    }

    function render(page) {
        const group = GROUPS.find(g => g.items.some(([id]) => id === page)) || GROUPS[0];

        const main = document.createElement('nav');
        main.className = 'nav-groups';
        main.setAttribute('aria-label', 'Familles de classements');
        main.append(...GROUPS.map(g => link(g.label, g.items[0][2], g === group ? 'true' : '', 'nav-group')));

        const sub = document.createElement('nav');
        sub.className = 'nav-items';
        sub.setAttribute('aria-label', group.label);
        sub.append(...group.items.map(([id, label, href]) => link(label, href, id === page ? 'page' : '', 'nav-item')));

        const top = document.createElement('div');
        top.className = 'header-top';
        top.append(link('Classements F1', 'index.html', '', 'brand'), main);
        header.replaceChildren(top, sub);
    }

    document.addEventListener('f1:tab-activated', (e) => render(e.detail.tabId));
    render(header.dataset.page || 'historique');
});

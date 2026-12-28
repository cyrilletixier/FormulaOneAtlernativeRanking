/**
 * Cartes de saison : pour une saison, une carte par pilote ou par écurie.
 * Données : data/cards/index.json et data/cards/<année>.json (générés par simulations/src/f1sim/cards.py).
 */
document.addEventListener('DOMContentLoaded', () => {
    const DATA_DIR = 'data/cards';
    const SHORT_LABELS = {
        rythme: 'Rythme',
        qualif: 'Qualif',
        regularite: 'Régul.',
        pneus: 'Pneus',
        depassements: 'Dépass.',
        fiabilite: 'Fiab.',
        developpement: 'Dévelop.',
        stands: 'Stands',
        strategie: 'Stratég.',
    };
    const KIND_LABELS = { drivers: 'pilotes', constructors: 'écuries' };

    const seasonSelect = document.getElementById('cards-season');
    const grid = document.getElementById('cards-grid');
    const meta = document.getElementById('cards-meta');
    const kindButtons = [...document.querySelectorAll('.segmented-btn[data-kind]')];

    const cache = new Map();
    let state = { season: null, kind: 'drivers' };

    const prettyTeam = (id) => (id ? id.split('-').map((w) => w[0].toUpperCase() + w.slice(1)).join(' ') : 'Écurie inconnue');
    const fmt1 = (v) => (v == null ? '—' : Number(v).toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
    const fmt0 = (v) => (v == null ? '—' : Math.round(v).toLocaleString('fr-FR'));
    const fmtPct = (p) => (p == null ? '—' : `${(p * 100).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} %`);

    async function loadJson(path) {
        if (!cache.has(path)) {
            cache.set(path, fetch(path).then((r) => {
                if (!r.ok) throw new Error(`${path} : ${r.status}`);
                return r.json();
            }));
        }
        return cache.get(path);
    }

    /** Silhouette de monoplace, en SVG, teintée à la couleur de l'écurie. */
    function carSvg(color) {
        return `<svg class="card-car" viewBox="0 0 120 60" aria-hidden="true">
            <rect x="4" y="43" width="22" height="5" rx="1.5" fill="${color}"/>
            <rect x="96" y="16" width="18" height="4" rx="1.5" fill="${color}"/>
            <rect x="109" y="16" width="3" height="20" rx="1" fill="${color}"/>
            <rect x="8" y="30" width="6" height="14" rx="2" fill="${color}"/>
            <path d="M22 40 L40 34 L60 28 L84 30 L100 36 L104 44 L22 46 Z" fill="${color}"/>
            <path d="M56 28 Q64 18 74 25 L76 30 Z" fill="${color}" opacity="0.85"/>
            <circle cx="30" cy="47" r="9" fill="#1c1b19"/>
            <circle cx="92" cy="47" r="10" fill="#1c1b19"/>
        </svg>`;
    }

    /** Portrait : pilote (initiales sur fond aux couleurs de l'écurie) ou écurie (monoplace). */
    function portraitHtml(card, kind) {
        if (kind === 'constructors') {
            return `<div class="card-portrait" style="--team:${card.team_color}">${carSvg('#ffffff')}</div>`;
        }
        const initials = card.name.split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase();
        return `<div class="card-portrait" style="--team:${card.team_color}">
            <span class="card-initials">${initials}</span>
            ${carSvg('#ffffff')}
        </div>`;
    }

    /** Radar hexagonal des six notes (0 à 20). */
    function radarSvg(indicators, notes, color) {
        const cx = 80, cy = 80, R = 58;
        const n = indicators.length;
        const point = (i, r) => {
            const a = -Math.PI / 2 + (i * 2 * Math.PI) / n;
            return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
        };
        const ring = (value) => indicators.map((_, i) => point(i, (R * value) / 20).map((v) => v.toFixed(1)).join(',')).join(' ');
        const grid = [5, 10, 15, 20].map((v) => `<polygon points="${ring(v)}" class="radar-grid"/>`).join('');
        const axes = indicators.map((_, i) => {
            const [x, y] = point(i, R);
            return `<line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" class="radar-axis"/>`;
        }).join('');
        const shape = indicators.map((ind, i) => {
            const v = Math.max(0, Math.min(20, notes[ind.key] ?? 0));
            return point(i, (R * v) / 20).map((x) => x.toFixed(1)).join(',');
        }).join(' ');
        const labels = indicators.map((ind, i) => {
            const [x, y] = point(i, R + 14);
            return `<text x="${x.toFixed(1)}" y="${(y + 3).toFixed(1)}" class="radar-label" text-anchor="middle">${SHORT_LABELS[ind.key] || ''}</text>`;
        }).join('');
        return `<svg class="card-radar" viewBox="0 0 160 160" role="img" aria-label="Radar des six indicateurs">
            ${grid}${axes}
            <polygon points="${shape}" fill="${color}" fill-opacity="0.28" stroke="${color}" stroke-width="2"/>
            ${labels}
        </svg>`;
    }

    function buildCard(card, kind, indicators) {
        const article = document.createElement('article');
        article.className = 'card';
        article.style.setProperty('--team', card.team_color);

        const head = document.createElement('header');
        head.className = 'card-head';
        head.innerHTML = portraitHtml(card, kind);
        const titles = document.createElement('div');
        titles.className = 'card-titles';
        const name = document.createElement('h2');
        name.className = 'card-name';
        name.textContent = card.name;
        const team = document.createElement('p');
        team.className = 'card-team';
        team.textContent = kind === 'drivers' ? prettyTeam(card.team) : 'Écurie';
        titles.append(name, team);
        if (card.small_sample) {
            const flag = document.createElement('p');
            flag.className = 'card-sample';
            flag.title = 'Moins de 10 courses : la note est tirée vers la valeur probable du pilote.';
            flag.textContent = `Peu de courses (${card.n_races})`;
            titles.append(flag);
        }
        head.append(titles);
        article.append(head);

        const overall = document.createElement('div');
        overall.className = 'card-overall';
        overall.innerHTML = `<span class="card-score">${fmt1(card.overall)}</span><span class="card-score-max">/20</span>
            <span class="card-level">${card.level}</span>`;
        article.append(overall);

        const body = document.createElement('div');
        body.className = 'card-body';
        body.innerHTML = radarSvg(indicators, card.notes, card.team_color);

        const bars = document.createElement('ul');
        bars.className = 'card-bars';
        indicators.forEach((ind) => {
            const note = card.notes[ind.key];
            const li = document.createElement('li');
            li.title = ind.help;
            const label = document.createElement('span');
            label.className = 'bar-label';
            label.textContent = ind.label;
            const track = document.createElement('span');
            track.className = 'bar-track';
            const fill = document.createElement('span');
            fill.className = 'bar-fill';
            fill.style.width = `${Math.max(0, Math.min(100, ((note ?? 0) / 20) * 100))}%`;
            track.append(fill);
            const value = document.createElement('span');
            value.className = 'bar-value';
            value.textContent = fmt1(note);
            li.append(label, track, value);
            bars.append(li);
        });
        body.append(bars);
        article.append(body);

        const foot = document.createElement('footer');
        foot.className = 'card-foot';
        const sim = card.sim || {};
        const parts = [`Points simulés : <strong>${fmt0(sim.points_mean)}</strong>`];
        if (kind === 'drivers') {
            parts.push(`Titre : <strong>${fmtPct(sim.champion_prob)}</strong>`);
            if (sim.real_points != null) parts.push(`Réel : <strong>${fmt0(sim.real_points)}</strong>`);
        }
        foot.innerHTML = parts.map((p) => `<span>${p}</span>`).join('');
        article.append(foot);
        return article;
    }

    function render(data) {
        const kind = state.kind;
        const cards = data[kind] || [];
        const indicators = data.indicators[kind];
        grid.replaceChildren(...cards.map((c) => buildCard(c, kind, indicators)));
        meta.textContent = `${cards.length} ${KIND_LABELS[kind]} · saison ${data.season} · ${data.method}`;
    }

    async function showSeason(season) {
        state.season = season;
        try {
            const data = await loadJson(`${DATA_DIR}/${season}.json`);
            render(data);
        } catch (err) {
            meta.textContent = 'Impossible de charger cette saison.';
            grid.replaceChildren();
            console.error(err);
        }
    }

    function setKind(kind) {
        state.kind = kind;
        kindButtons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.kind === kind)));
        if (state.season != null) showSeason(state.season);
    }

    async function init() {
        try {
            const { seasons } = await loadJson(`${DATA_DIR}/index.json`);
            const sorted = [...seasons].sort((a, b) => b - a);
            seasonSelect.replaceChildren(...sorted.map((y) => {
                const o = document.createElement('option');
                o.value = String(y);
                o.textContent = String(y);
                return o;
            }));
            const fromUrl = Number(new URLSearchParams(location.search).get('saison'));
            const initial = sorted.includes(fromUrl) ? fromUrl : sorted[0];
            seasonSelect.value = String(initial);
            await showSeason(initial);
        } catch (err) {
            meta.textContent = 'Données des cartes indisponibles.';
            console.error(err);
        }
    }

    seasonSelect.addEventListener('change', () => showSeason(Number(seasonSelect.value)));
    kindButtons.forEach((b) => b.addEventListener('click', () => setKind(b.dataset.kind)));
    init();
});

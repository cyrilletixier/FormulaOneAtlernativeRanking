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
            await initCareers();
        } catch (err) {
            meta.textContent = 'Données des cartes indisponibles.';
            console.error(err);
        }
    }

    // ----- courbes de carrière (valeur probable) -----
    const fieldSelect = document.getElementById('careers-field');
    const careersSvg = document.getElementById('careers-chart');
    const careersMeta = document.getElementById('careers-meta');
    const GP_COLORS = { 0: '#9aa0a6', 50: '#7aa2d6', 150: '#2f6fbf', 300: '#0b3d91' };
    let careers = null;

    function drawCareers() {
        const season = String(seasonSelect.value);
        const block = careers && careers.seasons[season];
        const f = block && block.fields[fieldSelect.value];
        if (!f) {
            careersSvg.replaceChildren();
            careersMeta.textContent = 'Pas de courbe pour cette saison (historique insuffisant, avant 1997).';
            return;
        }
        const ages = careers.ages;
        const W = 720, H = 360, P = { l: 56, r: 36, t: 16, b: 40 };
        const all = Object.values(f.grille).flat();
        const lo = Math.min(...all, -f.tau) - 0.05, hi = Math.max(...all, f.tau) + 0.05;
        const x = (a) => P.l + ((a - ages[0]) / (ages[ages.length - 1] - ages[0])) * (W - P.l - P.r);
        const y = (v) => P.t + (1 - (v - lo) / (hi - lo)) * (H - P.t - P.b);
        const ns = 'http://www.w3.org/2000/svg';
        const el = (tag, attrs, text) => {
            const n = document.createElementNS(ns, tag);
            Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
            if (text != null) n.textContent = text;
            return n;
        };
        const nodes = [];
        // axes
        nodes.push(el('line', { x1: P.l, x2: W - P.r, y1: y(0), y2: y(0), stroke: '#bbb', 'stroke-dasharray': '4 4' }));
        nodes.push(el('line', { x1: P.l, x2: P.l, y1: P.t, y2: H - P.b, stroke: '#888' }));
        nodes.push(el('line', { x1: P.l, x2: W - P.r, y1: H - P.b, y2: H - P.b, stroke: '#888' }));
        ages.filter((a) => a % 4 === 0).forEach((a) => nodes.push(el('text', { x: x(a), y: H - P.b + 18, 'text-anchor': 'middle', 'font-size': 12, fill: '#555' }, `${a} ans`)));
        [lo + 0.05, 0, hi - 0.05].forEach((v) => nodes.push(el('text', { x: P.l - 8, y: y(v) + 4, 'text-anchor': 'end', 'font-size': 12, fill: '#555' }, fmt1(v))));
        // bande ± tau autour de la courbe 150 GP
        const mid = f.grille['150'];
        const top = ages.map((a, i) => `${x(a)},${y(mid[i] + f.tau)}`);
        const bot = ages.map((a, i) => `${x(a)},${y(mid[i] - f.tau)}`).reverse();
        nodes.push(el('polygon', { points: [...top, ...bot].join(' '), fill: '#2f6fbf', 'fill-opacity': 0.12 }));
        // courbes par nombre de GP
        careers.gp.forEach((g) => {
            const v = f.grille[String(g)];
            nodes.push(el('polyline', { points: ages.map((a, i) => `${x(a)},${y(v[i])}`).join(' '), fill: 'none', stroke: GP_COLORS[g] || '#333', 'stroke-width': 2.5 }));
        });
        careersSvg.setAttribute('viewBox', `0 0 ${W} ${H}`);
        careersSvg.replaceChildren(...nodes);
        const legend = careers.gp.map((g) => `<span style="color:${GP_COLORS[g]}">■</span> ${g} GP`).join(' · ');
        careersMeta.innerHTML = `${f.label} · saison ${season} · écart-type du talent τ = ${fmt1(f.tau)}, bruit d'une saison s = ${fmt1(f.s)}, R² = ${f.r2 == null ? '—' : Number(f.r2).toLocaleString('fr-FR', { maximumFractionDigits: 3 })}, ${f.n_rows} lignes d'apprentissage. Courbes : ${legend}.`;
    }

    async function initCareers() {
        try {
            careers = await loadJson('data/careers.json');
            const first = Object.values(careers.seasons)[0];
            fieldSelect.replaceChildren(...Object.entries(first.fields).map(([k, v]) => {
                const o = document.createElement('option');
                o.value = k;
                o.textContent = v.label;
                return o;
            }));
            drawCareers();
        } catch (err) {
            careersMeta.textContent = 'Courbes de carrière indisponibles.';
            console.error(err);
        }
    }
    fieldSelect.addEventListener('change', drawCareers);

    seasonSelect.addEventListener('change', () => { showSeason(Number(seasonSelect.value)); drawCareers(); });
    kindButtons.forEach((b) => b.addEventListener('click', () => setKind(b.dataset.kind)));
    init();
});

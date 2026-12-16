/**
 * Utilitaires partagés et cache réseau en mémoire pour éviter
 * de re-télécharger les mêmes CSV / JSON entre onglets et interactions.
 */
(function initF1Utils(global) {
    const textCache = new Map();
    const jsonCache = new Map();

    // Colonnes techniques des CSV, jamais affichées telles quelles
    const HIDDEN_COLUMNS = [
        'date', 'officialName', 'careerRaceNumber', 'driverId', 'constructorId', 'laps',
        'rankKeyTier', 'rankInRace', 'actualScore', 'expectedScore', 'kUsed', 'nParticipants',
    ];

    const COLUMN_LABELS = {
        year: 'Saison', round: 'Manche', grandPrixId: 'Grand Prix', driverName: 'Pilote',
        constructorName: 'Écurie', constructorId: 'Écurie', gridPosition: 'Grille',
        positionRaw: 'Arrivée', positions: 'Arrivées', carsCounted: 'Voitures comptées',
        opponentsCount: 'Adversaires', eloBefore: 'ELO avant', eloAfter: 'ELO après',
        eloDelta: 'Gain / perte',
    };

    const RESULT_LABELS = {
        DNF: 'Abandon', DNS: 'Non parti', DNQ: 'Non qualifié', DNPQ: 'Non préqualifié',
        DSQ: 'Disqualifié', NC: 'Non classé',
    };

    const GP_NAMES = {
        '70th-anniversary': '70e anniversaire', 'abu-dhabi': 'Abou Dabi', argentina: 'Argentine',
        australia: 'Australie', austria: 'Autriche', azerbaijan: 'Azerbaïdjan', bahrain: 'Bahreïn',
        'barcelona-catalunya': 'Barcelone-Catalogne', belgium: 'Belgique', brazil: 'Brésil',
        'caesars-palace': 'Caesars Palace', canada: 'Canada', china: 'Chine', dallas: 'Dallas',
        detroit: 'Détroit', eifel: 'Eifel', 'emilia-romagna': 'Émilie-Romagne', europe: 'Europe',
        france: 'France', germany: 'Allemagne', 'great-britain': 'Grande-Bretagne',
        hungary: 'Hongrie', india: 'Inde', indianapolis: 'Indianapolis', italy: 'Italie',
        japan: 'Japon', korea: 'Corée', 'las-vegas': 'Las Vegas', luxembourg: 'Luxembourg',
        malaysia: 'Malaisie', mexico: 'Mexique', miami: 'Miami', monaco: 'Monaco', morocco: 'Maroc',
        netherlands: 'Pays-Bas', pacific: 'Pacifique', pescara: 'Pescara', portugal: 'Portugal',
        qatar: 'Qatar', russia: 'Russie', sakhir: 'Sakhir', 'san-marino': 'Saint-Marin',
        'sao-paulo': 'São Paulo', 'saudi-arabia': 'Arabie saoudite', singapore: 'Singapour',
        'south-africa': 'Afrique du Sud', spain: 'Espagne', styria: 'Styrie', sweden: 'Suède',
        switzerland: 'Suisse', turkey: 'Turquie', tuscany: 'Toscane',
        'united-states': 'États-Unis', 'united-states-west': 'États-Unis Ouest',
    };

    function fetchTextCached(url) {
        if (!textCache.has(url)) {
            const p = fetch(url)
                .then(resp => {
                    if (!resp.ok) throw new Error(`HTTP ${resp.status} (${url})`);
                    return resp.text();
                })
                .catch(err => {
                    textCache.delete(url);
                    throw err;
                });
            textCache.set(url, p);
        }
        return textCache.get(url);
    }

    function fetchJsonCached(url) {
        if (!jsonCache.has(url)) {
            const p = fetch(url)
                .then(resp => {
                    if (!resp.ok) throw new Error(`HTTP ${resp.status} (${url})`);
                    return resp.json();
                })
                .catch(err => {
                    jsonCache.delete(url);
                    throw err;
                });
            jsonCache.set(url, p);
        }
        return jsonCache.get(url);
    }

    function getEloIndex() {
        return fetchJsonCached('data/elo/index.json').catch(() => null);
    }

    function getHistoriqueCsv() {
        return fetchTextCached('data/historique.csv');
    }

    function buildDriverNameToId(indexData) {
        const map = new Map();
        const drivers = indexData?.drivers || [];
        for (const d of drivers) {
            if (d?.name && d?.id) {
                map.set(d.name, d.id);
            }
        }
        return map;
    }

    function parseCsv(text) {
        const lines = text.split(/\r?\n/);
        const rows = [];
        for (let i = 0; i < lines.length; i++) {
            const line = lines[i];
            if (line.trim() !== '') {
                rows.push(line.split(','));
            }
        }
        return rows;
    }

    function gpName(id) {
        return GP_NAMES[id] || id || '';
    }

    function formatElo(value) {
        const num = Number.parseFloat(value);
        return Number.isFinite(num) ? String(Math.round(num)) : value;
    }

    function formatCell(column, value) {
        if (column === 'eloBefore' || column === 'eloAfter') return formatElo(value);
        if (column === 'eloDelta') {
            const num = Number.parseFloat(value);
            if (!Number.isFinite(num)) return value;
            return `${num > 0 ? '+' : ''}${num.toFixed(1).replace('.', ',')}`;
        }
        if (column === 'grandPrixId') return gpName(value);
        if (column === 'positionRaw') return RESULT_LABELS[value] || value;
        if (column === 'positions') {
            return value.split(' / ').map(v => RESULT_LABELS[v] || v).join(' / ');
        }
        return value;
    }

    function createDriverCell(driverName, driverNameToId) {
        const td = document.createElement('td');
        const driverId = driverNameToId instanceof Map
            ? driverNameToId.get(driverName)
            : driverNameToId?.[driverName];
        if (driverId) {
            const a = document.createElement('a');
            a.className = 'driver-link';
            a.href = `driver.html?id=${encodeURIComponent(driverId)}`;
            a.textContent = driverName || '';
            td.appendChild(a);
        } else {
            td.textContent = driverName || '';
        }
        return td;
    }

    /** Première cellule d'un classement : rang et nom restent visibles ensemble. */
    function createNameCell(rank, name, driverNameToId) {
        const td = createDriverCell(name, driverNameToId);
        const num = Number.parseInt(rank, 10);
        const badge = document.createElement('span');
        badge.className = `rank-badge${num >= 1 && num <= 3 ? ` rank-${num}` : ''}`;
        badge.textContent = rank || '';
        td.prepend(badge);
        return td;
    }

    /** En-têtes de colonnes « AUSR » / « AUS » : infobulle avec le nom du Grand Prix. */
    function createEventHeader(code, races) {
        const th = document.createElement('th');
        const hasSession = code.length === 4;
        const prefix = code.slice(0, 3);
        const names = [...new Set((races || [])
            .filter(r => (r.grandPrixId || '').slice(0, 3).toUpperCase() === prefix)
            .map(r => gpName(r.grandPrixId)))];
        const sprint = hasSession && code.endsWith('S');
        th.textContent = sprint ? `${prefix} sprint` : prefix;
        if (names.length) th.title = `${names.join(' / ')}${sprint ? ' (sprint)' : ''}`;
        return th;
    }

    /** Tableau générique à partir d'un CSV ELO : colonnes traduites et formatées. */
    function renderDataTable(rows, headRow, body, { hidden = [], names = {}, links = false } = {}) {
        if (rows.length < 2) {
            headRow.replaceChildren(document.createElement('th'));
            renderStatusRow(body, 1, 'Aucune donnée disponible.');
            return;
        }
        body.closest('table').classList.remove('is-ranking');
        const header = rows[0];
        const skip = new Set([...HIDDEN_COLUMNS.filter(c => !(c in names)), ...hidden]);
        const columns = header.map((name, index) => ({ name, index })).filter(c => !skip.has(c.name));
        const idxDriverId = header.indexOf('driverId');

        headRow.replaceChildren(...columns.map(c => {
            const th = document.createElement('th');
            th.textContent = COLUMN_LABELS[c.name] || c.name;
            return th;
        }));

        const frag = document.createDocumentFragment();
        for (let i = 1; i < rows.length; i++) {
            const row = rows[i];
            const tr = document.createElement('tr');
            for (const col of columns) {
                const raw = row[col.index] || '';
                const td = document.createElement('td');
                if (links && col.name === 'driverName' && idxDriverId >= 0) {
                    const a = document.createElement('a');
                    a.className = 'driver-link';
                    a.href = `driver.html?id=${encodeURIComponent(row[idxDriverId])}`;
                    a.textContent = raw;
                    td.appendChild(a);
                } else {
                    td.textContent = names[col.name]?.get(raw) || formatCell(col.name, raw);
                }
                tr.appendChild(td);
            }
            frag.appendChild(tr);
        }
        body.replaceChildren(frag);
    }

    /** Remplace une liste « Vue » par des boutons visibles d'un coup d'œil. */
    function segmented(select) {
        const group = document.createElement('div');
        group.className = 'segmented';
        group.setAttribute('role', 'group');
        group.setAttribute('aria-label', 'Vue');
        const sync = () => group.querySelectorAll('button').forEach(b => {
            b.setAttribute('aria-pressed', String(b.dataset.value === select.value));
        });
        for (const option of select.options) {
            const button = document.createElement('button');
            button.type = 'button';
            button.dataset.value = option.value;
            button.textContent = option.textContent;
            button.addEventListener('click', () => {
                select.value = option.value;
                select.dispatchEvent(new Event('change'));
            });
            group.appendChild(button);
        }
        select.addEventListener('change', sync);
        select.hidden = true;
        select.after(group);
        sync();
        return sync;
    }

    /** Survol à la souris ou appui sur écran tactile. */
    function onPointer(element, handler) {
        element.addEventListener('pointermove', handler);
        element.addEventListener('pointerdown', handler);
    }

    function chartWidth(container) {
        return Math.max(320, Math.round(container.clientWidth) || 1000);
    }

    function renderStatusRow(tbody, colspan, message) {
        const tr = document.createElement('tr');
        const td = document.createElement('td');
        td.colSpan = Math.max(1, colspan || 1);
        td.className = 'table-state';
        td.textContent = message;
        tr.appendChild(td);
        tbody.replaceChildren(tr);
    }

    function normalizeSearch(value) {
        return String(value || '')
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '')
            .toLowerCase()
            .trim();
    }

    function debounce(fn, delayMs = 120) {
        let timer = null;
        return function debounced(...args) {
            if (timer !== null) clearTimeout(timer);
            timer = setTimeout(() => {
                timer = null;
                fn.apply(this, args);
            }, delayMs);
        };
    }

    // ── Repères des graphiques ELO : changements de saison et titres mondiaux ──

    const SVG_NS = 'http://www.w3.org/2000/svg';

    /**
     * Titres mondiaux lus dans champions.csv.
     * Retourne { drivers: Map<nom, Set<année>>, constructors: Map<nom, Set<année>> }.
     */
    function getChampionTitles() {
        return fetchTextCached('data/champions.csv').then((text) => {
            const rows = parseCsv(text);
            const header = rows[0] || [];
            const idxYear = header.indexOf('année');
            const idxDriver = header.indexOf('champion pilote');
            const idxConstructor = header.indexOf('champion constructeur');
            const drivers = new Map();
            const constructors = new Map();
            const add = (map, name, year) => {
                if (!name) return;
                if (!map.has(name)) map.set(name, new Set());
                map.get(name).add(year);
            };
            for (let i = 1; i < rows.length; i++) {
                const r = rows[i];
                const year = String(r[idxYear] || '').trim();
                if (!year) continue;
                if (idxDriver >= 0) add(drivers, (r[idxDriver] || '').trim(), year);
                if (idxConstructor >= 0) add(constructors, (r[idxConstructor] || '').trim(), year);
            }
            return { drivers, constructors };
        });
    }

    /**
     * Trace une ligne verticale légère entre la dernière course d'une saison
     * et la première de la suivante. `points` : triés, avec `year` et `raceNo`.
     */
    function addSeasonLines(svg, points, xScale, pad, height) {
        const group = document.createElementNS(SVG_NS, 'g');
        group.setAttribute('class', 'elo-season-lines');
        for (let i = 1; i < points.length; i++) {
            const prev = points[i - 1];
            const curr = points[i];
            if (String(prev.year) === String(curr.year)) continue;
            const x = (xScale(prev.raceNo) + xScale(curr.raceNo)) / 2;
            const line = document.createElementNS(SVG_NS, 'line');
            line.setAttribute('x1', x);
            line.setAttribute('x2', x);
            line.setAttribute('y1', pad);
            line.setAttribute('y2', height - pad);
            line.setAttribute('class', 'elo-season-line');
            group.appendChild(line);
        }
        svg.appendChild(group);
    }

    /** Dernier point de chaque saison titrée : Map<année, point>. */
    function titlePoints(points, titleYears) {
        const result = new Map();
        if (!titleYears || !titleYears.size) return result;
        for (const p of points) {
            const year = String(p.year);
            if (titleYears.has(year)) result.set(year, p);
        }
        return result;
    }

    function starPath(cx, cy, outer, inner) {
        let d = '';
        for (let i = 0; i < 10; i++) {
            const r = i % 2 === 0 ? outer : inner;
            const a = -Math.PI / 2 + (i * Math.PI) / 5;
            d += `${i === 0 ? 'M' : 'L'} ${(cx + r * Math.cos(a)).toFixed(2)} ${(cy + r * Math.sin(a)).toFixed(2)} `;
        }
        return `${d}Z`;
    }

    /**
     * Place une petite étoile sur la courbe à la dernière course de chaque
     * saison titrée. Retourne l'ensemble des points marqués (pour l'infobulle).
     */
    function addTitleStars(svg, points, titleYears, xScale, yScale, label) {
        const marked = titlePoints(points, titleYears);
        const group = document.createElementNS(SVG_NS, 'g');
        group.setAttribute('class', 'elo-title-stars');
        for (const [year, p] of marked) {
            const star = document.createElementNS(SVG_NS, 'path');
            star.setAttribute('d', starPath(xScale(p.raceNo), yScale(p.elo), 6.5, 2.8));
            star.setAttribute('class', 'elo-title-star');
            const title = document.createElementNS(SVG_NS, 'title');
            title.textContent = `${label} ${year}`;
            star.appendChild(title);
            group.appendChild(star);
        }
        svg.appendChild(group);
        return new Set(marked.values());
    }

    global.F1Utils = {
        fetchTextCached,
        fetchJsonCached,
        getEloIndex,
        getHistoriqueCsv,
        buildDriverNameToId,
        parseCsv,
        gpName,
        formatElo,
        createDriverCell,
        createNameCell,
        createEventHeader,
        renderDataTable,
        segmented,
        onPointer,
        chartWidth,
        renderStatusRow,
        normalizeSearch,
        debounce,
        getChampionTitles,
        addSeasonLines,
        addTitleStars,
    };
})(globalThis);

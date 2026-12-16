function createSvgEl(tag) {
    return document.createElementNS('http://www.w3.org/2000/svg', tag);
}

function addGridAndAxes(svg, pad, width, height, minY, maxY, yScale) {
    const ticks = 4;
    for (let i = 0; i <= ticks; i++) {
        const val = minY + ((maxY - minY) * i) / ticks;
        const y = yScale(val);

        if (i > 0) {
            const grid = createSvgEl('line');
            grid.setAttribute('x1', pad);
            grid.setAttribute('x2', width - pad);
            grid.setAttribute('y1', y);
            grid.setAttribute('y2', y);
            grid.setAttribute('class', 'elo-grid-line');
            svg.appendChild(grid);
        }

        const label = createSvgEl('text');
        label.setAttribute('x', pad - 8);
        label.setAttribute('y', y + 4);
        label.setAttribute('text-anchor', 'end');
        label.setAttribute('class', 'elo-label');
        label.textContent = Math.round(val);
        svg.appendChild(label);
    }

    const axis = createSvgEl('path');
    axis.setAttribute('d', `M ${pad} ${pad} L ${pad} ${height - pad} L ${width - pad} ${height - pad}`);
    axis.setAttribute('class', 'elo-axis');
    svg.appendChild(axis);
}

const ERA_SERIES = [
    { era: 'moderne', label: 'Ère moderne (depuis 1980)', cls: 'elo-line' },
    { era: 'pionniers', label: 'Pionniers (1950-1979)', cls: 'elo-line' },
];

// Un point n'est affiché que s'il repose sur au moins 5 pilotes distincts
const MIN_DRIVERS_PER_POINT = 5;

/** Courbes ELO moyennes par époque : [{ era, label, cls, points: [{ x, mean, nDrivers }] }]. */
function parseMeanEloCurves(csvText, xColumnName) {
    const rows = globalThis.F1Utils.parseCsv(csvText);
    if (!rows.length) return [];

    const header = rows[0];
    const idxEra = header.indexOf('era');
    const idxX = header.indexOf(xColumnName);
    const idxMean = header.indexOf('meanElo');
    const idxDrivers = header.indexOf('nDrivers');
    if (idxX < 0 || idxMean < 0) return [];

    const byEra = new Map();
    for (let i = 1; i < rows.length; i++) {
        const r = rows[i];
        const era = idxEra >= 0 ? r[idxEra] : 'moderne';
        const x = Number.parseInt(r[idxX] || '', 10);
        const mean = Number.parseFloat(r[idxMean] || '');
        const n = idxDrivers >= 0 ? Number.parseInt(r[idxDrivers] || '', 10) : Number.NaN;
        if (!Number.isFinite(x) || !Number.isFinite(mean)) continue;
        if (Number.isFinite(n) && n < MIN_DRIVERS_PER_POINT) continue;
        if (!byEra.has(era)) byEra.set(era, []);
        byEra.get(era).push({ x, mean, nDrivers: Number.isFinite(n) ? n : null });
    }

    return ERA_SERIES
        .filter(s => byEra.has(s.era))
        .map(s => ({ ...s, points: byEra.get(s.era).sort((a, b) => a.x - b.x) }));
}

function renderMeanEloChart(container, tooltip, series, { formatAxisX, formatTooltipX }) {
    container.replaceChildren();
    if (tooltip) {
        tooltip.classList.remove('visible');
        tooltip.textContent = '';
    }

    const all = series.flatMap(s => s.points);
    if (!all.length) {
        container.textContent = 'Aucune donnée.';
        return;
    }

    const width = globalThis.F1Utils.chartWidth(container);
    const height = 320;
    const pad = 48;

    const xs = all.map(p => p.x);
    const ys = all.map(p => p.mean);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);

    const spanX = Math.max(1, maxX - minX);
    const spanY = Math.max(1e-9, maxY - minY);

    const xScale = (x) => pad + (x - minX) * ((width - 2 * pad) / spanX);
    const yScale = (y) => (height - pad) - (y - minY) * ((height - 2 * pad) / spanY);

    const svg = createSvgEl('svg');
    svg.setAttribute('class', 'elo-svg');
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('width', '100%');
    svg.setAttribute('height', String(height));
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');

    addGridAndAxes(svg, pad, width, height, minY, maxY, yScale);

    for (const s of series) {
        let d = '';
        s.points.forEach((p, i) => {
            const gap = i === 0 ? 1 : (p.x - s.points[i - 1].x);
            d += `${(i === 0 || gap > 1) ? 'M' : 'L'} ${xScale(p.x)} ${yScale(p.mean)} `;
        });
        const line = createSvgEl('path');
        line.setAttribute('d', d);
        line.setAttribute('class', s.cls);
        svg.appendChild(line);
    }

    const labelMinX = createSvgEl('text');
    labelMinX.setAttribute('x', pad);
    labelMinX.setAttribute('y', height - 14);
    labelMinX.setAttribute('class', 'elo-label');
    labelMinX.textContent = formatAxisX(minX);
    svg.appendChild(labelMinX);

    const labelMaxX = createSvgEl('text');
    labelMaxX.setAttribute('x', width - pad);
    labelMaxX.setAttribute('y', height - 14);
    labelMaxX.setAttribute('text-anchor', 'end');
    labelMaxX.setAttribute('class', 'elo-label');
    labelMaxX.textContent = formatAxisX(maxX);
    svg.appendChild(labelMaxX);

    // Curseur interactif au survol : une pastille par courbe
    const hoverLine = createSvgEl('line');
    hoverLine.setAttribute('y1', pad);
    hoverLine.setAttribute('y2', height - pad);
    hoverLine.setAttribute('class', 'elo-hover-line');
    hoverLine.style.display = 'none';
    svg.appendChild(hoverLine);

    const dots = series.map(s => {
        const dot = createSvgEl('circle');
        dot.setAttribute('r', '4.5');
        dot.setAttribute('class', s.cls.includes('alt') ? 'elo-hover-dot elo-hover-dot-alt' : 'elo-hover-dot');
        dot.style.display = 'none';
        svg.appendChild(dot);
        return dot;
    });

    globalThis.F1Utils.onPointer(svg, (evt) => {
        const rect = svg.getBoundingClientRect();
        if (!rect.width) return;
        const svgX = ((evt.clientX - rect.left) / rect.width) * width;
        const targetX = Math.round(minX + ((svgX - pad) / (width - 2 * pad)) * spanX);
        const x = Math.min(maxX, Math.max(minX, targetX));

        const cx = xScale(x);
        hoverLine.setAttribute('x1', cx);
        hoverLine.setAttribute('x2', cx);
        hoverLine.style.display = '';

        const parts = [];
        series.forEach((s, i) => {
            const p = s.points.find(pt => pt.x === x);
            if (!p) {
                dots[i].style.display = 'none';
                return;
            }
            dots[i].setAttribute('cx', cx);
            dots[i].setAttribute('cy', yScale(p.mean));
            dots[i].style.display = '';
            const n = p.nDrivers !== null ? ` (${p.nDrivers} pilotes)` : '';
            parts.push(`${s.label} : <strong>${Math.round(p.mean)}</strong>${n}`);
        });

        if (!parts.length) {
            hoverLine.style.display = 'none';
            if (tooltip) tooltip.classList.remove('visible');
            return;
        }
        if (tooltip) {
            tooltip.innerHTML = `${formatTooltipX(x)} · ${parts.join(' · ')}`;
            tooltip.classList.add('visible');
        }
    });

    svg.addEventListener('pointerleave', (evt) => {
        if (evt.pointerType !== 'mouse') return;
        hoverLine.style.display = 'none';
        dots.forEach(d => { d.style.display = 'none'; });
        if (tooltip) tooltip.classList.remove('visible');
    });

    if (series.length < 2) {
        container.appendChild(svg);
        return;
    }

    const legend = document.createElement('div');
    legend.className = 'chart-legend';
    for (const s of series) {
        const item = document.createElement('span');
        item.className = `chart-legend-item${s.cls.includes('alt') ? ' is-alt' : ''}`;
        item.textContent = s.label;
        legend.appendChild(item);
    }

    container.append(legend, svg);
}

document.addEventListener('DOMContentLoaded', () => {
    const {
        getEloIndex,
        fetchTextCached,
        fetchJsonCached,
        parseCsv,
        formatElo,
        createNameCell,
        renderDataTable,
        renderStatusRow,
        normalizeSearch,
        debounce,
        segmented,
        gpName,
    } = globalThis.F1Utils;

    const viewSelector = document.getElementById('elo-view');
    const searchWrap = document.getElementById('elo-search-wrap');
    const searchInput = document.getElementById('elo-search');
    const countMeta = document.getElementById('elo-count');
    const yearSelectorWrap = document.getElementById('elo-year-selector');
    const yearSelector = document.getElementById('elo-year');
    const yearPrevBtn = document.getElementById('elo-year-prev');
    const yearNextBtn = document.getElementById('elo-year-next');
    const raceSelectorWrap = document.getElementById('elo-race-selector');
    const raceSelector = document.getElementById('elo-race');

    const chartContainer = document.getElementById('elo-age-container');
    const chartEl = document.getElementById('elo-age-chart');
    const chartTooltip = document.getElementById('elo-age-tooltip');
    const chartCaption = document.getElementById('elo-chart-caption');
    const tableContainer = document.getElementById('elo-table-container');

    const headRow = document.getElementById('elo-head-row');
    const body = document.getElementById('elo-body');

    let indexData = null;
    let raceYears = [];
    let initialized = false;
    let loadSeq = 0;

    segmented(viewSelector);
    // Époque des courbes par âge et par expérience
    const eraSelector = document.getElementById('elo-era');
    segmented(eraSelector);
    eraSelector.addEventListener('change', () => {
        if (viewSelector.value === 'age') loadAgeCurve();
        else if (viewSelector.value === 'races') loadRacesCurve();
    });

    function setView(view) {
        const isRanking = view === 'ranking' || view === 'current';
        const isRace = view === 'race';
        const isChart = view === 'age' || view === 'races';

        searchWrap.style.display = isRanking ? '' : 'none';
        countMeta.style.display = isRanking ? '' : 'none';
        yearSelectorWrap.style.display = isRace ? '' : 'none';
        raceSelectorWrap.style.display = isRace ? '' : 'none';
        chartContainer.style.display = isChart ? '' : 'none';
        tableContainer.style.display = isChart ? 'none' : '';
        chartCaption.textContent = view === 'age'
            ? 'Niveau ELO moyen des pilotes selon leur âge (chaque point repose sur au moins 5 pilotes).'
            : 'Niveau ELO moyen des pilotes selon le nombre de courses disputées (chaque point repose sur au moins 5 pilotes).';
    }

    function loadRanking() {
        const seq = ++loadSeq;
        const current = viewSelector.value === 'current';
        renderStatusRow(body, 1, 'Chargement du classement…');
        fetchTextCached('data/elo/classement.csv')
            .then(text => {
                if (seq !== loadSeq) return;
                let [, ...rows] = parseCsv(text);
                if (current) {
                    // Pilotes actifs : ont couru pendant la dernière saison disputée,
                    // classés par leur dernier ELO
                    const lastSeason = Math.max(...rows.map(r => Number(r[7]) || 0));
                    rows = rows
                        .filter(r => Number(r[7]) === lastSeason)
                        .sort((a, b) => Number(b[4]) - Number(a[4]));
                }
                body.closest('table').classList.add('is-ranking');
                const needle = normalizeSearch(searchInput.value);

                const labels = current
                    ? ['Pilote', 'ELO actuel', 'Meilleur ELO', 'Atteint en', 'Courses', 'Carrière']
                    : ['Pilote', 'Meilleur ELO', 'Atteint en', 'Dernier ELO', 'Courses', 'Carrière'];
                headRow.replaceChildren(
                    ...labels.map(label => {
                        const th = document.createElement('th');
                        th.textContent = label;
                        return th;
                    }),
                );

                const frag = document.createDocumentFragment();
                let displayed = 0;
                rows.forEach(([id, name, peak, peakYear, last, races, first, end], i) => {
                    if (needle && !normalizeSearch(name).includes(needle)) return;
                    const tr = document.createElement('tr');
                    tr.appendChild(createNameCell(String(i + 1), name, new Map([[name, id]])));
                    const career = first === end ? first : `${first}–${end}`;
                    const values = current
                        ? [formatElo(last), formatElo(peak), peakYear, races, career]
                        : [formatElo(peak), peakYear, formatElo(last), races, career];
                    values.forEach((value, j) => {
                        const td = document.createElement('td');
                        if (j === 0) td.className = 'points-cell';
                        td.textContent = value;
                        tr.appendChild(td);
                    });
                    frag.appendChild(tr);
                    displayed++;
                });

                if (displayed) body.replaceChildren(frag);
                else renderStatusRow(body, 6, 'Aucun pilote trouvé.');
                countMeta.textContent = needle
                    ? `${displayed} / ${rows.length} pilotes`
                    : `${rows.length} pilotes`;
            })
            .catch(err => {
                if (seq !== loadSeq) return;
                console.error('Erreur chargement classement ELO:', err);
                renderStatusRow(body, 1, 'Erreur de chargement.');
            });
    }

    function loadRace(year, raceFile) {
        const seq = ++loadSeq;
        renderStatusRow(body, headRow.children.length || 1, 'Chargement de la course…');
        Promise.all([
            fetchTextCached(`data/elo/races/${year}/${raceFile}`),
            fetchJsonCached('data/elo_constructeurs/index.json').catch(() => null),
        ])
            .then(([csvText, constructors]) => {
                if (seq !== loadSeq) return;
                const teams = new Map((constructors?.constructors || []).map(c => [c.id, c.name]));
                renderDataTable(parseCsv(csvText), headRow, body, {
                    hidden: ['year', 'round', 'grandPrixId'],
                    names: { constructorId: teams },
                    links: true,
                });
            })
            .catch(err => {
                if (seq !== loadSeq) return;
                console.error('Erreur chargement course ELO:', err);
                renderStatusRow(body, 1, 'Erreur de chargement.');
            });
    }

    function loadAgeCurve() {
        const seq = ++loadSeq;
        if (!chartEl) return;
        chartEl.setAttribute('aria-label', 'Graphique ELO moyen par âge');
        chartEl.textContent = 'Chargement du graphique…';
        fetchTextCached('data/elo/elo_by_age.csv')
            .then((t) => {
                if (seq !== loadSeq) return;
                const series = parseMeanEloCurves(t, 'age').filter(s => s.era === eraSelector.value);
                renderMeanEloChart(chartEl, chartTooltip, series, {
                    formatAxisX: (v) => `${v} ans`,
                    formatTooltipX: (v) => `${v} ans`,
                });
            })
            .catch(err => {
                if (seq !== loadSeq) return;
                console.error('Erreur chargement ELO par âge:', err);
                chartEl.textContent = 'Erreur de chargement.';
            });
    }

    function loadRacesCurve() {
        const seq = ++loadSeq;
        if (!chartEl) return;
        chartEl.setAttribute('aria-label', 'Graphique ELO moyen par nombre de courses');
        chartEl.textContent = 'Chargement du graphique…';
        fetchTextCached('data/elo/elo_by_races.csv')
            .then((t) => {
                if (seq !== loadSeq) return;
                const series = parseMeanEloCurves(t, 'raceCount').filter(s => s.era === eraSelector.value);
                renderMeanEloChart(chartEl, chartTooltip, series, {
                    formatAxisX: (v) => `${v} GP`,
                    formatTooltipX: (v) => `${v}${v === 1 ? 'ère' : 'e'} course`,
                });
            })
            .catch(err => {
                if (seq !== loadSeq) return;
                console.error('Erreur chargement ELO par nombre de courses:', err);
                chartEl.textContent = 'Données non générées. Lancez « python3 src/scripts/generate_elo_by_races.py » (ou updatedata.sh).';
            });
    }

    function updateYearNavButtons() {
        if (!yearPrevBtn || !yearNextBtn) return;
        const idx = yearSelector.selectedIndex;
        const n = yearSelector.options.length;
        // Tri décroissant (plus récent en premier)
        yearPrevBtn.disabled = idx < 0 || idx >= n - 1;
        yearNextBtn.disabled = idx <= 0;
    }

    function populateRacesForYear(year, shouldLoad) {
        const races = (indexData?.racesByYear?.[year] || []).slice();
        races.sort((a, b) => (a.round || 0) - (b.round || 0));

        const frag = document.createDocumentFragment();
        for (const r of races) {
            const opt = document.createElement('option');
            opt.value = r.file;
            opt.textContent = r.officialName
                ? `${String(r.round).padStart(2, '0')} - ${gpName(r.grandPrixId)}`
                : `${String(r.round).padStart(2, '0')} - ${gpName(r.grandPrixId) || r.file}`;
            frag.appendChild(opt);
        }
        raceSelector.replaceChildren(frag);

        if (shouldLoad && races.length) {
            loadRace(year, races[0].file);
        }
    }

    function populateYearsAndRaces() {
        const racesByYear = indexData?.racesByYear || {};
        raceYears = Object.keys(racesByYear).sort((a, b) => b.localeCompare(a, 'fr'));

        const frag = document.createDocumentFragment();
        for (const y of raceYears) {
            const opt = document.createElement('option');
            opt.value = y;
            opt.textContent = y;
            frag.appendChild(opt);
        }
        yearSelector.replaceChildren(frag);

        if (raceYears.length) {
            populateRacesForYear(raceYears[0], viewSelector.value === 'race');
        }
        updateYearNavButtons();
    }

    function stepYear(delta) {
        const idx = yearSelector.selectedIndex + delta;
        if (idx >= 0 && idx < yearSelector.options.length) {
            yearSelector.selectedIndex = idx;
            yearSelector.dispatchEvent(new Event('change'));
        }
    }

    function init() {
        if (initialized) return;
        initialized = true;
        setView(viewSelector.value);
        loadRanking();

        getEloIndex()
            .then(data => {
                if (!data) throw new Error('Index ELO indisponible');
                indexData = data;
                populateYearsAndRaces();
            })
            .catch(err => console.error('Erreur chargement index ELO:', err));
    }

    viewSelector.addEventListener('change', () => {
        setView(viewSelector.value);
        if (viewSelector.value === 'ranking' || viewSelector.value === 'current') {
            loadRanking();
        } else if (viewSelector.value === 'age') {
            loadAgeCurve();
        } else if (viewSelector.value === 'races') {
            loadRacesCurve();
        } else if (yearSelector.value && raceSelector.value) {
            loadRace(yearSelector.value, raceSelector.value);
        }
    });

    searchInput.addEventListener('input', debounce(loadRanking, 120));

    yearSelector.addEventListener('change', () => {
        populateRacesForYear(yearSelector.value, viewSelector.value === 'race');
        updateYearNavButtons();
    });

    if (yearPrevBtn) yearPrevBtn.addEventListener('click', () => stepYear(+1));
    if (yearNextBtn) yearNextBtn.addEventListener('click', () => stepYear(-1));

    raceSelector.addEventListener('change', () => {
        loadRace(yearSelector.value, raceSelector.value);
    });

    document.addEventListener('f1:tab-activated', (e) => {
        if (e.detail?.tabId === 'elo') init();
    });

    if (document.getElementById('elo')?.classList.contains('active')) {
        init();
    }
});

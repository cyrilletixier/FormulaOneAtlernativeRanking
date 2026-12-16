/** Page Statistiques : âge moyen et expérience moyenne des pilotes par saison. */

function statsSvgEl(tag) {
    return document.createElementNS('http://www.w3.org/2000/svg', tag);
}

function renderSeasonChart(container, tooltip, points, { format, label }) {
    container.replaceChildren();
    if (!points.length) {
        container.textContent = 'Aucune donnée.';
        return;
    }

    const width = globalThis.F1Utils.chartWidth(container);
    const height = 300;
    const pad = 48;

    const xs = points.map(p => p.year);
    const ys = points.map(p => p.value);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.floor(Math.min(...ys));
    const maxY = Math.ceil(Math.max(...ys));
    const spanX = Math.max(1, maxX - minX);
    const spanY = Math.max(1e-9, maxY - minY);
    const xScale = (x) => pad + (x - minX) * ((width - 2 * pad) / spanX);
    const yScale = (y) => (height - pad) - (y - minY) * ((height - 2 * pad) / spanY);

    const svg = statsSvgEl('svg');
    svg.setAttribute('class', 'elo-svg');
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('width', '100%');
    svg.setAttribute('height', String(height));
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');

    const ticks = 4;
    for (let i = 0; i <= ticks; i++) {
        const val = minY + (spanY * i) / ticks;
        const y = yScale(val);
        if (i > 0) {
            const grid = statsSvgEl('line');
            grid.setAttribute('x1', pad);
            grid.setAttribute('x2', width - pad);
            grid.setAttribute('y1', y);
            grid.setAttribute('y2', y);
            grid.setAttribute('class', 'elo-grid-line');
            svg.appendChild(grid);
        }
        const text = statsSvgEl('text');
        text.setAttribute('x', pad - 8);
        text.setAttribute('y', y + 4);
        text.setAttribute('text-anchor', 'end');
        text.setAttribute('class', 'elo-label');
        text.textContent = format(val, true);
        svg.appendChild(text);
    }

    // Décennies en repère
    for (let y = Math.ceil(minX / 10) * 10; y <= maxX; y += 10) {
        const text = statsSvgEl('text');
        text.setAttribute('x', xScale(y));
        text.setAttribute('y', height - 14);
        text.setAttribute('text-anchor', 'middle');
        text.setAttribute('class', 'elo-label');
        text.textContent = String(y);
        svg.appendChild(text);
    }

    const axis = statsSvgEl('path');
    axis.setAttribute('d', `M ${pad} ${pad} L ${pad} ${height - pad} L ${width - pad} ${height - pad}`);
    axis.setAttribute('class', 'elo-axis');
    svg.appendChild(axis);

    const line = statsSvgEl('path');
    line.setAttribute('d', points.map((p, i) => `${i ? 'L' : 'M'} ${xScale(p.year)} ${yScale(p.value)}`).join(' '));
    line.setAttribute('class', 'elo-line');
    svg.appendChild(line);

    const hoverLine = statsSvgEl('line');
    hoverLine.setAttribute('y1', pad);
    hoverLine.setAttribute('y2', height - pad);
    hoverLine.setAttribute('class', 'elo-hover-line');
    hoverLine.style.display = 'none';
    svg.appendChild(hoverLine);

    const dot = statsSvgEl('circle');
    dot.setAttribute('r', '4.5');
    dot.setAttribute('class', 'elo-hover-dot');
    dot.style.display = 'none';
    svg.appendChild(dot);

    globalThis.F1Utils.onPointer(svg, (evt) => {
        const rect = svg.getBoundingClientRect();
        if (!rect.width) return;
        const svgX = ((evt.clientX - rect.left) / rect.width) * width;
        const target = minX + ((svgX - pad) / (width - 2 * pad)) * spanX;
        let closest = points[0];
        for (const p of points) {
            if (Math.abs(p.year - target) < Math.abs(closest.year - target)) closest = p;
        }
        const cx = xScale(closest.year);
        hoverLine.setAttribute('x1', cx);
        hoverLine.setAttribute('x2', cx);
        hoverLine.style.display = '';
        dot.setAttribute('cx', cx);
        dot.setAttribute('cy', yScale(closest.value));
        dot.style.display = '';
        tooltip.innerHTML = `${closest.year} · ${label} <strong>${format(closest.value)}</strong> (${closest.nDrivers} pilotes, ${closest.nRaces} courses)`;
        tooltip.classList.add('visible');
    });

    svg.addEventListener('pointerleave', (evt) => {
        if (evt.pointerType !== 'mouse') return;
        hoverLine.style.display = 'none';
        dot.style.display = 'none';
        tooltip.classList.remove('visible');
    });

    container.appendChild(svg);
}

document.addEventListener('DOMContentLoaded', () => {
    const { fetchTextCached, parseCsv, debounce } = globalThis.F1Utils;
    const ageChart = document.getElementById('stats-age-chart');
    const expChart = document.getElementById('stats-exp-chart');
    const ageTooltip = document.getElementById('stats-age-tooltip');
    const expTooltip = document.getElementById('stats-exp-tooltip');
    let rows = [];

    function render() {
        const series = (column) => rows
            .map(r => ({
                year: Number(r.year),
                value: Number.parseFloat(r[column]),
                nDrivers: r.nDrivers,
                nRaces: r.nRaces,
            }))
            .filter(p => Number.isFinite(p.year) && Number.isFinite(p.value));
        const decimal = (v, axis) => v.toLocaleString('fr-FR', { maximumFractionDigits: axis ? 0 : 1 });
        renderSeasonChart(ageChart, ageTooltip, series('meanAge'), {
            label: 'âge moyen',
            format: (v, axis) => `${decimal(v, axis)} ans`,
        });
        renderSeasonChart(expChart, expTooltip, series('meanExperience'), {
            label: 'expérience moyenne',
            format: (v, axis) => `${decimal(v, axis)} GP`,
        });
    }

    fetchTextCached('data/stats/age_experience.csv')
        .then(text => {
            const [header, ...data] = parseCsv(text);
            rows = data.map(r => Object.fromEntries(header.map((h, i) => [h, r[i]])));
            render();
        })
        .catch(err => {
            console.error('Erreur chargement statistiques:', err);
            ageChart.textContent = 'Erreur de chargement.';
            expChart.textContent = 'Erreur de chargement.';
        });

    window.addEventListener('resize', debounce(() => { if (rows.length) render(); }, 150));
});

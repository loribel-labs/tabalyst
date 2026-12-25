// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Client-side passive filtering/sorting over pre-rendered data-* attributes and
   optional ECharts relationship overview for charts-relationships.html. */
(() => {
  'use strict';
  const NARROW = 600;
  const sections = Array.from(document.querySelectorAll('[data-rel-section]'));
  if (!sections.length) return;

  // The texts come from the page, in its language, with the %(name)s variables to fill; the
  // figures are written as the language of the page writes them (docs/dev/report/i18n.md 5).
  const T = window.TABALYST_CHART_TEXT;
  const locale = document.documentElement.lang === 'fr' ? 'fr-FR' : 'en-US';
  const fmt = (text, values) => text.replace(/%\((\w+)\)s/g, (_, name) => values[name]);
  const fixed = (n, places) => n.toLocaleString(locale, { minimumFractionDigits: places, maximumFractionDigits: places });

  const numOr = (val, fallback) => {
    if (val === '' || val === undefined || val === null) return fallback;
    const n = Number(val);
    return Number.isFinite(n) ? n : fallback;
  };

  const compareCards = (sortKey, a, b) => {
    const orderA = numOr(a.dataset.order, 0);
    const orderB = numOr(b.dataset.order, 0);
    if (sortKey === 'order') return orderA - orderB;
    if (sortKey === 'v_desc') {
      return numOr(b.dataset.v, -1) - numOr(a.dataset.v, -1) || orderA - orderB;
    }
    if (sortKey === 'lift_desc') {
      return numOr(b.dataset.lift, -999) - numOr(a.dataset.lift, -999) || orderA - orderB;
    }
    if (sortKey === 'purity_desc') {
      return numOr(b.dataset.purity, -1) - numOr(a.dataset.purity, -1) || orderA - orderB;
    }
    if (sortKey === 'exc_asc') {
      return numOr(a.dataset.exceptions, 0) - numOr(b.dataset.exceptions, 0) || orderA - orderB;
    }
    if (sortKey === 'exc_desc') {
      return numOr(b.dataset.exceptions, 0) - numOr(a.dataset.exceptions, 0) || orderA - orderB;
    }
    return orderA - orderB;
  };

  sections.forEach((section) => {
    const tools = section.querySelector('[data-rel-tools]');
    if (!tools) return;
    const cards = Array.from(section.querySelectorAll('[data-rel-card]'));
    const total = cards.length;
    const primaryGroup = section.querySelector('[data-rel-primary-group]');
    const primaryList = section.querySelector('[data-rel-primary-list]');
    const secondaryGroup = section.querySelector('[data-rel-secondary-group]');
    const secondaryList = section.querySelector('[data-rel-secondary-list]');
    const tierBtns = Array.from(tools.querySelectorAll('[data-rel-tier] button'));
    const kindSel = tools.querySelector('[data-rel-kind]');
    const featureSel = tools.querySelector('[data-rel-feature]');
    const searchInput = tools.querySelector('[data-rel-search]');
    const sortSel = tools.querySelector('[data-rel-sort]');
    const live = tools.querySelector('[data-rel-live]');
    const resetBtn = tools.querySelector('[data-rel-reset]');
    const emptyMsg = section.querySelector('[data-rel-empty]');
    const toggleSecBtn = section.querySelector('[data-rel-toggle-sec]');

    const state = {
      tier: 'all',
      kind: 'all',
      feature: 'all',
      search: '',
      sort: 'order',
    };

    const updateGroup = (group, list) => {
      if (!group || !list) return 0;
      const items = Array.from(list.querySelectorAll('[data-rel-card]'));
      items.sort((a, b) => compareCards(state.sort, a, b));
      items.forEach((card) => list.appendChild(card));
      let visible = 0;
      items.forEach((card) => {
        const matchTier = state.tier === 'all' || card.dataset.tier === state.tier;
        const matchKind = state.kind === 'all' || card.dataset.kind === state.kind;
        const matchFeat = state.feature === 'all' || card.dataset.feature === state.feature;
        const matchCols = !state.search || (card.dataset.cols || '').includes(state.search);
        const show = matchTier && matchKind && matchFeat && matchCols;
        card.hidden = !show;
        if (show) visible += 1;
      });
      const countEl = group.querySelector('[data-rel-group-count]');
      if (countEl) countEl.textContent = '(' + visible + ')';
      group.hidden = visible === 0;
      return visible;
    };

    const syncToggleSec = () => {
      if (!toggleSecBtn || !secondaryList) return;
      const visibleDetails = Array.from(
        secondaryList.querySelectorAll('[data-rel-card]:not([hidden]) .rel-sec-details')
      );
      toggleSecBtn.hidden = visibleDetails.length === 0;
      const anyClosed = visibleDetails.some((d) => !d.open);
      toggleSecBtn.setAttribute('aria-expanded', String(!anyClosed && visibleDetails.length > 0));
      toggleSecBtn.textContent = anyClosed ? T.expandMatrices : T.collapseMatrices;
    };

    const apply = () => {
      const pVis = updateGroup(primaryGroup, primaryList);
      const sVis = updateGroup(secondaryGroup, secondaryList);
      const vis = pVis + sVis;
      if (live) live.textContent = fmt(T.live, { visible: vis, total });
      if (emptyMsg) emptyMsg.hidden = vis !== 0;
      const dirty =
        state.tier !== 'all' ||
        state.kind !== 'all' ||
        state.feature !== 'all' ||
        state.search !== '' ||
        state.sort !== 'order';
      if (resetBtn) resetBtn.hidden = !dirty;
      syncToggleSec();
    };

    tierBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        state.tier = btn.dataset.mode || 'all';
        tierBtns.forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
        apply();
      });
    });
    if (kindSel) kindSel.addEventListener('change', (e) => { state.kind = e.target.value; apply(); });
    if (featureSel) featureSel.addEventListener('change', (e) => { state.feature = e.target.value; apply(); });
    if (searchInput) searchInput.addEventListener('input', (e) => { state.search = e.target.value.trim().toLowerCase(); apply(); });
    if (sortSel) sortSel.addEventListener('change', (e) => { state.sort = e.target.value; apply(); });
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        state.tier = 'all';
        state.kind = 'all';
        state.feature = 'all';
        state.search = '';
        state.sort = 'order';
        tierBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mode === 'all')));
        if (kindSel) kindSel.value = 'all';
        if (featureSel) featureSel.value = 'all';
        if (searchInput) searchInput.value = '';
        if (sortSel) sortSel.value = 'order';
        apply();
      });
    }
    if (toggleSecBtn && secondaryList) {
      toggleSecBtn.addEventListener('click', () => {
        const visibleDetails = Array.from(
          secondaryList.querySelectorAll('[data-rel-card]:not([hidden]) .rel-sec-details')
        );
        const openAll = visibleDetails.some((d) => !d.open);
        visibleDetails.forEach((d) => { d.open = openAll; });
        syncToggleSec();
      });
      secondaryList.addEventListener('toggle', syncToggleSec, true);
    }

    apply();
  });

  // Without ECharts (offline, blocked CDN, failed SRI), the fallback notice remains
  // and every pre-rendered card, matrix, and table stays usable.
  if (!window.echarts) return;

  const root = document.documentElement;
  const css = (name) => getComputedStyle(root).getPropertyValue(name).trim();
  const palette = () => ({
    primary: css('--d2') || '#4f8ff7',
    accent: css('--orange') || '#f98510',
    corr: css('--d3') || '#22b8cf',
    muted: css('--text-3') || '#778',
    text: css('--text') || '#eef',
    text2: css('--text-2') || '#bbc',
    line: css('--line-strong') || '#445',
    panel: css('--s1') || '#111',
    nodeBg: css('--s2') || '#191d2b',
    font: css('--f-body') || 'sans-serif',
    mono: css('--f-mono') || 'monospace',
  });

  const buildGraphOption = (data, width, c) => {
    const nodes = data.nodes || [];
    const n = nodes.length;
    const radius = Math.max(90, Math.min(200, Math.round(width * 0.24)));
    const cx = Math.round(width / 2);
    const cy = radius + 68;
    const height = cy + radius + 72;

    const graphNodes = nodes.map((node, i) => {
      const angle = (2 * Math.PI * i) / Math.max(n, 1) - Math.PI / 2;
      return {
        id: node.id,
        name: node.name,
        x: cx + radius * Math.cos(angle),
        y: cy + radius * Math.sin(angle),
        symbolSize: Math.min(34, 14 + (node.degree || 0) * 3),
        itemStyle: {
          color: node.eq ? c.accent : c.nodeBg,
          borderColor: node.eq ? c.accent : c.primary,
          borderWidth: 2,
        },
        label: {
          show: true,
          position: Math.cos(angle) >= 0 ? 'right' : 'left',
          color: c.text,
          fontFamily: c.mono,
          fontSize: 11,
        },
        value: node.degree || 0,
      };
    });

    const graphLinks = [];
    (data.categorical || []).forEach((edge) => {
      const isPrimary = edge.tier === 'primary';
      const vScore = typeof edge.v === 'number' ? edge.v : 0.2;
      graphLinks.push({
        source: edge.source,
        target: edge.target,
        lineStyle: {
          color: edge.kind === 'equivalence' ? c.accent : (isPrimary ? c.primary : c.muted),
          width: isPrimary ? Math.max(1.5, vScore * 5) : 1,
          type: isPrimary ? 'solid' : 'dashed',
          opacity: isPrimary ? 0.85 : 0.45,
          curveness: 0.14,
        },
        tooltip: {
          formatter: () =>
            edge.sourceName + ' → ' + edge.targetName +
            '<br>' + fmt(T.edge, { kind: edge.kindLabel, feature: edge.featureLabel, tier: T.tiers[edge.tier] || edge.tier }) +
            (typeof edge.v === 'number' ? '<br>' + fmt(T.cramersV, { value: fixed(edge.v, 2) }) : ''),
        },
      });
    });
    (data.correlations || []).forEach((edge) => {
      const isPrimary = edge.tier === 'primary';
      const absR = typeof edge.r === 'number' ? Math.abs(edge.r) : 0.1;
      graphLinks.push({
        source: edge.source,
        target: edge.target,
        lineStyle: {
          color: c.corr,
          width: isPrimary ? Math.max(1.5, absR * 5) : 1,
          type: isPrimary ? 'solid' : 'dotted',
          opacity: isPrimary ? 0.85 : 0.45,
          curveness: -0.14,
        },
        tooltip: {
          formatter: () =>
            edge.sourceName + ' ↔ ' + edge.targetName +
            '<br>' + fmt(T.pearson, { value: typeof edge.r === 'number' ? fixed(edge.r, 3) : '–', tier: T.tiers[edge.tier] || edge.tier }),
        },
      });
    });

    return {
      height,
      option: {
        animation: false,
        textStyle: { fontFamily: c.font },
        tooltip: {
          trigger: 'item',
          confine: true,
          backgroundColor: c.panel,
          borderColor: c.line,
          textStyle: { color: c.text2 },
        },
        series: [{
          type: 'graph',
          layout: 'none',
          roam: false,
          edgeSymbol: ['none', 'arrow'],
          edgeSymbolSize: [4, 8],
          data: graphNodes,
          links: graphLinks,
          emphasis: { focus: 'adjacency' },
        }],
      },
    };
  };

  const buildNarrowOption = (data, c) => {
    const items = [];
    (data.categorical || []).forEach((edge) => {
      if (typeof edge.v === 'number') {
        items.push({
          label: edge.sourceName + ' → ' + edge.targetName,
          value: edge.v,
          color: edge.tier === 'primary' ? c.primary : c.muted,
        });
      }
    });
    (data.correlations || []).forEach((edge) => {
      if (typeof edge.r === 'number') {
        items.push({
          label: edge.sourceName + ' ↔ ' + edge.targetName,
          value: Math.abs(edge.r),
          color: c.corr,
        });
      }
    });
    const top = items.slice(0, 12);
    return {
      height: Math.max(160, top.length * 28 + 44),
      option: {
        animation: false,
        textStyle: { fontFamily: c.font },
        tooltip: { trigger: 'item', confine: true, backgroundColor: c.panel, borderColor: c.line, textStyle: { color: c.text2 } },
        grid: { left: 8, right: 44, top: 8, bottom: 24, containLabel: true },
        xAxis: { type: 'value', max: 1, splitNumber: 2, axisLabel: { color: c.muted, fontFamily: c.mono, fontSize: 10 }, splitLine: { lineStyle: { color: c.line } } },
        yAxis: { type: 'category', inverse: true, data: top.map((i) => i.label), axisLabel: { color: c.text, fontFamily: c.mono, fontSize: 10, width: 140, overflow: 'truncate' }, axisTick: { show: false } },
        series: [{
          type: 'bar',
          data: top.map((i) => ({ value: Number(i.value.toFixed(3)), itemStyle: { color: i.color } })),
          label: { show: true, position: 'right', color: c.text, fontFamily: c.mono, fontSize: 10, formatter: (e) => e.value.toLocaleString(locale, { maximumFractionDigits: 3 }) },
        }],
      },
    };
  };

  const charts = sections.map((section) => {
    const el = section.querySelector('[data-rel-chart]');
    const source = section.querySelector('[data-rel-chart-data]');
    if (!el || !source) return null;
    const data = JSON.parse(source.textContent);
    const msg = section.querySelector('[data-msg]');
    if (msg) msg.hidden = true;
    let chart = null;
    const draw = (fresh) => {
      const width = el.clientWidth || 640;
      const c = palette();
      const built = width < NARROW ? buildNarrowOption(data, c) : buildGraphOption(data, width, c);
      el.style.height = built.height + 'px';
      if (fresh || !chart) {
        if (chart) chart.dispose();
        chart = window.echarts.init(el, null, { renderer: 'svg' });
      } else {
        chart.resize();
      }
      chart.setOption(built.option, true);
    };
    draw(true);
    if (window.ResizeObserver) {
      let last = el.clientWidth;
      new ResizeObserver(() => {
        const width = el.clientWidth;
        if (width === last) return;
        last = width;
        draw(false);
      }).observe(el);
    }
    return { redraw: () => draw(true) };
  }).filter(Boolean);

  new MutationObserver(() => charts.forEach((chart) => chart.redraw())).observe(root, {
    attributes: true,
    attributeFilter: ['data-theme'],
  });
})();

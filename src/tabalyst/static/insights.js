// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Draws the charts of an Insights column page with ECharts, from the JSON the page
   inlines (docs/dev/insights/design.md 4.4 to 4.6). It computes nothing the tables do not
   hold: it groups classes, sorts and draws. */
(() => {
  'use strict';
  // A column can be numeric and a category at once: each block of the page brings its data
  // and this script, and reads and draws only inside its own block.
  const here = document.currentScript;
  const scope = (here && here.closest('[data-ins-scope]')) || document;
  const source = scope.querySelector('[data-ins-data]');
  if (!source) return;
  // Without the library (offline, a blocked CDN, a failed hash) the messages stay and
  // the tables carry the figures.
  if (!window.echarts) return;
  const D = JSON.parse(source.textContent);
  const root = document.documentElement;
  const css = (name) => getComputedStyle(root).getPropertyValue(name).trim();
  // The texts come from the page, in its language, with the %(name)s variables to fill; the
  // figures are written as the language of the page writes them (docs/dev/report/i18n.md 5).
  const T = window.TABALYST_INSIGHTS_TEXT;
  const fr = root.lang === 'fr';
  const locale = fr ? 'fr-FR' : 'en-US';
  const sfx = fr ? '\u00a0%' : '%';
  const fill = (text, values) => text.replace(/%\((\w+)\)s/g, (_, name) => values[name]);
  const fmt = (n, d = 0) => (n == null ? '-' : Number(n).toLocaleString(locale, { minimumFractionDigits: d, maximumFractionDigits: d }));
  // A figure the page rounded already: no digit is added to it.
  const plain = (n) => Number(n).toLocaleString(locale, { maximumFractionDigits: 4 });
  const pc = (n) => plain(n) + sfx;
  const pct = (part, whole) => (whole ? fmt(100 * part / whole, 1) + sfx : '0' + sfx);
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  const compact = (v) => {
    const a = Math.abs(v);
    if (a >= 1e12) return fmt(v / 1e12, 1) + T.units.T;
    if (a >= 1e9) return fmt(v / 1e9, 1) + T.units.B;
    if (a >= 1e6) return fmt(v / 1e6, 1) + T.units.M;
    if (a >= 1e3) return fmt(v / 1e3, a >= 1e4 ? 0 : 1) + T.units.k;
    return fmt(v, a < 10 && !Number.isInteger(v) ? 1 : 0);
  };

  const palette = () => ({
    a: css('--tb-viz-family-numeric') || '#4c9ad6',
    b: css('--orange') || '#f98510',
    c: css('--tb-viz-family-temporal') || '#45b5a8',
    d: css('--tb-viz-family-text') || '#a58cdb',
    e: css('--tb-viz-family-categorical') || '#cbb073',
    f: css('--tb-viz-family-contact') || '#ca99c0',
    g: css('--tb-viz-family-geographic') || '#7fb069',
    h: css('--tb-viz-family-identifier') || '#e07a5f',
    i: css('--tb-viz-family-web-network') || '#5fb3d9',
    j: css('--tb-viz-warning') || '#e6c35c',
    // Ten more, apart from the first ten and from the gray of `other`.
    more: ['#8dd3c7', '#fb8072', '#80b1d3', '#fdb462', '#b3de69', '#fccde5', '#bc80bd', '#ccebc5', '#ffed6f', '#9edae5'],
    text: css('--text') || '#ddd',
    text2: css('--text-2') || '#bbb',
    faint: css('--text-3') || '#999',
    line: css('--line') || '#333',
    strong: css('--line-strong') || '#555',
    panel: css('--s1') || '#111',
    font: css('--f-body') || 'sans-serif',
    mono: css('--f-mono') || 'monospace',
  });
  const base = (c) => ({
    animation: false,
    textStyle: { fontFamily: c.font },
    tooltip: { confine: true, backgroundColor: c.panel, borderColor: c.line, textStyle: { color: c.text, fontSize: 12 } },
  });
  const axisText = (c) => ({ color: c.faint, fontFamily: c.mono, fontSize: 10 });
  // A slider under the axis that selects a range of it, with the wheel and a drag inside.
  const zoom = () => [{ type: 'inside' }, { type: 'slider', bottom: 10, height: 18 }];
  // The names under the bars by category: all of them or none. A name cannot be guessed
  // from its neighbours as a date can, so a label skipped to avoid an overlap would leave
  // bars unnamed among named ones. They show when every bar in view has room for its
  // name, level or at an angle, and the slider narrows the view until it does; the
  // tooltip names a bar either way.
  const BAR_GRID = { left: 72, right: 20 };
  const LABEL_MAX = 120; // A longer name is cut with an ellipsis; the tooltip has it whole.
  const ANGLE = 35;
  // At an angle, neighbouring names are slot * sin(angle) apart: 10px text needs 12.
  const ANGLED_SLOT = 12 / Math.sin(ANGLE * Math.PI / 180);
  const labelPlan = (el, labels, c) => {
    const slot = (el.clientWidth - BAR_GRID.left - BAR_GRID.right) / Math.max(1, labels.length);
    let widest = LABEL_MAX;
    if (ruler) {
      ruler.font = '10px ' + c.mono;
      widest = Math.min(LABEL_MAX, Math.max(0, ...labels.map((l) => ruler.measureText(String(l)).width)));
    }
    if (slot >= widest + 8) return { show: true, rotate: 0, depth: 20 };
    if (slot >= ANGLED_SLOT) return { show: true, rotate: ANGLE, depth: Math.ceil(widest * Math.sin(ANGLE * Math.PI / 180)) + 16 };
    return { show: false, rotate: 0, depth: 20 };
  };
  // The bars in view, as indexes: the whole axis, or the range of its slider.
  const inView = (chart, count) => {
    const z = chart ? (chart.getOption().dataZoom || [])[0] : null;
    if (!z) return [0, count - 1];
    const from = z.startValue != null ? z.startValue : Math.floor((z.start || 0) / 100 * (count - 1));
    const to = z.endValue != null ? z.endValue : Math.ceil((z.end == null ? 100 : z.end) / 100 * (count - 1));
    return [Math.max(0, Math.round(from)), Math.min(count - 1, Math.round(to))];
  };
  // The axis and the bottom of the grid for a plan: the slider takes 36 pixels.
  const labelOption = (plan, zoomed, c) => ({
    grid: { bottom: plan.depth + (zoomed ? 40 : 8) },
    xAxis: {
      name: plan.show || !zoomed ? '' : T.narrow,
      nameLocation: 'middle', nameGap: 6, nameTextStyle: { color: c.faint, fontSize: 10 },
      axisLabel: { ...axisText(c), show: plan.show, rotate: plan.rotate, interval: 0, hideOverlap: false, width: LABEL_MAX, overflow: 'truncate' },
    },
  });
  // Categories drawn in a color of their own (insights.charts.max_colored_categories):
  // all of them up to this count, on the bars and the distribution alike; beyond, the
  // bars are one color and the distribution draws the largest ones.
  const COLORED = Number(scope.dataset && scope.dataset.colored) || 20;
  // Whether a legend of these names fits on one line of the chart: beyond, the names
  // are read on hover.
  const ruler = document.createElement('canvas').getContext('2d');
  const legendFits = (el, names, c) => {
    if (!ruler) return true;
    ruler.font = '12px ' + c.font;
    const width = names.reduce((sum, name) => sum + ruler.measureText(String(name)).width + 35, 0);
    return width <= el.clientWidth - 24;
  };
  // A logarithmic axis cannot place 0 or a negative figure: that bar is left out of the
  // chart, never of the tooltip or the table.
  const onScale = (log, values) => (log ? values.map((v) => (v > 0 ? v : null)) : values);
  // On a log axis the bars start at the power of ten below the smallest one, not at 1.
  const valueAxis = (c, log) => ({ type: log ? 'log' : 'value', min: log ? (v) => 10 ** Math.floor(Math.log10(v.min)) : undefined, axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } });
  const pressToggle = (selector, state, key, redraw) => {
    const b = scope.querySelector(selector);
    if (b) b.addEventListener('click', () => { state[key] = !state[key]; b.setAttribute('aria-pressed', String(state[key])); redraw(); });
  };

  const entries = [];
  const mount = (selector, build) => {
    const el = scope.querySelector(selector);
    if (!el) return null;
    const section = el.closest('section') || el.parentElement;
    section.querySelectorAll('[data-msg]').forEach((m) => { m.hidden = true; });
    section.querySelectorAll('[data-hist-tools],[data-cat-tools],[data-time-tools],[data-gtime-tools],[data-delta-tools],[data-len-tools],[data-pat-tools],[data-tcomp-tools],[data-xtab-tools]').forEach((t) => { t.hidden = false; });
    const entry = { el, build, chart: window.echarts.init(el, null, { renderer: 'svg' }) };
    entry.draw = () => {
      const option = entry.build(palette());
      if (option) entry.chart.setOption(option, true);
      else entry.chart.clear();
    };
    entry.draw();
    entries.push(entry);
    return entry;
  };

  // Adjacent classes merged so that about ``target`` remain (0 keeps them as counted).
  const group = (bins, target) => {
    if (!target || bins.length <= target) return bins;
    const k = Math.ceil(bins.length / target);
    const out = [];
    for (let i = 0; i < bins.length; i += k) {
      const part = bins.slice(i, i + k);
      out.push([part[0][0], part[part.length - 1][1], part.reduce((s, b) => s + b[2], 0)]);
    }
    return out;
  };

  // --- Histograms -----------------------------------------------------------------------
  // The page names the first view; the keys of the JSON come sorted, not in that order.
  const firstView = scope.querySelector('[data-hist]');
  const hist = { mode: firstView ? firstView.dataset.hist : '', bins: 0, cumul: true, marks: true, ylog: false };
  const histOption = (c) => {
    const bins = group(D.histograms[hist.mode].bins, hist.bins);
    const total = bins.reduce((s, b) => s + b[2], 0);
    let run = 0;
    const rows = bins.map((b) => { run += b[2]; return [b[0], b[1], b[2], +(100 * run / total).toFixed(2)]; });
    const logX = hist.mode === 'log';
    const color = hist.mode === 'linear' ? c.a : hist.mode === 'log' ? c.c : c.d;
    const series = [{
      name: T.values, type: 'custom', data: rows, encode: { x: [0, 1], y: 2 }, itemStyle: { color },
      renderItem: (params, api) => {
        const floor = hist.ylog ? 0.8 : 0;
        const a = api.coord([api.value(0), Math.max(api.value(2), floor)]);
        const b = api.coord([api.value(1), floor]);
        const gap = b[0] - a[0] > 5 ? 1 : 0;
        return { type: 'rect', shape: { x: a[0] + gap, y: a[1], width: Math.max(1, b[0] - a[0] - 2 * gap), height: Math.max(0, b[1] - a[1]) }, style: { fill: api.visual('color'), opacity: 0.9 } };
      },
    }];
    if (hist.cumul) {
      series.push({ name: T.cumulative, type: 'line', yAxisIndex: 1, symbol: 'none', smooth: true, lineStyle: { color: c.b, width: 2 }, itemStyle: { color: c.b }, data: rows.map((r) => [(r[0] + r[1]) / 2, r[3]]) });
    }
    const m = D.marks;
    if (hist.marks) {
      const lines = [];
      const line = (x, name, color, type, position) => { if (x != null) lines.push({ xAxis: x, lineStyle: { color, width: 1.5, type }, label: { formatter: name + ' ' + compact(x), color, fontSize: 10, position } }); };
      line(m.median, T.median, c.c, 'solid', 'insideEndTop');
      line(m.mean, T.mean, c.b, 'dashed', 'insideMiddleTop');
      const mild = (m.fences || []).find((f) => f.factor === 1.5);
      if (mild) line(mild.high, T.iqr, c.e, 'dotted', 'insideEndBottom');
      series.push({
        name: 'Marks', type: 'line', data: [], silent: true,
        markArea: m.q1 != null && m.q3 != null ? { silent: true, itemStyle: { color: c.text, opacity: 0.06 }, data: [[{ xAxis: m.q1 }, { xAxis: m.q3 }]] } : undefined,
        markLine: { silent: true, symbol: 'none', data: lines },
      });
    }
    const lo = m.min != null ? m.min : bins[0][0];
    const hi = m.max != null ? m.max : bins[bins.length - 1][1];
    return {
      ...base(c),
      grid: { left: 64, right: hist.cumul ? 54 : 24, top: 40, bottom: 72 },
      tooltip: { ...base(c).tooltip, trigger: 'item', formatter: (p) => {
        if (p.seriesType !== 'custom') return '';
        const [from, to, count, cum] = p.value;
        return '[' + fmt(from, 2) + ', ' + fmt(to, 2) + ')<br>' + fill(T.histTip, { count: fmt(count), share: pct(count, total), cumulative: fmt(cum, 2) + sfx });
      } },
      legend: { top: 4, textStyle: { color: c.text2 }, data: series.filter((s) => s.name !== 'Marks').map((s) => s.name) },
      dataZoom: zoom(),
      xAxis: { type: logX ? 'log' : 'value', min: lo, max: hi, axisLabel: { ...axisText(c), formatter: compact, hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } }, splitLine: { show: logX, lineStyle: { color: c.line } } },
      yAxis: [
        { type: hist.ylog ? 'log' : 'value', min: hist.ylog ? 1 : 0, name: T.values, nameTextStyle: { color: c.faint }, axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
        { type: 'value', min: 0, max: 100, show: hist.cumul, axisLabel: { ...axisText(c), formatter: '{value}' + sfx }, splitLine: { show: false } },
      ],
      series,
    };
  };
  const histEntry = D.histograms ? mount('[data-chart="hist"]', histOption) : null;
  if (histEntry) {
    const note = scope.querySelector('[data-hist-note]');
    scope.querySelectorAll('[data-hist]').forEach((b) => b.addEventListener('click', () => {
      hist.mode = b.dataset.hist;
      if (note && b.dataset.note) note.textContent = b.dataset.note;
      scope.querySelectorAll('[data-hist]').forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
      histEntry.draw();
    }));
    const toggle = (sel, key) => {
      const b = scope.querySelector(sel);
      if (b) b.addEventListener('click', () => { hist[key] = !hist[key]; b.setAttribute('aria-pressed', String(hist[key])); histEntry.draw(); });
    };
    toggle('[data-hist-cumul]', 'cumul');
    toggle('[data-hist-marks]', 'marks');
    toggle('[data-hist-ylog]', 'ylog');
    const sel = scope.querySelector('[data-hist-bins]');
    if (sel) sel.addEventListener('change', (e) => { hist.bins = Number(e.target.value); histEntry.draw(); });
  }

  // --- By category ----------------------------------------------------------------------
  // ``hidden`` holds the categories whose curve the reader has hidden, by label.
  const cat = { idx: 0, metric: 'mean', ylog: false, sort: false, hidden: new Set() };
  const dim = () => D.dimensions[cat.idx];
  // The bars in the order of their names or values (as the page lists them), or by the
  // measure, the largest first: the mean for `Mean and median`. `other` stays last, and
  // a group without the figure goes after those that have it.
  const barGroups = () => {
    const groups = dim().groups;
    if (!cat.sort) return groups;
    const key = cat.metric === 'sum' ? 'sum' : cat.metric === 'count' ? 'count' : 'mean';
    const rank = (g) => (g.kind === 'value' && g[key] != null ? 0 : g.kind === 'value' ? 1 : 2);
    return groups.slice().sort((x, y) => rank(x) - rank(y) || (y[key] || 0) - (x[key] || 0));
  };
  // The number and the category of the chosen dimension: a numeric page crosses its own
  // numbers with a category, a category page its own values with a numeric column.
  const sides = (d) => (D.histograms ? { num: D.name, of: d.display } : { num: d.display, of: D.name });
  const HEADINGS = {
    mean: (num, of) => fill(T.headingMean, { num, of }),
    sum: (num, of) => fill(T.headingSum, { num, of }),
    count: (num, of) => fill(T.headingCount, { num, of }),
  };
  const say = (selector, text) => { const el = scope.querySelector(selector); if (el) el.textContent = text; };
  // Normalized Gini concentration (0 to 1) plus top share and 80/20 count across named groups.
  const concentration = (groups, key) => {
    const vals = groups.filter((g) => g.kind === 'value' && g[key] != null && Number.isFinite(g[key]));
    const k = vals.length;
    if (k < 2) return { gini: null, negative: false, k, top: null, pareto: null, total: 0 };
    if (vals.some((g) => g[key] < 0)) {
      const total = vals.reduce((s, g) => s + g[key], 0);
      const top = vals.slice().sort((a, b) => b[key] - a[key])[0];
      return { gini: null, negative: true, k, top, pareto: null, total };
    }
    const sorted = vals.slice().sort((a, b) => a[key] - b[key]);
    const total = sorted.reduce((s, g) => s + g[key], 0);
    if (total <= 0) return { gini: null, negative: false, k, top: null, pareto: null, total };
    let weighted = 0;
    for (let i = 0; i < k; i += 1) weighted += (2 * (i + 1) - k - 1) * sorted[i][key];
    const raw = weighted / (k * total);
    const gini = Math.min(1, Math.max(0, (raw * k) / (k - 1)));
    const top = sorted[k - 1];
    let acc = 0;
    let pareto = 0;
    for (let i = k - 1; i >= 0; i -= 1) {
      acc += sorted[i][key];
      pareto += 1;
      if (acc >= 0.8 * total) break;
    }
    return { gini, negative: false, k, top, pareto, total };
  };
  const updateCatStat = () => {
    const d = dim();
    const metric = cat.metric;
    const statEl = scope.querySelector('[data-cat-stat]');
    const extraEl = scope.querySelector('[data-cat-extra]');
    const infoBtn = scope.querySelector('[data-cat-info]');
    const noteEl = scope.querySelector('[data-cat-note]');
    if (!statEl) return;
    let tip = '';
    if (metric === 'mean') {
      const eta = d.eta == null ? '-' : fmt(d.eta * 100, 1) + sfx;
      const eps = d.epsilon == null ? '-' : fmt(d.epsilon * 100, 1) + sfx;
      statEl.textContent = T.variance + ' ';
      const b = document.createElement('b');
      b.textContent = eta;
      statEl.appendChild(b);
      if (extraEl) { extraEl.hidden = true; extraEl.textContent = ''; }
      tip = fill(T.varianceTip, { epsilon: eps });
    } else {
      const key = metric === 'sum' ? 'sum' : 'count';
      const stats = concentration(d.groups, key);
      statEl.textContent = T.gini + ' ';
      const b = document.createElement('b');
      b.textContent = stats.gini == null ? (stats.negative ? T.na : '-') : fmt(stats.gini * 100, 1) + sfx;
      statEl.appendChild(b);
      if (extraEl) {
        extraEl.textContent = '';
        if (stats.negative) {
          extraEl.textContent = T.negativeTotals;
          extraEl.hidden = false;
        } else if (stats.top && stats.total > 0) {
          extraEl.appendChild(document.createTextNode(T.topOne + ' '));
          const code = document.createElement('code');
          code.textContent = stats.top.label;
          extraEl.appendChild(code);
          extraEl.appendChild(document.createTextNode(fill(T.pareto, { share: pct(stats.top[key], stats.total), eighty: fmt(80) + sfx, count: fmt(stats.pareto), total: fmt(stats.k) })));
          extraEl.hidden = false;
        } else {
          extraEl.hidden = true;
        }
      }
      const label = metric === 'sum' ? T.total : T.count;
      tip = fill(T.giniTip, { count: fmt(stats.k), label, zero: fmt(0) + sfx, hundred: fmt(100) + sfx });
    }
    if (infoBtn) infoBtn.title = tip;
    if (noteEl) noteEl.textContent = tip;
  };
  // The colors of a dimension: its values by count, the largest first, each with its own.
  const shades = (c) => [c.a, c.b, c.c, c.d, c.e, c.f, c.g, c.h, c.i, c.j, ...c.more];
  const ranking = (d, c) => {
    const values = d.groups.filter((g) => g.kind === 'value');
    const ranked = values.slice().sort((x, y) => y.count - x.count).slice(0, COLORED);
    const colors = shades(c);
    const colorOf = new Map(ranked.map((g, i) => [g.label, colors[i % colors.length]]));
    return { ranked, colorOf, colored: values.length <= COLORED };
  };
  const catBar = (c) => {
    const d = dim();
    const groups = barGroups();
    const metric = cat.metric;
    const volume = metric === 'sum' || metric === 'count';
    const names = { sum: T.total, count: T.numbers };
    // Every category has its bar; the slider comes when their names do not all fit.
    const labels = groups.map((g) => g.label);
    const plan = labelPlan(bar ? bar.el : scope.querySelector('[data-chart="cat-bar"]'), labels, c);
    const zoomed = !plan.show;
    if (bar) { bar.zoomed = zoomed; bar.plan = plan; }
    const fit = labelOption(plan, zoomed, c);
    // Few categories: each bar takes the color of its curve in the distribution, the
    // median a lighter one; the legend of the series is then in gray.
    const { colorOf, colored } = ranking(d, c);
    const paint = (values, opacity) => values.map((v, i) => (colored
      // The bars of a hidden curve fade, so that the reader sees what is left out.
      ? { value: v, itemStyle: { color: colorOf.get(groups[i].label) || c.faint, opacity: cat.hidden.has(groups[i].label) ? 0.25 : opacity } }
      : v));
    const tone = (color) => (colored ? c.text2 : color);
    const { num, of } = sides(d);
    say('[data-cat-bar-title]', HEADINGS[metric](num, of));
    updateCatStat();
    return {
      ...base(c),
      grid: { ...BAR_GRID, top: 40, bottom: fit.grid.bottom },
      tooltip: { ...base(c).tooltip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (items) => {
        const g = groups[items[0].dataIndex];
        return '<b>' + esc(g.label) + '</b><br>' + fill(T.categoryTip, { count: fmt(g.count), share: pct(g.count, d.counted), total: fmt(g.sum, 2), mean: fmt(g.mean, 2), median: fmt(g.median, 2), min: fmt(g.min, 2), max: fmt(g.max, 2) });
      } },
      legend: { top: 4, textStyle: { color: c.text2 } },
      dataZoom: zoomed ? zoom() : [],
      xAxis: { type: 'category', data: labels, ...fit.xAxis, axisLine: { lineStyle: { color: c.strong } } },
      yAxis: valueAxis(c, cat.ylog),
      series: volume
        ? [{ name: names[metric], type: 'bar', data: paint(onScale(cat.ylog, groups.map((g) => (metric === 'sum' ? g.sum : g.count))), 1), itemStyle: { color: tone(c.a), borderRadius: [3, 3, 0, 0] } }]
        : [
          { name: T.mean, type: 'bar', data: paint(onScale(cat.ylog, groups.map((g) => g.mean)), 1), itemStyle: { color: tone(c.a), borderRadius: [3, 3, 0, 0] } },
          { name: T.medianEst, type: 'bar', data: paint(onScale(cat.ylog, groups.map((g) => g.median)), 0.5), itemStyle: { color: tone(c.c), opacity: colored ? 0.5 : 1, borderRadius: [3, 3, 0, 0] } },
        ],
    };
  };
  const catDist = (c) => {
    const d = dim();
    // The groups come in the order of their labels: the largest are found by count.
    const { ranked: top, colorOf } = ranking(d, c);
    const fits = legendFits(dist ? dist.el : scope.querySelector('[data-chart="cat-dist"]') || scope, top.map((g) => g.label), c);
    if (dist) dist.fits = fits;
    if (legendBox) legendBox.fill(top, colorOf, fits);
    // A number of few values is drawn value by value: the bins that hold none are left out.
    const byValue = Array.isArray(d.values);
    let shown;
    if (byValue) {
      shown = d.values.map((v, i) => (v == null ? -1 : i)).filter((i) => i >= 0);
    } else {
      let last = 0;
      top.forEach((g) => g.counts.forEach((n, i) => { if (n > 0 && i > last) last = i; }));
      shown = [];
      for (let i = 0; i < Math.min(d.edges.length - 1, last + 2); i += 1) shown.push(i);
    }
    const labels = shown.map((i) => (byValue ? d.values[i] : fill(T.range, { low: compact(d.edges[i]), high: compact(d.edges[i + 1]) })));
    // The measure of the bars, read per class: the share of the category (to compare
    // shapes), the count, or the total, exact for a value, estimated from the middle of a
    // class of several values.
    const metric = cat.metric;
    const middle = (k) => {
      const value = byValue ? Number(d.values[k]) : NaN;
      return Number.isFinite(value) ? value : (d.edges[k] + d.edges[k + 1]) / 2;
    };
    const exact = byValue && shown.every((k) => Number.isFinite(Number(d.values[k])));
    const figure = (g, k) => {
      if (metric === 'count') return g.counts[k];
      if (metric === 'sum') return g.counts[k] * middle(k);
      return +(100 * g.counts[k] / g.count).toFixed(2);
    };
    const share = metric !== 'count' && metric !== 'sum';
    const unit = share ? fill(T.unitShare, { percent: '%' }) : metric === 'count' ? T.unitCount : exact ? T.unitTotal : T.unitTotalEst;
    const { num, of } = sides(d);
    say('[data-cat-dist-title]', ranking(d, c).colored
      ? fill(T.distributionAll, { num, of, unit })
      : fill(T.distributionTop, { num, of, count: fmt(top.length), unit }));
    return {
      ...base(c),
      grid: { left: 60, right: 16, top: fits ? 40 : 16, bottom: 92 },
      tooltip: { ...base(c).tooltip, trigger: 'axis', valueFormatter: (v) => (v == null ? '-' : share ? fmt(v, 2) + sfx : fmt(v, metric === 'sum' ? 2 : 0)) },
      // On one line when it fits; otherwise the names are read on hover, in the tooltip.
      // On one line when it fits; otherwise in the box the Legend button opens.
      legend: { show: fits, top: 4, textStyle: { color: c.text2 }, selected: Object.fromEntries(top.map((g) => [g.label, !cat.hidden.has(g.label)])) },
      // The classes span the whole range of the column: the slider narrows it to the bulk.
      dataZoom: zoom(),
      xAxis: { type: 'category', data: labels, axisLabel: { ...axisText(c), rotate: 25, hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
      yAxis: { ...valueAxis(c, cat.ylog), axisLabel: { ...axisText(c), formatter: share ? (v) => compact(v) + sfx : compact } },
      series: top.map((g) => ({ name: g.label, type: 'line', smooth: !byValue && !cat.ylog, symbol: byValue ? 'circle' : 'none', symbolSize: 5, emphasis: { focus: 'series' }, lineStyle: { width: 2, color: colorOf.get(g.label) }, itemStyle: { color: colorOf.get(g.label) }, data: onScale(cat.ylog, shown.map((k) => figure(g, k))) })),
    };
  };
  let dist = null;
  let bar = null;
  // A curve stands out while a bar or a legend entry of its category is hovered.
  const spotlight = (label) => {
    if (!dist) return;
    dist.chart.dispatchAction({ type: 'downplay' });
    if (label != null && !cat.hidden.has(label)) dist.chart.dispatchAction({ type: 'highlight', seriesName: label });
  };
  // Drawn again with the range of the slider kept, so that hiding a curve keeps the zoom.
  const redraw = (entry) => {
    if (!entry) return;
    const kept = (entry.chart.getOption().dataZoom || [])[0];
    entry.draw();
    if (kept && (kept.start !== 0 || kept.end !== 100)) entry.chart.dispatchAction({ type: 'dataZoom', start: kept.start, end: kept.end });
  };
  const drawn = () => new Set(ranking(dim(), palette()).ranked.map((g) => g.label));
  // A click on a bar or a legend entry hides or shows the curve of its category.
  const toggle = (label) => {
    if (!drawn().has(label)) return;
    if (cat.hidden.has(label)) cat.hidden.delete(label); else cat.hidden.add(label);
    redraw(bar);
    redraw(dist);
  };
  // The legend of many categories: a box the Legend button opens, which the reader can
  // move by its handle. Shared by category distribution and grouped temporal series.
  let legendBox = null;
  const createLegendBox = (el, handlers) => {
    const figure = el.closest('figure') || el.parentElement;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn ins-legend-btn';
    button.textContent = T.legend;
    button.setAttribute('aria-expanded', 'false');
    const box = document.createElement('div');
    box.className = 'ins-legend';
    box.hidden = true;
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-label', T.legendCurves);
    box.innerHTML = '<div class="fm-handle" data-legend-handle>' + esc(T.legend) + '<button type="button" class="ins-legend-x" aria-label="' + esc(T.closeLegend) + '">×</button></div><ul></ul><p class="ins-legend-hint">' + esc(T.legendHint) + '</p>';
    figure.append(button, box);
    const list = box.querySelector('ul');
    const place = () => { button.style.top = (el.offsetTop + 4) + 'px'; };
    const open = (shown) => {
      box.hidden = !shown;
      button.setAttribute('aria-expanded', String(shown));
      if (shown && !box.style.left) {
        box.style.top = (el.offsetTop + 40) + 'px';
        box.style.left = Math.max(0, figure.clientWidth - box.offsetWidth - 8) + 'px';
      }
    };
    button.addEventListener('click', () => open(box.hidden));
    box.querySelector('.ins-legend-x').addEventListener('click', () => { open(false); button.focus(); });
    box.addEventListener('keydown', (e) => { if (e.key === 'Escape') { open(false); button.focus(); } });
    const handle = box.querySelector('[data-legend-handle]');
    handle.addEventListener('pointerdown', (e) => {
      if (e.target.closest('button')) return;
      const startX = e.clientX - box.offsetLeft;
      const startY = e.clientY - box.offsetTop;
      handle.setPointerCapture(e.pointerId);
      const move = (ev) => {
        const x = Math.min(Math.max(0, ev.clientX - startX), figure.clientWidth - box.offsetWidth);
        const y = Math.min(Math.max(0, ev.clientY - startY), figure.clientHeight - 30);
        box.style.left = x + 'px';
        box.style.top = y + 'px';
      };
      const stop = () => { handle.removeEventListener('pointermove', move); handle.removeEventListener('pointerup', stop); };
      handle.addEventListener('pointermove', move);
      handle.addEventListener('pointerup', stop);
    });
    return {
      fill: (top, colorOf, fits) => {
        button.hidden = fits;
        if (fits) open(false);
        place();
        list.innerHTML = '';
        top.forEach((g) => {
          const item = document.createElement('li');
          const b = document.createElement('button');
          b.type = 'button';
          b.setAttribute('aria-pressed', String(!handlers.isHidden(g.label)));
          const swatch = document.createElement('span');
          swatch.className = 'sw';
          swatch.style.background = colorOf.get(g.label);
          b.append(swatch, document.createTextNode(g.label));
          b.addEventListener('mouseenter', () => handlers.onHover(g.label));
          b.addEventListener('mouseleave', () => handlers.onHover(null));
          b.addEventListener('click', () => handlers.onToggle(g.label));
          item.append(b);
          list.append(item);
        });
      },
    };
  };
  const makeLegendBox = (entry) => createLegendBox(entry.el, {
    isHidden: (label) => cat.hidden.has(label),
    onHover: spotlight,
    onToggle: toggle,
  });
  if (D.dimensions && D.dimensions.length) {
    bar = mount('[data-chart="cat-bar"]', catBar);
    const distEl = scope.querySelector('[data-chart="cat-dist"]');
    // The box exists before the first drawing, which fills it.
    if (distEl) legendBox = makeLegendBox({ el: distEl });
    dist = mount('[data-chart="cat-dist"]', catDist);
    // Its legend depends on its width: drawn again when the fit changes.
    if (dist) dist.refit = () => legendFits(dist.el, ranking(dim(), palette()).ranked.map((g) => g.label), palette()) !== dist.fits;
    // The chart legend, when it shows, hides and shows curves too: the bars follow it.
    if (dist) dist.chart.on('legendselectchanged', (p) => {
      cat.hidden = new Set(Object.keys(p.selected).filter((name) => !p.selected[name]));
      redraw(bar);
      if (legendBox) legendBox.fill(ranking(dim(), palette()).ranked, ranking(dim(), palette()).colorOf, dist.fits);
    });
    // A bar points at its curve; a click hides or shows it.
    if (bar) {
      // The names show once the slider narrows the view to bars that each have room.
      bar.relabel = () => {
        const c = palette();
        const labels = barGroups().map((g) => g.label);
        const [from, to] = inView(bar.chart, labels.length);
        const plan = labelPlan(bar.el, labels.slice(from, to + 1), c);
        if (bar.plan && plan.show === bar.plan.show && plan.rotate === bar.plan.rotate && plan.depth === bar.plan.depth) return;
        bar.plan = plan;
        bar.chart.setOption(labelOption(plan, bar.zoomed, c));
      };
      bar.chart.on('datazoom', bar.relabel);
      // A width where the names all fit, or no longer do, adds or removes the slider.
      bar.refit = () => labelPlan(bar.el, barGroups().map((g) => g.label), palette()).show === bar.zoomed;
      const labelAt = (p) => (p && p.dataIndex != null ? barGroups()[p.dataIndex].label : null);
      bar.chart.on('mouseover', (p) => spotlight(labelAt(p)));
      bar.chart.on('mouseout', () => spotlight(null));
      bar.chart.on('click', (p) => { const label = labelAt(p); if (label != null) toggle(label); });
    }
    const d = scope.querySelector('[data-cat-dim]');
    const m = scope.querySelector('[data-cat-metric]');
    const infoBtn = scope.querySelector('[data-cat-info]');
    const noteEl = scope.querySelector('[data-cat-note]');
    if (d) d.addEventListener('change', (e) => { cat.idx = Number(e.target.value); cat.hidden = new Set(); if (bar) bar.draw(); if (dist) dist.draw(); else updateCatStat(); });
    if (m) m.querySelectorAll('button[data-metric]').forEach((btn) => {
      btn.addEventListener('click', () => {
        cat.metric = btn.dataset.metric;
        m.querySelectorAll('button[data-metric]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
        if (bar) bar.draw();
        if (dist) dist.draw();
        else updateCatStat();
      });
    });
    if (infoBtn && noteEl) {
      infoBtn.addEventListener('click', () => {
        const open = noteEl.hidden;
        noteEl.hidden = !open;
        infoBtn.setAttribute('aria-expanded', String(open));
      });
    }
    pressToggle('[data-cat-ylog]', cat, 'ylog', () => { if (bar) bar.draw(); if (dist) dist.draw(); });
    // The order changes the bars only: the slider then shows the first of them again.
    pressToggle('[data-cat-sort]', cat, 'sort', () => { if (bar) bar.draw(); });
  }

  // --- Over time ------------------------------------------------------------------------
  if (D.series && D.series.length) {
    mount('[data-chart="time"]', (c) => {
      const periods = Array.from(new Set(D.series.flatMap((s) => s.periods.map((p) => p[0])))).sort();
      const colors = [c.b, c.a, c.c, c.d, c.e, c.f];
      return {
        ...base(c),
        grid: { left: 56, right: 20, top: 40, bottom: 72 },
        tooltip: { ...base(c).tooltip, trigger: 'axis', valueFormatter: (v) => (v == null ? '-' : fill(T.recordsCount, { count: fmt(v) })) },
        // The column itself is drawn; the other date columns wait in the legend.
        legend: { top: 4, textStyle: { color: c.text2 }, selected: Object.fromEntries(D.series.map((s, i) => [s.display, i === 0])) },
        dataZoom: zoom(),
        xAxis: { type: 'category', data: periods, axisLabel: { ...axisText(c), hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: { type: 'value', name: T.records, nameTextStyle: { color: c.faint }, axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
        series: D.series.map((s, i) => {
          const found = new Map(s.periods);
          return { name: s.display, type: 'line', smooth: true, symbol: 'none', connectNulls: false, lineStyle: { width: 1.8, color: colors[i % colors.length] }, itemStyle: { color: colors[i % colors.length] }, data: periods.map((p) => (found.has(p) ? found.get(p) : null)) };
        }),
      };
    });
  }

  // --- Numbers by part of a date --------------------------------------------------------
  // Each row of a view is [label, count, sum, mean, min, max], in the order of the table.
  if (D.timelines && D.timelines.length) {
    const time = { idx: 0, view: 0, metric: 'sum', ylog: false };
    const viewSelect = scope.querySelector('[data-time-view]');
    const fillViews = () => {
      if (!viewSelect) return;
      const views = D.timelines[time.idx].views;
      time.view = Math.min(time.view, views.length - 1);
      viewSelect.innerHTML = '';
      views.forEach((v, i) => {
        const option = document.createElement('option');
        option.value = String(i);
        option.textContent = v.title;
        option.selected = i === time.view;
        viewSelect.appendChild(option);
      });
    };
    fillViews();
    const timeOption = (c) => {
      const t = D.timelines[time.idx];
      const view = t.views[time.view];
      const rows = view.rows;
      const column = { count: 1, sum: 2, mean: 3 }[time.metric];
      const names = { count: T.numbers, sum: T.total, mean: T.mean };
      // The months of a long file get the slider, so that a year opened from its bar fits.
      const long = rows.length > 40 || (view.key === 'period' && t.granularity === 'month' && rows.length > 12);
      const opens = view.key === 'year' && t.views.some((v) => v.key === 'period');
      return {
        ...base(c),
        grid: { left: 72, right: 20, top: 40, bottom: long ? 72 : 48 },
        tooltip: { ...base(c).tooltip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (items) => {
          const r = rows[items[0].dataIndex];
          return '<b>' + esc(r[0]) + '</b><br>' + fill(T.periodTip, { count: fmt(r[1]), share: pct(r[1], t.counted), total: fmt(r[2], 2), mean: fmt(r[3], 2), min: fmt(r[4], 2), max: fmt(r[5], 2) }) + (opens ? '<br><i>' + esc(T.clickMonths) + '</i>' : '');
        } },
        legend: { top: 4, textStyle: { color: c.text2 } },
        dataZoom: long ? zoom() : [],
        xAxis: { type: 'category', data: rows.map((r) => r[0]), axisLabel: { ...axisText(c), hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: valueAxis(c, time.ylog),
        // The numbers are the column of a numeric page, the other column of a date page.
        series: [{ name: fill(T.measureOf, { measure: names[time.metric], name: D.histograms ? D.name : t.display }), type: 'bar', cursor: opens ? 'pointer' : 'default', data: onScale(time.ylog, rows.map((r) => r[column])), itemStyle: { color: time.metric === 'mean' ? c.c : c.a, borderRadius: [3, 3, 0, 0] } }],
      };
    };
    const timeEntry = mount('[data-chart="time-num"]', timeOption);
    if (timeEntry) {
      const dimSelect = scope.querySelector('[data-time-dim]');
      const metric = scope.querySelector('[data-time-metric]');
      if (dimSelect) dimSelect.addEventListener('change', (e) => { time.idx = Number(e.target.value); fillViews(); timeEntry.draw(); });
      if (viewSelect) viewSelect.addEventListener('change', (e) => { time.view = Number(e.target.value); timeEntry.draw(); });
      if (metric) metric.addEventListener('change', (e) => { time.metric = e.target.value; timeEntry.draw(); });
      pressToggle('[data-time-ylog]', time, 'ylog', () => timeEntry.draw());
      // A year opens the view by month, narrowed to the months of that year.
      timeEntry.chart.on('click', (p) => {
        const t = D.timelines[time.idx];
        if (t.views[time.view].key !== 'year') return;
        const months = t.views.findIndex((v) => v.key === 'period');
        if (months < 0) return;
        const year = String(p.name);
        const labels = t.views[months].rows.map((r) => String(r[0]));
        const first = labels.findIndex((l) => l.startsWith(year + '-'));
        if (first < 0) return;
        let last = first;
        while (last + 1 < labels.length && labels[last + 1].startsWith(year + '-')) last += 1;
        time.view = months;
        if (viewSelect) viewSelect.value = String(months);
        timeEntry.draw();
        timeEntry.chart.dispatchAction({ type: 'dataZoom', startValue: first, endValue: last });
      });
    }
  }

  // --- Over time by category (grouped_periods) ------------------------------------------
  if (D.grouped_times && D.grouped_times.length) {
    const gtime = { idx: 0, mode: 'lines', hidden: new Set() };
    const gEntry = () => D.grouped_times[gtime.idx];
    const gtimeSeriesInfo = (g, c) => {
      const named = g.series.filter((s) => s.kind === 'value');
      const other = g.series.filter((s) => s.kind !== 'value');
      const topLabels = new Set(named.slice().sort((a, b) => b.total - a.total).slice(0, COLORED).map((s) => s.label));
      const keptNamed = named.filter((s) => topLabels.has(s.label));
      const shown = [...keptNamed, ...other];
      const rankedNamed = keptNamed.slice().sort((a, b) => b.total - a.total);
      const colors = shades(c);
      const colorOf = new Map(rankedNamed.map((s, i) => [s.label, colors[i % colors.length]]));
      other.forEach((s) => colorOf.set(s.label, c.faint));
      return { shown, colorOf };
    };
    const gtimeFig = scope.querySelector('[data-gtime-fig]');
    const gtimeEmpty = scope.querySelector('[data-gtime-empty]');
    const gtimeEl = scope.querySelector('[data-chart="grouped-time"]');
    const gtimeLegend = gtimeEl ? createLegendBox(gtimeEl, {
      isHidden: (label) => gtime.hidden.has(label),
      onHover: (label) => {
        if (!gtimeEntry) return;
        gtimeEntry.chart.dispatchAction({ type: 'downplay' });
        if (label != null && !gtime.hidden.has(label)) gtimeEntry.chart.dispatchAction({ type: 'highlight', seriesName: label });
      },
      onToggle: (label) => {
        if (gtime.hidden.has(label)) gtime.hidden.delete(label);
        else gtime.hidden.add(label);
        redraw(gtimeEntry);
      },
    }) : null;
    const syncGtimeStat = (g) => {
      const statEl = scope.querySelector('[data-gtime-stat]');
      if (!statEl) return;
      const v = g.corrected_v != null ? g.corrected_v : g.cramers_v;
      statEl.textContent = T.cramers + ' ';
      const b = document.createElement('b');
      b.textContent = v == null ? '-' : Number(v).toFixed(3);
      statEl.appendChild(b);
      if (g.association_note) statEl.appendChild(document.createTextNode(' (' + g.association_note + ')'));
    };
    let gtimeEntry = null;
    const gtimeOption = (c) => {
      const g = gEntry();
      syncGtimeStat(g);
      const empty = !g.counted || !g.periods.length;
      if (gtimeFig) gtimeFig.hidden = empty;
      if (gtimeEmpty) gtimeEmpty.hidden = !empty;
      if (empty) return null;
      const { shown, colorOf } = gtimeSeriesInfo(g, c);
      const fits = legendFits(gtimeEntry ? gtimeEntry.el : gtimeEl, shown.map((s) => s.label), c);
      if (gtimeEntry) gtimeEntry.fits = fits;
      if (gtimeLegend) gtimeLegend.fill(shown, colorOf, fits);
      const stacked = gtime.mode === 'stacked';
      const long = g.periods.length > 12;
      return {
        ...base(c),
        grid: { left: 56, right: 20, top: fits ? 40 : 16, bottom: long ? 72 : 48 },
        tooltip: { ...base(c).tooltip, trigger: 'axis', axisPointer: { type: stacked ? 'shadow' : 'line' }, formatter: (items) => {
          if (!items || !items.length) return '';
          const idx = items[0].dataIndex;
          const head = '<b>' + esc(g.periods[idx]) + '</b> · ' + fill(T.totalHead, { total: fmt(g.totals[idx]) });
          const lines = items.map((item) => item.marker + esc(item.seriesName) + ': <b>' + fmt(item.value) + '</b>');
          return [head, ...lines].join('<br>');
        } },
        legend: { show: fits, top: 4, textStyle: { color: c.text2 }, selected: Object.fromEntries(shown.map((s) => [s.label, !gtime.hidden.has(s.label)])) },
        dataZoom: long ? zoom() : [],
        xAxis: { type: 'category', data: g.periods, axisLabel: { ...axisText(c), hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: valueAxis(c, false),
        series: shown.map((s) => (stacked
          ? { name: s.label, type: 'bar', stack: 'total', emphasis: { focus: 'series' }, itemStyle: { color: colorOf.get(s.label) }, data: s.counts }
          : { name: s.label, type: 'line', smooth: false, symbol: g.periods.length <= 24 ? 'circle' : 'none', symbolSize: 5, emphasis: { focus: 'series' }, lineStyle: { width: 2, color: colorOf.get(s.label) }, itemStyle: { color: colorOf.get(s.label) }, data: s.counts })),
      };
    };
    gtimeEntry = mount('[data-chart="grouped-time"]', gtimeOption);
    if (gtimeEntry) {
      gtimeEntry.refit = () => {
        const g = gEntry();
        if (!g || !g.counted || !g.periods.length) return false;
        const { shown } = gtimeSeriesInfo(g, palette());
        return legendFits(gtimeEntry.el, shown.map((s) => s.label), palette()) !== gtimeEntry.fits;
      };
      gtimeEntry.chart.on('legendselectchanged', (p) => {
        gtime.hidden = new Set(Object.keys(p.selected).filter((name) => !p.selected[name]));
        const { shown, colorOf } = gtimeSeriesInfo(gEntry(), palette());
        if (gtimeLegend) gtimeLegend.fill(shown, colorOf, gtimeEntry.fits);
      });
      const dimSelect = scope.querySelector('[data-gtime-dim]');
      if (dimSelect) dimSelect.addEventListener('change', (e) => {
        const wasHidden = gtimeFig && gtimeFig.hidden;
        gtime.idx = Number(e.target.value);
        gtime.hidden = new Set();
        gtimeEntry.draw();
        if (wasHidden && gtimeFig && !gtimeFig.hidden) { gtimeEntry.chart.resize(); gtimeEntry.draw(); }
      });
      const modeGroup = scope.querySelector('[data-gtime-mode]');
      if (modeGroup) modeGroup.querySelectorAll('button[data-mode]').forEach((btn) => {
        btn.addEventListener('click', () => {
          gtime.mode = btn.dataset.mode;
          modeGroup.querySelectorAll('button[data-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
          redraw(gtimeEntry);
        });
      });
    }
  }

  // --- Elapsed durations (date_delta) ---------------------------------------------------
  if (D.deltas && D.deltas.length) {
    const deltaState = { idx: 0, ylog: false };
    const dEntry = () => D.deltas[deltaState.idx];
    const deltaFig = scope.querySelector('[data-delta-fig]');
    const deltaEmpty = scope.querySelector('[data-delta-empty]');
    const syncDeltaMeta = (d) => {
      say('[data-delta-stat]', d.estimated ? T.deltaEstimated : T.deltaExact);
      const metricsEl = scope.querySelector('[data-delta-metrics]');
      if (metricsEl && Array.isArray(d.facts)) {
        metricsEl.innerHTML = '';
        d.facts.forEach(([label, value, sub]) => {
          const box = document.createElement('div');
          box.className = 'metric';
          const dt = document.createElement('dt');
          dt.textContent = label;
          const dd = document.createElement('dd');
          const span = document.createElement('span');
          span.className = 'v';
          span.textContent = value;
          dd.appendChild(span);
          if (sub) {
            const subSpan = document.createElement('span');
            subSpan.className = 's';
            subSpan.textContent = sub;
            dd.appendChild(subSpan);
          }
          box.append(dt, dd);
          metricsEl.appendChild(box);
        });
      }
      const empty = !d.compared || !d.bins.length;
      if (deltaFig) deltaFig.hidden = empty;
      if (deltaEmpty) deltaEmpty.hidden = !empty;
    };
    const deltaOption = (c) => {
      const d = dEntry();
      syncDeltaMeta(d);
      if (!d.compared || !d.bins.length) return null;
      const bins = d.bins;
      const m = d.marks || {};
      const plotBins = d.dense
        ? bins.map((b) => [b[0] - 0.5, b[0] + 0.5, b[2], b[3], b[4], b[0]])
        : bins.map((b) => [b[0], b[1], b[2], b[3], b[4], b[0]]);
      const colorFor = (b) => {
        if (d.dense) return b[5] < 0 ? c.h : b[5] === 0 ? c.e : c.a;
        return b[1] <= 0 ? c.h : b[0] >= 0 ? c.a : c.e;
      };
      let lo = d.dense ? (m.min != null ? m.min : bins[0][0]) - 0.5 : (m.min != null ? m.min : bins[0][0]);
      let hi = d.dense ? (m.max != null ? m.max : bins[bins.length - 1][0]) + 0.5 : (m.max != null ? m.max : bins[bins.length - 1][1]);
      if (lo === hi) { lo -= 0.5; hi += 0.5; }
      const long = bins.length > 20;
      const lines = [];
      const addLine = (x, color, type) => { if (x != null) lines.push({ xAxis: x, lineStyle: { color, width: 1.5, type }, label: { show: false } }); };
      if (lo < 0 && hi > 0) addLine(0, c.faint, 'dotted');
      addLine(m.median, c.c, 'solid');
      addLine(m.mean, c.b, 'dashed');
      const legendData = [T.records];
      const extraSeries = [];
      if (m.median != null) {
        const label = T.median + ' ' + compact(m.median);
        legendData.push(label);
        extraSeries.push({ name: label, type: 'line', data: [], silent: true, lineStyle: { color: c.c, width: 1.5, type: 'solid' }, itemStyle: { color: c.c }, symbol: 'none' });
      }
      if (m.mean != null) {
        const label = T.mean + ' ' + compact(m.mean);
        legendData.push(label);
        extraSeries.push({ name: label, type: 'line', data: [], silent: true, lineStyle: { color: c.b, width: 1.5, type: 'dashed' }, itemStyle: { color: c.b }, symbol: 'none' });
      }
      return {
        ...base(c),
        grid: { left: 64, right: 24, top: 40, bottom: long ? 84 : 48 },
        legend: { top: 4, textStyle: { color: c.text2 }, data: legendData },
        tooltip: { ...base(c).tooltip, trigger: 'item', formatter: (p) => {
          if (p.seriesType !== 'custom') return '';
          const [from, to, count, sharePct, cumPct, rawVal] = p.value;
          const head = d.dense ? fmt(rawVal, 0) + ' ' + d.unit : '[' + fmt(from, 2) + ', ' + fmt(to, 2) + ') ' + d.unit;
          return head + '<br>' + fill(T.deltaTip, { count: fmt(count), share: pc(sharePct), cumulative: pc(cumPct) });
        } },
        dataZoom: long ? zoom() : [],
        xAxis: { type: 'value', min: lo, max: hi, name: d.unit, nameLocation: 'middle', nameGap: 24, nameTextStyle: { color: c.faint, fontSize: 10 }, axisLabel: { ...axisText(c), formatter: compact, hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: { type: deltaState.ylog ? 'log' : 'value', min: deltaState.ylog ? 1 : 0, name: T.records, nameTextStyle: { color: c.faint }, axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
        series: [
          {
            name: T.records, type: 'custom', encode: { x: [0, 1], y: 2 },
            data: plotBins.map((row) => ({ value: row, itemStyle: { color: colorFor(row) } })),
            renderItem: (params, api) => {
              const floor = deltaState.ylog ? 0.8 : 0;
              const a = api.coord([api.value(0), Math.max(api.value(2), floor)]);
              const b = api.coord([api.value(1), floor]);
              const gap = b[0] - a[0] > 5 ? 1 : 0;
              return { type: 'rect', shape: { x: a[0] + gap, y: a[1], width: Math.max(1, b[0] - a[0] - 2 * gap), height: Math.max(0, b[1] - a[1]) }, style: { fill: api.visual('color'), opacity: 0.9 } };
            },
          },
          {
            name: 'Marks', type: 'line', data: [], silent: true,
            markArea: m.q1 != null && m.q3 != null && m.q1 !== m.q3 ? { silent: true, itemStyle: { color: c.text, opacity: 0.06 }, data: [[{ xAxis: m.q1 }, { xAxis: m.q3 }]] } : undefined,
            markLine: lines.length ? { silent: true, symbol: 'none', data: lines } : undefined,
          },
          ...extraSeries,
        ],
      };
    };
    const deltaEntry = mount('[data-chart="date-delta"]', deltaOption);
    if (deltaEntry) {
      const dimSelect = scope.querySelector('[data-delta-dim]');
      if (dimSelect) dimSelect.addEventListener('change', (e) => {
        const wasHidden = deltaFig && deltaFig.hidden;
        deltaState.idx = Number(e.target.value);
        deltaEntry.draw();
        if (wasHidden && deltaFig && !deltaFig.hidden) { deltaEntry.chart.resize(); deltaEntry.draw(); }
      });
      pressToggle('[data-delta-ylog]', deltaState, 'ylog', () => deltaEntry.draw());
    }
  }

  // --- Shared structural charts (Text & Identifier) -------------------------------------
  const hBarOption = (c, items, valueKey, colorFn, tipFn) => {
    const rev = items.slice().reverse();
    const long = rev.length > 14;
    return {
      ...base(c),
      grid: { left: 156, right: long ? 42 : 24, top: 16, bottom: 32 },
      tooltip: {
        ...base(c).tooltip,
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (ps) => {
          const idx = ps && ps.length ? ps[0].dataIndex : -1;
          return idx >= 0 && rev[idx] ? tipFn(rev[idx]) : '';
        },
      },
      dataZoom: long ? [{ type: 'inside', yAxisIndex: 0 }, { type: 'slider', yAxisIndex: 0, right: 6, width: 14 }] : [],
      xAxis: { type: 'value', axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
      yAxis: {
        type: 'category',
        data: rev.map((it) => it.label),
        axisLabel: { ...axisText(c), width: 142, overflow: 'truncate' },
        axisLine: { lineStyle: { color: c.strong } },
      },
      series: [{
        type: 'bar',
        data: rev.map((it) => ({
          value: it[valueKey],
          itemStyle: { color: colorFn(it, c), borderRadius: [0, 3, 3, 0] },
        })),
      }],
    };
  };

  const mountLengths = (selector, lenData, pickColor) => {
    if (!lenData || !lenData.bins || !lenData.bins.length) return;
    const state = { ylog: false };
    const entry = mount(selector, (c) => {
      const bins = lenData.bins;
      const long = bins.length > 30;
      return {
        ...base(c),
        grid: { left: 60, right: 20, top: 28, bottom: long ? 72 : 44 },
        tooltip: {
          ...base(c).tooltip,
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          formatter: (ps) => {
            const b = bins[ps[0].dataIndex];
            return '<b>' + fill(T.lengthHead, { length: fmt(b[0]) }) + '</b><br>' + fill(T.lengthTip, { count: fmt(b[1]), share: pc(b[2]), cumulative: pc(b[3]) });
          },
        },
        dataZoom: long ? zoom() : [],
        xAxis: { type: 'category', data: bins.map((b) => String(b[0])), name: T.characters, nameLocation: 'middle', nameGap: 24, nameTextStyle: { color: c.faint, fontSize: 10 }, axisLabel: { ...axisText(c), hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: valueAxis(c, state.ylog),
        series: [{ name: T.values, type: 'bar', data: onScale(state.ylog, bins.map((b) => b[1])), itemStyle: { color: pickColor(c), borderRadius: [3, 3, 0, 0] } }],
      };
    });
    if (entry) pressToggle('[data-len-ylog]', state, 'ylog', () => entry.draw());
  };

  const mountPatterns = (selector, patData, pickColor) => {
    if (!patData || !patData.items || !patData.items.length) return;
    const state = { metric: 'occ' };
    const entry = mount(selector, (c) => {
      const key = state.metric === 'dist' ? 'dist' : 'occ';
      const items = patData.items.filter((it) => key === 'occ' || it.kind === 'pattern' || it.dist > 0);
      return hBarOption(
        c,
        items,
        key,
        (it, pal) => (it.kind === 'pattern' ? pickColor(pal) : pal.faint),
        (it) => {
          const head = '<code>' + esc(it.label) + '</code>' + (it.family ? ' (' + esc(it.family) + ')' : '');
          const occLine = fill(T.occTip, { count: fmt(it.occ), share: pc(it.share_occ) });
          const distLine = it.dist ? '<br>' + fill(it.exact ? T.distinct : T.distinctMin, { count: fmt(it.dist) }) : '';
          return head + '<br>' + occLine + distLine;
        },
      );
    });
    if (entry) {
      const group = scope.querySelector('[data-pat-metric]');
      if (group) group.querySelectorAll('button[data-metric]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.metric = btn.dataset.metric;
          group.querySelectorAll('button[data-metric]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
          entry.draw();
        });
      });
    }
  };

  const mountCrosstabs = (selector, xtabs) => {
    if (!xtabs || !xtabs.length) return;
    const state = { idx: 0, mode: 'share' };
    const xFig = scope.querySelector('[data-xtab-fig]');
    const xEmpty = scope.querySelector('[data-xtab-empty]');
    const syncStat = (ct) => {
      const statEl = scope.querySelector('[data-xtab-stat]');
      if (!statEl) return;
      const v = ct.corrected_v != null ? ct.corrected_v : ct.cramers_v;
      statEl.textContent = T.cramers + ' ';
      const b = document.createElement('b');
      b.textContent = v == null ? '-' : Number(v).toFixed(3);
      statEl.appendChild(b);
      if (ct.association_note) statEl.appendChild(document.createTextNode(' (' + ct.association_note + ')'));
    };
    const entry = mount(selector, (c) => {
      const ct = xtabs[state.idx];
      syncStat(ct);
      const empty = !ct.counted || !ct.categories.length || !ct.series.length;
      if (xFig) xFig.hidden = empty;
      if (xEmpty) xEmpty.hidden = !empty;
      if (empty) return null;
      const colors = shades(c);
      const isShare = state.mode === 'share';
      const long = ct.categories.length > 14;
      const shown = ct.series.slice(0, COLORED);
      return {
        ...base(c),
        grid: { left: 56, right: 20, top: 36, bottom: long ? 76 : 48 },
        tooltip: {
          ...base(c).tooltip,
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          formatter: (ps) => {
            if (!ps || !ps.length) return '';
            const i = ps[0].dataIndex;
            const head = '<b>' + esc(ct.categories[i]) + '</b> · ' + fill(T.classified, { count: fmt(ct.totals[i]) });
            const lines = ps.map((p) => p.marker + esc(p.seriesName) + ': <b>' + (isShare ? pc(p.value) : fmt(p.value)) + '</b>');
            return [head, ...lines].join('<br>');
          },
        },
        legend: { top: 4, type: 'scroll', textStyle: { color: c.text2 } },
        dataZoom: long ? zoom() : [],
        xAxis: { type: 'category', data: ct.categories, axisLabel: { ...axisText(c), rotate: 20, hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: {
          type: 'value',
          max: isShare ? 100 : undefined,
          axisLabel: { ...axisText(c), formatter: isShare ? '{value}' + sfx : compact },
          splitLine: { lineStyle: { color: c.line } },
        },
        series: shown.map((s, idx) => ({
          name: s.label,
          type: 'bar',
          stack: 'xtab',
          emphasis: { focus: 'series' },
          itemStyle: { color: s.kind === 'other' ? c.faint : colors[idx % colors.length] },
          data: isShare ? s.shares : s.counts,
        })),
      };
    });
    if (entry) {
      const dimSel = scope.querySelector('[data-xtab-dim]');
      if (dimSel) dimSel.addEventListener('change', (e) => {
        const wasHidden = xFig && xFig.hidden;
        state.idx = Number(e.target.value);
        entry.draw();
        if (wasHidden && xFig && !xFig.hidden) { entry.chart.resize(); entry.draw(); }
      });
      const modeGroup = scope.querySelector('[data-xtab-mode]');
      if (modeGroup) modeGroup.querySelectorAll('button[data-mode]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.mode = btn.dataset.mode;
          modeGroup.querySelectorAll('button[data-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
          entry.draw();
        });
      });
    }
  };

  // --- Text column charts ---------------------------------------------------------------
  mountLengths('[data-chart="text-lengths"]', D.text_lengths, (c) => c.d);
  mountPatterns('[data-chart="text-patterns"]', D.text_patterns, (c) => c.d);
  if (D.text_comp && D.text_comp.views && D.text_comp.views.length) {
    const compState = { view: D.text_comp.views[0].key };
    const compEntry = mount('[data-chart="text-comp"]', (c) => {
      const v = D.text_comp.views.find((item) => item.key === compState.view) || D.text_comp.views[0];
      return {
        ...base(c),
        grid: { left: 56, right: 20, top: 24, bottom: 48 },
        tooltip: {
          ...base(c).tooltip,
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          formatter: (ps) => {
            const it = v.items[ps[0].dataIndex];
            return '<b>' + esc(it.label) + '</b><br>' + fill(T.textsTip, { count: fmt(it.count), share: pc(it.share) });
          },
        },
        xAxis: { type: 'category', data: v.items.map((it) => it.label), axisLabel: { ...axisText(c), rotate: v.items.length > 7 ? 20 : 0 }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: valueAxis(c, false),
        series: [{ name: v.title, type: 'bar', data: v.items.map((it) => it.count), itemStyle: { color: c.d, borderRadius: [3, 3, 0, 0] } }],
      };
    });
    if (compEntry) {
      const group = scope.querySelector('[data-tcomp-view]');
      if (group) group.querySelectorAll('button[data-view]').forEach((btn) => {
        btn.addEventListener('click', () => {
          compState.view = btn.dataset.view;
          group.querySelectorAll('button[data-view]').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
          compEntry.draw();
        });
      });
    }
  }
  if (D.text_chars && D.text_chars.categories && D.text_chars.categories.length) {
    mount('[data-chart="text-chars"]', (c) => hBarOption(
      c,
      D.text_chars.categories,
      'count',
      (it, pal) => pal.c,
      (it) => '<b>' + esc(it.label) + '</b><br>' + fill(T.charsTip, { count: fmt(it.count), share: pc(it.share) }),
    ));
  }
  if (D.text_values && D.text_values.items && D.text_values.items.length) {
    mount('[data-chart="text-values"]', (c) => hBarOption(
      c,
      D.text_values.items,
      'count',
      (it, pal) => pal.d,
      (it) => '<code>' + esc(it.digest || it.label) + '</code><br>' + fill(T.occTip, { count: fmt(it.count), share: pc(it.share) }) + (it.first_record ? '<br>' + fill(T.firstRecord, { record: fmt(it.first_record) }) : ''),
    ));
  }
  if (D.text_fingerprints && D.text_fingerprints.items && D.text_fingerprints.items.length) {
    mount('[data-chart="text-fingerprints"]', (c) => hBarOption(
      c,
      D.text_fingerprints.items,
      'count',
      (it, pal) => pal.d,
      (it) => '<code>' + esc(it.digest) + '</code><br>' + fill(T.occTip, { count: fmt(it.count), share: pc(it.share) }),
    ));
  }
  if (D.text_dups && D.text_dups.items && D.text_dups.items.length) {
    mount('[data-chart="text-dups"]', (c) => hBarOption(
      c,
      D.text_dups.items,
      'count',
      (it, pal) => pal.h,
      (it) => '<code>' + esc(it.label) + '</code><br>' + fill(T.occTip, { count: fmt(it.count), share: pc(it.share) }) + (it.first_record ? '<br>' + fill(T.firstRecord, { record: fmt(it.first_record) }) : ''),
    ));
  }
  if (D.text_residuals && D.text_residuals.items && D.text_residuals.items.length) {
    mount('[data-chart="text-residuals"]', (c) => hBarOption(
      c,
      D.text_residuals.items,
      'count',
      (it, pal) => pal.j,
      (it) => '<b>' + esc(it.label) + '</b><br>' + fill(T.occTip, { count: fmt(it.count), share: pc(it.share) }) + ' · ' + fill(T.distinct, { count: fmt(it.distinct) }),
    ));
  }
  const mountHBar = (selector, items, colorFn, tipFn) => {
    if (items && items.length) {
      mount(selector, (c) => hBarOption(c, items, 'count', colorFn, tipFn));
    }
  };
  if (D.forms) {
    mountHBar(
      '[data-chart="text-forms"]',
      D.forms.masks,
      (it, pal) => (it.kind === 'other' ? pal.faint : pal.f),
      (it) => '<code>' + esc(it.label) + '</code><br>' + fill(T.valuesTip, { count: fmt(it.count), share: pc(it.share) }),
    );
    mountHBar(
      '[data-chart="text-forms-classes"]',
      D.forms.classes,
      (it, pal) => (it.kind === 'other' ? pal.faint : pal.g),
      (it) => '<code>' + esc(it.label) + '</code><br>' + fill(T.valuesTip, { count: fmt(it.count), share: pc(it.share) }),
    );
  }
  mountCrosstabs('[data-chart="text-crosstab"]', D.text_crosstabs);

  // --- Identifier column charts ---------------------------------------------------------
  if (D.id_uniqueness && D.id_uniqueness.segments && D.id_uniqueness.segments.length) {
    const segs = D.id_uniqueness.segments;
    const total = D.id_uniqueness.total || 0;
    const segColor = (kind, pal) => {
      if (kind === 'ok') return pal.g;
      if (kind === 'info') return pal.d;
      if (kind === 'warn') return pal.h;
      return pal.faint;
    };
    mount('[data-chart="id-uniqueness"]', (c) => ({
      ...base(c),
      grid: { left: 20, right: 20, top: 38, bottom: 38 },
      tooltip: {
        ...base(c).tooltip,
        trigger: 'item',
        formatter: (p) => {
          const s = segs[p.seriesIndex];
          return s ? '<b>' + esc(s.label) + '</b><br>' + fill(T.recordsTip, { count: fmt(s.value), share: pc(s.share) }) : '';
        },
      },
      legend: { top: 2, type: 'scroll', textStyle: { color: c.text2 } },
      xAxis: { type: 'value', max: total || undefined, axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
      yAxis: { type: 'category', data: [T.records], show: false },
      series: segs.map((s) => ({
        name: s.label,
        type: 'bar',
        stack: 'uq',
        barWidth: 34,
        itemStyle: { color: segColor(s.kind, c) },
        data: [s.value],
      })),
    }));
  }
  if (D.id_near) {
    const nq = D.id_near;
    const isOk = nq.signal === 'near_unique';
    mount('[data-chart="id-near"]', (c) => ({
      ...base(c),
      grid: { left: 164, right: 32, top: 18, bottom: 36 },
      tooltip: {
        ...base(c).tooltip,
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (ps) => {
          const idx = ps && ps.length ? ps[0].dataIndex : -1;
          if (idx === 0) return '<b>' + esc(T.residual) + '</b><br>' + fill(T.residualTip, { count: fmt(nq.residual), distinct: fmt(nq.distinct_records), share: pc(nq.residual_share) });
          if (idx === 1) return '<b>' + esc(T.toleranceTitle) + '</b><br>' + fill(T.toleranceTip, { count: fmt(nq.tolerance), share: pc(nq.tolerance_share) }) + (nq.limiting_bound ? '<br>' + fill(T.limitingBound, { bound: esc(nq.limiting_bound) }) : '');
          return '';
        },
      },
      xAxis: { type: 'value', axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
      yAxis: {
        type: 'category',
        data: [T.residual, T.tolerance],
        axisLabel: { ...axisText(c), width: 150, overflow: 'truncate' },
        axisLine: { lineStyle: { color: c.strong } },
      },
      series: [{
        type: 'bar',
        barWidth: 22,
        data: [
          { value: nq.residual, itemStyle: { color: isOk ? c.g : c.h, borderRadius: [0, 3, 3, 0] } },
          { value: nq.tolerance, itemStyle: { color: c.faint, borderRadius: [0, 3, 3, 0] } },
        ],
      }],
    }));
  }
  mountLengths('[data-chart="id-lengths"]', D.id_lengths, (c) => c.d);
  mountPatterns('[data-chart="id-patterns"]', D.id_patterns, (c) => c.d);
  mountHBar(
    '[data-chart="id-duplicates"]',
    D.id_dups && D.id_dups.items,
    (it, pal) => pal.h,
    (it) => '<code>' + esc(it.label) + '</code><br>' + fill(T.occTip, { count: fmt(it.count), share: pc(it.share) }) + (it.first_record ? '<br>' + fill(T.firstRecord, { record: fmt(it.first_record) }) : ''),
  );
  mountHBar(
    '[data-chart="id-residuals"]',
    D.id_residuals && D.id_residuals.items,
    (it, pal) => pal.j,
    (it) => '<b>' + esc(it.label) + '</b><br>' + fill(T.occTip, { count: fmt(it.count), share: pc(it.share) }) + ' · ' + fill(T.distinct, { count: fmt(it.distinct) }),
  );
  if (D.id_forms) {
    mountHBar(
      '[data-chart="id-forms"]',
      D.id_forms.masks,
      (it, pal) => (it.kind === 'other' ? pal.faint : pal.f),
      (it) => '<code>' + esc(it.label) + '</code><br>' + fill(T.valuesTip, { count: fmt(it.count), share: pc(it.share) }),
    );
    mountHBar(
      '[data-chart="id-forms-classes"]',
      D.id_forms.classes,
      (it, pal) => (it.kind === 'other' ? pal.faint : pal.g),
      (it) => '<code>' + esc(it.label) + '</code><br>' + fill(T.valuesTip, { count: fmt(it.count), share: pc(it.share) }),
    );
  }
  mountCrosstabs('[data-chart="id-crosstab"]', D.id_crosstabs);

  if (window.ResizeObserver) {
    entries.forEach((entry) => {
      let last = entry.el.clientWidth;
      new ResizeObserver(() => {
        const width = entry.el.clientWidth;
        if (width === last) return;
        last = width;
        if (entry.refit && entry.refit()) redraw(entry);
        else entry.chart.resize();
        if (entry.relabel) entry.relabel();
      }).observe(entry.el);
    });
  }
  // The theme toggle changes data-theme on <html>: the colours come from the CSS.
  new MutationObserver(() => entries.forEach((entry) => entry.draw())).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
})();

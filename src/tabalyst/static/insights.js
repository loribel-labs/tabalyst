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
  const fmt = (n, d = 0) => (n == null ? '-' : Number(n).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
  const pct = (part, whole) => (whole ? (100 * part / whole).toFixed(1) + '%' : '0%');
  const compact = (v) => {
    const a = Math.abs(v);
    if (a >= 1e12) return fmt(v / 1e12, 1) + 'T';
    if (a >= 1e9) return fmt(v / 1e9, 1) + 'B';
    if (a >= 1e6) return fmt(v / 1e6, 1) + 'M';
    if (a >= 1e3) return fmt(v / 1e3, a >= 1e4 ? 0 : 1) + 'k';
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
  // Beyond this many categories, bars and labels stop being readable at once.
  const ZOOM_FROM = 30;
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
    section.querySelectorAll('[data-hist-tools],[data-cat-tools],[data-time-tools]').forEach((t) => { t.hidden = false; });
    const entry = { el, build, chart: window.echarts.init(el, null, { renderer: 'svg' }) };
    entry.draw = () => entry.chart.setOption(entry.build(palette()), true);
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
      name: 'Values', type: 'custom', data: rows, encode: { x: [0, 1], y: 2 }, itemStyle: { color },
      renderItem: (params, api) => {
        const floor = hist.ylog ? 0.8 : 0;
        const a = api.coord([api.value(0), Math.max(api.value(2), floor)]);
        const b = api.coord([api.value(1), floor]);
        const gap = b[0] - a[0] > 5 ? 1 : 0;
        return { type: 'rect', shape: { x: a[0] + gap, y: a[1], width: Math.max(1, b[0] - a[0] - 2 * gap), height: Math.max(0, b[1] - a[1]) }, style: { fill: api.visual('color'), opacity: 0.9 } };
      },
    }];
    if (hist.cumul) {
      series.push({ name: 'Cumulative %', type: 'line', yAxisIndex: 1, symbol: 'none', smooth: true, lineStyle: { color: c.b, width: 2 }, itemStyle: { color: c.b }, data: rows.map((r) => [(r[0] + r[1]) / 2, r[3]]) });
    }
    const m = D.marks;
    if (hist.marks) {
      const lines = [];
      const line = (x, name, color, type, position) => { if (x != null) lines.push({ xAxis: x, lineStyle: { color, width: 1.5, type }, label: { formatter: name + ' ' + compact(x), color, fontSize: 10, position } }); };
      line(m.median, 'Median', c.c, 'solid', 'insideEndTop');
      line(m.mean, 'Mean', c.b, 'dashed', 'insideMiddleTop');
      const mild = (m.fences || []).find((f) => f.factor === 1.5);
      if (mild) line(mild.high, '1.5× IQR', c.e, 'dotted', 'insideEndBottom');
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
        return '[' + fmt(from, 2) + ', ' + fmt(to, 2) + ')<br>' + fmt(count) + ' values, ' + pct(count, total) + '<br>Cumulative ' + cum.toFixed(2) + '%';
      } },
      legend: { top: 4, textStyle: { color: c.text2 }, data: series.filter((s) => s.name !== 'Marks').map((s) => s.name) },
      dataZoom: zoom(),
      xAxis: { type: logX ? 'log' : 'value', min: lo, max: hi, axisLabel: { ...axisText(c), formatter: compact, hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } }, splitLine: { show: logX, lineStyle: { color: c.line } } },
      yAxis: [
        { type: hist.ylog ? 'log' : 'value', min: hist.ylog ? 1 : 0, name: 'Values', nameTextStyle: { color: c.faint }, axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
        { type: 'value', min: 0, max: 100, show: hist.cumul, axisLabel: { ...axisText(c), formatter: '{value}%' }, splitLine: { show: false } },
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
  const cat = { idx: 0, metric: 'mean', ylog: false };
  const dim = () => D.dimensions[cat.idx];
  // The number and the category of the chosen dimension: a numeric page crosses its own
  // numbers with a category, a category page its own values with a numeric column.
  const sides = (d) => (D.histograms ? { num: D.name, of: d.display } : { num: d.display, of: D.name });
  const MEASURES = { mean: 'Mean and median', sum: 'Total', count: 'Number of values' };
  const say = (selector, text) => { const el = scope.querySelector(selector); if (el) el.textContent = text; };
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
    const groups = d.groups;
    const metric = cat.metric;
    const volume = metric === 'sum' || metric === 'count';
    const names = { sum: 'Total', count: 'Numbers' };
    const long = groups.length > ZOOM_FROM;
    // Few categories: each bar takes the color of its curve in the distribution, the
    // median a lighter one; the legend of the series is then in gray.
    const { colorOf, colored } = ranking(d, c);
    const paint = (values, opacity) => values.map((v, i) => (colored
      ? { value: v, itemStyle: { color: colorOf.get(groups[i].label) || c.faint, opacity } }
      : v));
    const tone = (color) => (colored ? c.text2 : color);
    const { num, of } = sides(d);
    say('[data-cat-bar-title]', MEASURES[metric] + ' of ' + num + ' by ' + of);
    say('[data-cat-other]', d.display);
    return {
      ...base(c),
      grid: { left: 72, right: 20, top: 40, bottom: long ? 84 : 56 },
      tooltip: { ...base(c).tooltip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (items) => {
        const g = groups[items[0].dataIndex];
        return '<b>' + g.label + '</b><br>' + fmt(g.count) + ' numbers, ' + pct(g.count, d.counted) + '<br>Total ' + fmt(g.sum, 2) + '<br>Mean ' + fmt(g.mean, 2) + '<br>Median (est.) ' + fmt(g.median, 2) + '<br>Min ' + fmt(g.min, 2) + ', max ' + fmt(g.max, 2);
      } },
      legend: { top: 4, textStyle: { color: c.text2 } },
      dataZoom: long ? zoom() : [],
      xAxis: { type: 'category', data: groups.map((g) => g.label), axisLabel: { ...axisText(c), rotate: groups.length > 8 || groups.some((g) => String(g.label).length > 6) ? 35 : 0, interval: long ? 'auto' : 0, hideOverlap: long }, axisLine: { lineStyle: { color: c.strong } } },
      yAxis: valueAxis(c, cat.ylog),
      series: volume
        ? [{ name: names[metric], type: 'bar', data: paint(onScale(cat.ylog, groups.map((g) => (metric === 'sum' ? g.sum : g.count))), 1), itemStyle: { color: tone(c.a), borderRadius: [3, 3, 0, 0] } }]
        : [
          { name: 'Mean', type: 'bar', data: paint(onScale(cat.ylog, groups.map((g) => g.mean)), 1), itemStyle: { color: tone(c.a), borderRadius: [3, 3, 0, 0] } },
          { name: 'Median (est.)', type: 'bar', data: paint(onScale(cat.ylog, groups.map((g) => g.median)), 0.5), itemStyle: { color: tone(c.c), opacity: colored ? 0.5 : 1, borderRadius: [3, 3, 0, 0] } },
        ],
    };
  };
  const catDist = (c) => {
    const d = dim();
    // The groups come in the order of their labels: the largest are found by count.
    const { ranked: top, colorOf } = ranking(d, c);
    const fits = legendFits(dist ? dist.el : scope, top.map((g) => g.label), c);
    if (dist) dist.fits = fits;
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
    const labels = shown.map((i) => (byValue ? d.values[i] : compact(d.edges[i]) + ' to ' + compact(d.edges[i + 1])));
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
    const unit = share ? '(% of the value)' : metric === 'count' ? '(number of values)' : exact ? '(total)' : '(total, est.)';
    const { num, of } = sides(d);
    const inside = ranking(d, c).colored ? 'inside each value of ' + of : 'inside the ' + top.length + ' largest values of ' + of;
    say('[data-cat-dist-title]', 'Distribution of ' + num + ' ' + inside + ' ' + unit);
    return {
      ...base(c),
      grid: { left: 60, right: 16, top: fits ? 40 : 16, bottom: 92 },
      tooltip: { ...base(c).tooltip, trigger: 'axis', valueFormatter: (v) => (v == null ? '-' : share ? v.toFixed(2) + '%' : fmt(v, metric === 'sum' ? 2 : 0)) },
      // On one line when it fits; otherwise the names are read on hover, in the tooltip.
      legend: { show: fits, top: 4, textStyle: { color: c.text2 } },
      // The classes span the whole range of the column: the slider narrows it to the bulk.
      dataZoom: zoom(),
      xAxis: { type: 'category', data: labels, axisLabel: { ...axisText(c), rotate: 25, hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
      yAxis: { ...valueAxis(c, cat.ylog), axisLabel: { ...axisText(c), formatter: share ? (v) => compact(v) + '%' : compact } },
      series: top.map((g) => ({ name: g.label, type: 'line', smooth: !byValue && !cat.ylog, symbol: byValue ? 'circle' : 'none', symbolSize: 5, emphasis: { focus: 'series' }, lineStyle: { width: 2, color: colorOf.get(g.label) }, itemStyle: { color: colorOf.get(g.label) }, data: onScale(cat.ylog, shown.map((k) => figure(g, k))) })),
    };
  };
  let dist = null;
  if (D.dimensions && D.dimensions.length) {
    const bar = mount('[data-chart="cat-bar"]', catBar);
    dist = mount('[data-chart="cat-dist"]', catDist);
    // Its legend depends on its width: drawn again when the fit changes.
    if (dist) dist.refit = () => legendFits(dist.el, ranking(dim(), palette()).ranked.map((g) => g.label), palette()) !== dist.fits;
    const d = scope.querySelector('[data-cat-dim]');
    const m = scope.querySelector('[data-cat-metric]');
    if (d) d.addEventListener('change', (e) => { cat.idx = Number(e.target.value); if (bar) bar.draw(); if (dist) dist.draw(); });
    if (m) m.addEventListener('change', (e) => { cat.metric = e.target.value; if (bar) bar.draw(); if (dist) dist.draw(); });
    pressToggle('[data-cat-ylog]', cat, 'ylog', () => { if (bar) bar.draw(); if (dist) dist.draw(); });
  }

  // --- Over time ------------------------------------------------------------------------
  if (D.series && D.series.length) {
    mount('[data-chart="time"]', (c) => {
      const periods = Array.from(new Set(D.series.flatMap((s) => s.periods.map((p) => p[0])))).sort();
      const colors = [c.b, c.a, c.c, c.d, c.e, c.f];
      return {
        ...base(c),
        grid: { left: 56, right: 20, top: 40, bottom: 72 },
        tooltip: { ...base(c).tooltip, trigger: 'axis', valueFormatter: (v) => (v == null ? '-' : fmt(v) + ' records') },
        // The column itself is drawn; the other date columns wait in the legend.
        legend: { top: 4, textStyle: { color: c.text2 }, selected: Object.fromEntries(D.series.map((s, i) => [s.display, i === 0])) },
        dataZoom: zoom(),
        xAxis: { type: 'category', data: periods, axisLabel: { ...axisText(c), hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: { type: 'value', name: 'Records', nameTextStyle: { color: c.faint }, axisLabel: { ...axisText(c), formatter: compact }, splitLine: { lineStyle: { color: c.line } } },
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
      const names = { count: 'Numbers', sum: 'Total', mean: 'Mean' };
      // The months of a long file get the slider, so that a year opened from its bar fits.
      const long = rows.length > 40 || (view.key === 'period' && t.granularity === 'month' && rows.length > 12);
      const opens = view.key === 'year' && t.views.some((v) => v.key === 'period');
      return {
        ...base(c),
        grid: { left: 72, right: 20, top: 40, bottom: long ? 72 : 48 },
        tooltip: { ...base(c).tooltip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (items) => {
          const r = rows[items[0].dataIndex];
          return '<b>' + r[0] + '</b><br>' + fmt(r[1]) + ' numbers, ' + pct(r[1], t.counted) + '<br>Total ' + fmt(r[2], 2) + '<br>Mean ' + fmt(r[3], 2) + '<br>Min ' + fmt(r[4], 2) + ', max ' + fmt(r[5], 2) + (opens ? '<br><i>Click to see its months</i>' : '');
        } },
        legend: { top: 4, textStyle: { color: c.text2 } },
        dataZoom: long ? zoom() : [],
        xAxis: { type: 'category', data: rows.map((r) => r[0]), axisLabel: { ...axisText(c), hideOverlap: true }, axisLine: { lineStyle: { color: c.strong } } },
        yAxis: valueAxis(c, time.ylog),
        // The numbers are the column of a numeric page, the other column of a date page.
        series: [{ name: names[time.metric] + ' of ' + (D.histograms ? D.name : t.display), type: 'bar', cursor: opens ? 'pointer' : 'default', data: onScale(time.ylog, rows.map((r) => r[column])), itemStyle: { color: time.metric === 'mean' ? c.c : c.a, borderRadius: [3, 3, 0, 0] } }],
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

  if (window.ResizeObserver) {
    entries.forEach((entry) => {
      let last = entry.el.clientWidth;
      new ResizeObserver(() => {
        const width = entry.el.clientWidth;
        if (width === last) return;
        last = width;
        if (entry.refit && entry.refit()) entry.draw();
        else entry.chart.resize();
      }).observe(entry.el);
    });
  }
  // The theme toggle changes data-theme on <html>: the colours come from the CSS.
  new MutationObserver(() => entries.forEach((entry) => entry.draw())).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
})();

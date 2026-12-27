// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Draws the charts of the detail pages of a comparison with ECharts, from the JSON the
   page inlines. It computes nothing the tables do not hold. Its words come from the page. */
(() => {
  'use strict';
  const source = document.getElementById('charts-data');
  // Without the library (offline, a blocked CDN, a failed hash) the messages stay and
  // the tables carry the figures.
  if (!source || !window.echarts) return;
  const data = JSON.parse(source.textContent);
  const T = JSON.parse(document.getElementById('charts-text').textContent);
  const root = document.documentElement;
  const css = (name) => getComputedStyle(root).getPropertyValue(name).trim();
  const french = root.lang === 'fr';
  const count = (n) => n.toLocaleString(french ? 'fr-FR' : 'en-US');
  // French writes a comma and a no-break space before the sign, as the tables do.
  const sign = french ? '\u00a0%' : '%';
  const percent = (share) => (french ? (100 * share).toFixed(2).replace('.', ',') : (100 * share).toFixed(2)) + sign;
  const fill = (text, values) => text.replace(/%\((\w+)\)s/g, (_, name) => values[name]);
  // A tooltip is HTML and the values are those of the files.
  const esc = (s) => String(s).replace(/[&<>"']/g, (ch) => '&#' + ch.charCodeAt(0) + ';');

  const palette = () => ({
    bar: css('--cp-bar'), deleted: css('--cp-deleted'), modified: css('--cp-bar'), added: css('--cp-added'), near: css('--cp-near'),
    scale: [1, 2, 3, 4, 5].map((n) => css('--cp-seq-' + n)),
    text: css('--text'), text2: css('--text-2'), faint: css('--text-3'), line: css('--line'),
    panel: css('--s1'), font: css('--f-body'), mono: css('--f-mono'),
    light: root.dataset.theme === 'light',
  });
  const base = (c) => ({
    animation: false,
    textStyle: { fontFamily: c.font },
    tooltip: { trigger: 'item', confine: true, backgroundColor: c.panel, borderColor: c.line, textStyle: { color: c.text, fontSize: 12 }, extraCssText: 'white-space:pre-wrap;overflow-wrap:anywhere;max-width:320px' },
  });
  const small = (c) => ({ color: c.faint, fontFamily: c.mono, fontSize: 10 });
  // Charts read against each other give the top of their common scale.
  const valueAxis = (c, most) => ({ type: 'value', minInterval: 1, max: most || null, splitNumber: 3, axisLabel: { ...small(c), formatter: count, hideOverlap: true }, splitLine: { lineStyle: { color: c.line } } });
  const names = (c, width, part = 0.36) => ({ color: c.text2, fontFamily: c.font, fontSize: 12, width: Math.min(260, Math.round(width * part)), overflow: 'truncate' });

  // The files are in an order, often the one of time: a few have a hue each, more follow
  // one scale from the first to the last. A file keeps its colour whatever is drawn.
  const mix = (a, b, part) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - part) + parseInt(b.slice(i, i + 2), 16) * part).toString(16).padStart(2, '0')).join('');
  const fileColor = (c, at, files) => {
    if (files <= 4) return [c.bar, c.deleted, c.added, c.near][at];
    const place = 1.8 + (at / (files - 1)) * 2.2;
    const low = Math.min(3, Math.floor(place));
    return mix(c.scale[low], c.scale[low + 1], place - low);
  };
  const tick = (v) => (french ? String(+(100 * v).toFixed(2)).replace('.', ',') : +(100 * v).toFixed(2)) + sign;
  const present = (d, s, at) => fill(T.present, { name: d.files[s.file], share: percent(s.shares[at]), count: count(s.counts[at]) });
  // What a chart of several files shows of one interval or value: every file, in order.
  const together = (d, c, at) => esc(d.labels[at]) + d.series.map((s) => '<br><span style="display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:' + fileColor(c, s.file, d.files.length) + '"></span>' + esc(present(d, s, at))).join('');
  const filesLegend = (c, width) => ({ type: 'scroll', top: 0, left: 0, right: 0, itemWidth: 16, itemHeight: 8, textStyle: { color: c.text2, fontSize: 12, width: Math.min(220, Math.round(width * 0.6)), overflow: 'truncate' }, pageIconColor: c.text2, pageIconInactiveColor: c.line, pageTextStyle: { color: c.faint } });

  const build = {
    curves: (d, c, width) => ({
      height: width < 480 ? 300 : 340,
      option: {
        ...base(c),
        tooltip: { ...base(c).tooltip, trigger: 'axis', axisPointer: { lineStyle: { color: c.faint } }, formatter: (e) => together(d, c, e[0].dataIndex) },
        legend: filesLegend(c, width),
        grid: { left: 8, right: 16, top: 40, bottom: 8, containLabel: true },
        xAxis: { type: 'category', boundaryGap: d.labels.length < 3, data: d.labels.map((_, i) => i), axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { ...small(c), hideOverlap: true, alignMinLabel: 'left', alignMaxLabel: 'right', formatter: (i) => d.labels[i] } },
        yAxis: { type: 'value', min: 0, splitNumber: 4, axisLabel: { ...small(c), formatter: tick }, splitLine: { lineStyle: { color: c.line } } },
        series: d.series.map((s) => {
          const color = fileColor(c, s.file, d.files.length);
          return { type: 'line', name: d.files[s.file], data: s.shares, symbol: 'circle', symbolSize: 8, showSymbol: d.labels.length < 3, lineStyle: { width: 2, color, cap: 'round', join: 'round' }, itemStyle: { color, borderColor: c.panel, borderWidth: 2 } };
        }),
      },
    }),
    groups: (d, c, width) => ({
      height: d.labels.length * (d.series.length * 14 + 14) + 64,
      option: {
        ...base(c),
        tooltip: { ...base(c).tooltip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (e) => together(d, c, e[0].dataIndex) },
        legend: filesLegend(c, width),
        grid: { left: 8, right: 24, top: 36, bottom: 8, containLabel: true },
        xAxis: { type: 'value', min: 0, splitNumber: 3, axisLabel: { ...small(c), formatter: tick, hideOverlap: true }, splitLine: { lineStyle: { color: c.line } } },
        yAxis: { type: 'category', inverse: true, data: d.labels.map((_, i) => i), axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { ...names(c, width), interval: 0, formatter: (i) => d.labels[i].replace(/\s+/g, ' ') } },
        series: d.series.map((s) => ({ type: 'bar', name: d.files[s.file], data: s.shares, barMaxWidth: 12, barGap: '20%', itemStyle: { color: fileColor(c, s.file, d.files.length), borderRadius: [0, 4, 4, 0] } })),
      },
    }),
    bars: (d, c, width) => ({
      height: d.labels.length * (d.colors ? 24 : 30) + 40,
      option: {
        ...base(c),
        grid: { left: 8, right: 72, top: 8, bottom: 8, containLabel: true },
        xAxis: valueAxis(c, d.most),
        yAxis: { type: 'category', inverse: true, data: d.labels.map((_, i) => i), axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } },
          // The names of the intervals differ by their last word: a phone must not cut them.
          axisLabel: { ...names(c, width, d.colors ? 0.52 : 0.36), interval: 0, formatter: (i) => d.labels[i].replace(/\s+/g, ' ') } },
        series: [{
          type: 'bar', barMaxWidth: 18, itemStyle: { color: c.bar, borderRadius: [0, 4, 4, 0] },
          data: d.colors ? d.counts.map((value, i) => ({ value, itemStyle: { color: c[d.colors[i]] } })) : d.counts,
          label: { show: true, position: 'right', color: c.text2, fontFamily: c.mono, fontSize: 11, formatter: (e) => count(e.value) },
          tooltip: { formatter: (e) => esc(d.labels[e.dataIndex]) + '<br>' + esc(fill(T[d.unit], { count: count(e.value) })) },
        }],
      },
    }),
    stack: (d, c, width) => ({
      height: d.rows.length * 34 + (width < 480 ? 96 : 72),
      option: {
        ...base(c),
        legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 12, selectedMode: false, textStyle: { color: c.text2, fontSize: 12 } },
        grid: { left: 8, right: 24, top: width < 480 ? 56 : 32, bottom: 8, containLabel: true },
        xAxis: d.series[0].shares ? { ...valueAxis(c, 1), minInterval: 0, interval: 0.25, axisLabel: { ...small(c), formatter: (v) => Math.round(100 * v) + sign } } : valueAxis(c),
        yAxis: { type: 'category', inverse: true, data: d.rows.map((_, i) => i), axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { ...names(c, width), interval: 0, formatter: (i) => d.rows[i] } },
        // Shares, when given, so that files with fewer rows left read on the same scale.
        series: d.series.map((s) => ({
          type: 'bar', stack: 'all', name: s.name, barMaxWidth: 20, itemStyle: { color: c[s.color], borderColor: c.panel, borderWidth: 1 }, data: s.shares || s.counts,
          tooltip: { formatter: (e) => esc(d.rows[e.dataIndex]) + '<br>' + esc(s.shares ? fill(T.statusPart, { name: s.name, count: count(s.counts[e.dataIndex]), share: percent(s.shares[e.dataIndex]) }) : fill(T.newValues, { name: s.name, count: count(s.counts[e.dataIndex]) })) },
        })),
      },
    }),
    slices: (d, c) => {
      const counts = new Array(d.slices).fill(0);
      const ends = new Map();
      for (const [first, last, n] of d.points) { counts[(first - 1) / d.width] = n; ends.set((first - 1) / d.width, last); }
      return {
        height: 130,
        option: {
          ...base(c),
          grid: { left: 60, right: 16, top: 12, bottom: 28 },
          xAxis: { type: 'category', data: counts.map((_, i) => i), axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { ...small(c), hideOverlap: true, formatter: (i) => count(i * d.width + 1) } },
          yAxis: valueAxis(c, d.most),
          series: [{
            type: 'bar', barCategoryGap: '10%', barMaxWidth: 18, barMinHeight: 2, itemStyle: { color: c[d.series] },
            // A slice without a change is no mark, not a bar of the least height.
            data: counts.map((n) => n || null),
            tooltip: { formatter: (e) => esc(fill(T.records, { first: count(e.dataIndex * d.width + 1), last: count(ends.get(e.dataIndex)) })) + '<br>' + esc(fill(T[d.series], { count: count(e.value) })) },
          }],
        },
      };
    },
    histogram: (d, c) => {
      const most = d.widest || d.points[d.points.length - 1][0];
      const rows = new Array(most).fill(null);
      for (const [different, n] of d.points) rows[different - 1] = n;
      return {
        height: 240,
        option: {
          ...base(c),
          grid: { left: 60, right: 16, top: 24, bottom: 44 },
          xAxis: { type: 'category', data: rows.map((_, i) => i + 1), name: T.perRow, nameLocation: 'middle', nameGap: 28, nameTextStyle: { color: c.faint, fontSize: 11 }, axisTick: { show: false }, axisLine: { lineStyle: { color: c.line } }, axisLabel: { ...small(c), hideOverlap: true } },
          yAxis: valueAxis(c, d.most),
          series: [{
            type: 'bar', barMaxWidth: 36, barMinHeight: 2, itemStyle: { color: c.bar, borderRadius: [4, 4, 0, 0] }, data: rows,
            label: { show: most <= 12, position: 'top', color: c.text2, fontFamily: c.mono, fontSize: 11, formatter: (e) => count(e.value) },
            tooltip: { formatter: (e) => esc(fill(T.changes, { different: count(e.dataIndex + 1), count: count(e.value) })) },
          }],
        },
      };
    },
    map: (d, c, width, state) => {
      const share = state.measure !== 'count';
      const most = share ? d.most : Math.max(1, ...d.cells.map((cell) => cell[2]));
      const label = Math.min(260, Math.round(width * 0.36));
      const cell = (width - label - 24) / d.columns.length;
      const show = cell >= 52;
      const ink = (level) => (c.light ? (level < 0.65 ? '#1A1F36' : '#FFFFFF') : (level < 0.45 ? '#EEF0F7' : '#00051A'));
      return {
        height: d.rows.length * 28 + 170,
        option: {
          ...base(c),
          grid: { left: label + 12, right: 12, top: 104, bottom: 56 },
          xAxis: { type: 'category', position: 'top', data: d.columns.map((_, i) => i), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: c.text2, fontSize: 11, interval: 0, rotate: 50, width: 110, overflow: 'truncate', formatter: (i) => d.columns[i] }, splitArea: { show: false } },
          yAxis: { type: 'category', inverse: true, data: d.rows.map((_, i) => i), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { ...names(c, width), fontFamily: c.mono, fontSize: 11, interval: 0, formatter: (i) => d.rows[i] }, splitLine: { show: true, lineStyle: { color: c.line } } },
          visualMap: { type: 'continuous', dimension: 2, min: 0, max: most, calculable: false, orient: 'horizontal', left: 'center', bottom: 4, itemWidth: 12, itemHeight: 140, inRange: { color: c.scale }, text: [share ? (most === 1 ? '100' + sign : percent(most)) : count(most), '0'], textStyle: { color: c.faint, fontFamily: c.mono, fontSize: 10 } },
          series: [{
            type: 'heatmap', itemStyle: { borderColor: c.panel, borderWidth: 1 },
            data: d.cells.map(([x, y, n, part, of]) => {
              const value = share ? part : n;
              return { value: [x, y, value], n, part, of: of || 0, label: { show, color: ink(value / most), fontFamily: c.mono, fontSize: 10, formatter: () => (share ? (part > 0 && part < 0.01 ? '<1' + sign : Math.floor(100 * part) + sign) : count(n)) } };
            }),
            tooltip: { formatter: (e) => esc(d.rows[e.value[1]]) + '<br>' + esc(d.columns[e.value[0]]) + '<br>' + esc(fill(T[(d.texts || {})[e.value[0]] || d.text], { count: count(e.data.n), of: count(e.data.of), share: percent(e.data.part) })) },
          }],
        },
      };
    },
  };

  const charts = [...document.querySelectorAll('[data-chart]')].map((el) => {
    const d = data[el.dataset.chart];
    const state = {};
    const figure = el.closest('figure');
    figure.querySelector('[data-msg]').hidden = true;
    let chart = null;
    let last = 0;
    const draw = () => {
      last = el.clientWidth;
      const built = build[d.kind](d, palette(), last, state);
      el.style.height = built.height + 'px';
      if (chart) chart.dispose();
      chart = window.echarts.init(el, null, { renderer: 'svg' });
      chart.setOption(built.option);
    };
    const tools = document.querySelector('[data-tools-of="' + el.dataset.chart + '"]');
    if (tools) {
      tools.hidden = false;
      tools.querySelector('select').addEventListener('change', (e) => { state.measure = e.target.value; draw(); });
    }
    draw();
    if (window.ResizeObserver) new ResizeObserver(() => { if (el.clientWidth !== last) draw(); }).observe(el);
    return draw;
  });
  // The colours come from the CSS of the theme.
  new MutationObserver(() => charts.forEach((draw) => draw())).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
})();

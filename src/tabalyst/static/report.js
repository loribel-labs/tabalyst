// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.


(() => {
  const root = document.documentElement;
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => Array.from(c.querySelectorAll(s));
  /* The texts come from the page, in its language (window.TABALYST_TEXT, set before this script);
     a text holds %(name)s variables that fmt fills in. */
  const T = window.TABALYST_TEXT;
  const fmt = (text, vars) => text.replace(/%\((\w+)\)s/g, (m, k) => (k in vars ? vars[k] : m));

  /* theme: auto (system preference) -> light -> dark */
  const themeBtn = $('#theme-toggle');
  const modes = ['auto', 'light', 'dark'];
  const media = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
  const setMode = (m) => {
    root.dataset.themeMode = m;
    root.dataset.theme = m === 'auto' ? (media && media.matches ? 'light' : 'dark') : m;
    if (themeBtn) {
      const label = T.theme[m];
      themeBtn.setAttribute('aria-label', label);
      themeBtn.title = label;
      $$('[data-icon]', themeBtn).forEach((el) => { el.toggleAttribute('hidden', el.dataset.icon !== m); });
    }
  };
  setMode(root.dataset.themeMode || 'auto');
  media && media.addEventListener && media.addEventListener('change', () => {
    if (root.dataset.themeMode === 'auto') setMode('auto');
  });
  themeBtn && themeBtn.addEventListener('click', () => {
    const m = modes[(modes.indexOf(root.dataset.themeMode) + 1) % modes.length];
    setMode(m);
    try {
      if (m === 'auto') localStorage.removeItem('tabalyst-theme');
      else localStorage.setItem('tabalyst-theme', m);
    } catch (e) { /* storage unavailable */ }
  });

  /* print: show every section */
  $$('[data-print]').forEach((b) => b.addEventListener('click', () => window.print()));

  /* collapsible sections */
  $$('.collapse').forEach((b) => b.addEventListener('click', () => {
    const body = document.getElementById(b.getAttribute('aria-controls'));
    const open = b.getAttribute('aria-expanded') === 'true';
    b.setAttribute('aria-expanded', String(!open));
    b.setAttribute('aria-label', fmt(open ? T.expand : T.collapse, { name: b.dataset.name }));
    body.hidden = open;
  }));
  $$('.phead h2, .subhead .subh').forEach((h) => h.addEventListener('click', () => {
    const b = $('.collapse', h.closest('.phead, .subhead'));
    if (b) b.click();
  }));
  const openSection = (id) => {
    const p = document.getElementById(id);
    const b = p && $('.collapse', p);
    if (b && b.getAttribute('aria-expanded') === 'false') b.click();
  };
  $$('a[href^="#"]').forEach((a) => a.addEventListener('click', () => openSection(a.getAttribute('href').slice(1))));

  /* composition cards: a family opens all its columns, a type chip only its own */
  $$('.ctypes > li > details').forEach((d) => {
    const chips = $$('button.ct-chip', d);
    const show = (ct) => {
      chips.forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.ct === ct)));
      $$('.cf-cols > li', d).forEach((li) => { li.hidden = ct !== null && li.dataset.ct !== ct; });
    };
    chips.forEach((c) => c.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      const same = d.open && c.getAttribute('aria-pressed') === 'true';
      show(same ? null : c.dataset.ct);
      d.open = !same;
    }));
    $('summary', d).addEventListener('click', () => show(null));
  });

  /* navigation groups: fold and unfold, the folded ones kept between visits */
  const NAV_KEY = 'tabalyst-nav-folded';
  let folded = [];
  try { folded = JSON.parse(localStorage.getItem(NAV_KEY) || '[]'); } catch (e) { folded = []; }
  const foldGroup = (b, fold) => {
    b.setAttribute('aria-expanded', String(!fold));
    const body = document.getElementById(b.getAttribute('aria-controls'));
    if (body) body.hidden = fold;
  };
  $$('.nav-gt').forEach((b) => {
    if (folded.includes(b.dataset.key)) foldGroup(b, true);
    b.addEventListener('click', () => {
      const fold = b.getAttribute('aria-expanded') === 'true';
      $$('.nav-gt[data-key="' + b.dataset.key + '"]').forEach((other) => foldGroup(other, fold));
      folded = folded.filter((k) => k !== b.dataset.key).concat(fold ? [b.dataset.key] : []);
      try { localStorage.setItem(NAV_KEY, JSON.stringify(folded)); } catch (e) { /* storage unavailable */ }
    });
  });

  /* datasets: one view each, the selector shows one at a time */
  let links = [];
  let byId = {};
  let panels = [];
  const showDataset = (n) => {
    $$('.ds, .rep-nav').forEach((el) => { el.hidden = el.dataset.ds !== String(n); });
    const nav = $('.rep-nav[data-ds="' + n + '"]');
    const view = $('.ds[data-ds="' + n + '"]');
    links = nav ? $$('.rep-tab', nav) : [];
    byId = Object.fromEntries(links.map((a) => [a.getAttribute('href').slice(1), a]));
    panels = view ? $$('.panel', view) : [];
  };
  const dsSelect = $('#ds-select');
  dsSelect && dsSelect.addEventListener('change', () => { showDataset(dsSelect.value); window.scrollTo(0, 0); spy(); });

  /* scroll spy */
  const spy = () => {
    if (!panels.length) return;
    const y = window.innerHeight * 0.3;
    let cur = panels[0];
    for (const p of panels) if (p.getBoundingClientRect().top <= y) cur = p;
    if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4) cur = panels[panels.length - 1];
    links.forEach((a) => a.removeAttribute('aria-current'));
    const a = byId[cur.id];
    if (a) {
      a.setAttribute('aria-current', 'true');
      const nav = a.closest('.rep-nav');
      if (nav.scrollWidth > nav.clientWidth) {
        const l = a.offsetLeft - nav.offsetLeft;
        if (l < nav.scrollLeft || l + a.offsetWidth > nav.scrollLeft + nav.clientWidth) nav.scrollLeft = l - 16;
      }
    }
  };
  let ticking = false;
  window.addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(() => { spy(); ticking = false; }); } }, { passive: true });
  window.addEventListener('resize', spy);
  showDataset(dsSelect ? dsSelect.value : 0);
  spy();

  /* ===== interactive tables: sort + filter per column, hover popups ===== */
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const M = T.menu;
  const EDGE = 20; // minimum gap between a popup and the viewport edge
  const controllers = [];
  const resetAllBtn = $('#reset-all');
  const resetAllCount = $('#reset-all-count');
  const refreshGlobal = () => {
    const n = controllers.filter((c) => c.isActive()).length;
    if (!resetAllBtn) return;
    resetAllBtn.hidden = n === 0;
    resetAllCount.textContent = n ? String(n) : '';
    resetAllBtn.setAttribute('aria-label', fmt(T.resetAll[n > 1 ? 1 : 0], { count: n }));
  };

  const OPS = [
    ['equal', '='], ['greater', '>'], ['greaterOrEqual', '≥'],
    ['less', '<'], ['lessOrEqual', '≤'], ['between', '[··]'],
  ];
  /* Numbers are compared as the text the report wrote: an integer beyond 2^53
     is compared as a BigInt, so a large counter is never rounded silently. */
  const INTEGER = /^[+-]?\d+$/;
  const toNum = (t) => { const n = Number(t); return Number.isNaN(n) ? parseFloat(t) : n; };
  const numCmp = (x, y) => {
    x = String(x).trim(); y = String(y).trim();
    if ((x.length > 15 || y.length > 15) && INTEGER.test(x) && INTEGER.test(y)) {
      const a = BigInt(x), b = BigInt(y);
      return a < b ? -1 : a > b ? 1 : 0;
    }
    const a = toNum(x), b = toNum(y);
    return a < b ? -1 : a > b ? 1 : 0;
  };
  const numTest = (f) => (raw) => {
    const t = String(raw).trim();
    if (t === '' || !Number.isFinite(Number(t))) return false;
    const c = numCmp(t, f.as);
    switch (f.op) {
      case 'equal': return c === 0;
      case 'greater': return c > 0;
      case 'greaterOrEqual': return c >= 0;
      case 'less': return c < 0;
      case 'lessOrEqual': return c <= 0;
      default: return c >= 0 && numCmp(t, f.bs) <= 0;
    }
  };

  let openMenu = null;
  const closeMenu = () => {
    if (!openMenu) return;
    const { el, btn } = openMenu;
    el.remove();
    btn.setAttribute('aria-expanded', 'false');
    btn.closest('th').classList.remove('menu-open');
    openMenu = null;
  };
  document.addEventListener('pointerdown', (e) => {
    if (openMenu && !openMenu.el.contains(e.target) && !openMenu.btn.contains(e.target)) closeMenu();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && openMenu) { const b = openMenu.btn; closeMenu(); b.focus(); }
  });

  const placeMenu = (el, btn) => {
    if (el.dataset.dragged === 'true') return;
    const a = btn.getBoundingClientRect();
    const left = Math.max(EDGE, Math.min(a.right - el.offsetWidth, innerWidth - el.offsetWidth - EDGE));
    const below = a.bottom + 6;
    const top = below + el.offsetHeight <= innerHeight - EDGE ? below : a.top - el.offsetHeight - 6;
    el.style.left = left + 'px';
    el.style.top = Math.max(EDGE, Math.min(top, innerHeight - el.offsetHeight - EDGE)) + 'px';
  };
  document.addEventListener('scroll', () => { if (openMenu) placeMenu(openMenu.el, openMenu.btn); }, { capture: true, passive: true });
  window.addEventListener('resize', () => { if (openMenu) placeMenu(openMenu.el, openMenu.btn); });

  const makeDraggable = (el, handle) => {
    handle.addEventListener('pointerdown', (ev) => {
      if (ev.button !== 0 || ev.target.closest('button')) return;
      const r = el.getBoundingClientRect();
      const ox = ev.clientX - r.left, oy = ev.clientY - r.top;
      el.dataset.dragged = 'true';
      handle.setPointerCapture(ev.pointerId);
      const move = (p) => {
        el.style.left = Math.max(12, Math.min(p.clientX - ox, innerWidth - el.offsetWidth - 12)) + 'px';
        el.style.top = Math.max(12, Math.min(p.clientY - oy, innerHeight - el.offsetHeight - 12)) + 'px';
      };
      const stop = (p) => { move(p); handle.removeEventListener('pointermove', move); handle.removeEventListener('pointerup', stop); handle.removeEventListener('pointercancel', stop); };
      handle.addEventListener('pointermove', move);
      handle.addEventListener('pointerup', stop);
      handle.addEventListener('pointercancel', stop);
      ev.preventDefault();
    });
  };

  const makeTable = (table, extra) => {
    const heads = $$('thead th', table);
    const tbody = table.tBodies[0];
    const rows = Array.from(tbody.rows);
    rows.forEach((r, i) => { r.dataset.i = i; });
    const noun = table.dataset.noun;
    const live = document.getElementById(table.id + '-live');
    const resetBtns = $$('[data-reset="' + table.id + '"]');
    const filters = new Map();
    let sort = null;
    const cellVal = (r, idx) => { const c = r.cells[idx]; return c.dataset.v !== undefined ? c.dataset.v : c.textContent.trim(); };
    /* a cell may carry a code to filter on (data-v), the words to show (data-l) and a key to sort on (data-s) */
    const cellLab = (r, idx) => { const c = r.cells[idx]; return c.dataset.l !== undefined ? c.dataset.l : cellVal(r, idx); };
    const cellKey = (r, idx) => { const c = r.cells[idx]; return c.dataset.s !== undefined ? c.dataset.s : cellLab(r, idx); };
    /* paged tables show pageSize rows at a time; filters and sorting see every row */
    const pageSize = Number(table.dataset.pageSize) || 0;
    const more = document.querySelector('[data-more="' + table.id + '"]');
    let limit = pageSize;

    const ctrl = {
      extraActive: () => (extra ? extra.active() : false),
      isActive: () => filters.size > 0 || sort !== null || ctrl.extraActive(),
      apply() {
        let visible = 0;
        rows.forEach((r) => {
          let ok = extra ? extra.test(r) : true;
          if (ok) for (const [idx, f] of filters) { if (!f.test(cellVal(r, idx))) { ok = false; break; } }
          r.dataset.f = ok ? '' : '1';
          r.hidden = !ok;
          if (ok) visible++;
        });
        let order = rows.slice();
        if (sort) {
          const num = heads[sort.idx].dataset.kind === 'num';
          const key = (r) => { const v = cellKey(r, sort.idx); return num ? (v === '' ? null : v) : v.toLowerCase(); };
          order.sort((a, b) => {
            const x = key(a), y = key(b);
            if (x === null && y === null) return a.dataset.i - b.dataset.i;
            if (x === null) return 1;            // empty values always last
            if (y === null) return -1;
            const c = num ? numCmp(x, y) : x.localeCompare(y, undefined, { numeric: true });
            return (sort.dir === 'asc' ? c : -c) || a.dataset.i - b.dataset.i;
          });
        }
        order.forEach((r) => tbody.appendChild(r));
        let shown = visible;
        if (pageSize) {
          shown = Math.min(limit, visible);
          let n = 0;
          order.forEach((r) => { if (r.dataset.f !== '1') r.hidden = n++ >= limit; });
          if (more) more.hidden = visible <= limit;
        }
        heads.forEach((th, idx) => {
          const s = $('.hb-s', th), f = $('.hb-f', th);
          if (!s) return;
          const sorted = sort && sort.idx === idx;
          s.classList.toggle('on', !!sorted);
          s.dataset.dir = sorted ? sort.dir : '';
          if (sorted) th.setAttribute('aria-sort', sort.dir === 'asc' ? 'ascending' : 'descending'); else th.removeAttribute('aria-sort');
          s.setAttribute('aria-label', fmt(sorted ? (sort.dir === 'asc' ? T.sortAscending : T.sortDescending) : T.sortBy, { label: th.dataset.label }));
          f.classList.toggle('on', filters.has(idx));
          th.classList.toggle('filtered', filters.has(idx));
          f.setAttribute('aria-label', fmt(filters.has(idx) ? T.filterActive : T.filterBy, { label: th.dataset.label }));
        });
        if (live) live.textContent = (shown < visible ? fmt(T.shown, { shown }) : '') + fmt(T.live[noun], { visible, total: rows.length });
        resetBtns.forEach((b) => { b.hidden = !ctrl.isActive(); });
        refreshGlobal();
      },
      reset() {
        filters.clear(); sort = null; limit = pageSize;
        if (extra) extra.reset();
        if (openMenu && table.contains(openMenu.btn)) closeMenu();
        ctrl.apply();
      },
    };

    const buildList = (idx, th, body, setTitleClear) => {
      const counts = new Map();
      const words = new Map();
      /* a value takes the attention colour in the menu only where its pill has it in the table
         (the Data preview shows a mixed type as a neutral pill, CA-1) */
      const attn = new Set();
      rows.forEach((r) => { const v = cellVal(r, idx); counts.set(v, (counts.get(v) || 0) + 1); words.set(v, cellLab(r, idx)); if (r.cells[idx].querySelector('.pill.attn')) attn.add(v); });
      const values = Array.from(counts.keys());
      const cur = filters.get(idx);
      const selected = new Set(cur ? cur.values : values);
      const pillLike = th.dataset.pill === '1';
      body.innerHTML =
        '<input type="search" class="fm-search" placeholder="' + esc(M.search) + '" aria-label="' + esc(M.searchValues) + '" autocomplete="off">' +
        '<div class="fm-ctl"><button type="button" data-all>' + esc(M.selectAll) + '</button><button type="button" data-none>' + esc(M.selectNone) + '</button></div>' +
        '<div class="fm-list" role="group" aria-label="' + esc(M.values) + '">' +
        values.map((v) => {
          const lab = pillLike ? '<span class="pill' + (attn.has(v) ? ' attn' : '') + '">' + esc(words.get(v).replace(/_/g, ' ')) + '</span>' : '<span class="fm-v">' + esc(v === '' ? M.empty : words.get(v)) + '</span>';
          return '<button type="button" role="checkbox" class="fm-opt" data-v="' + esc(v) + '" aria-checked="' + selected.has(v) + '"><i aria-hidden="true"></i>' + lab + '<small>(' + counts.get(v) + ')</small></button>';
        }).join('') + '</div>';
      const opts = $$('.fm-opt', body);
      const commit = () => {
        const sel = opts.filter((o) => o.getAttribute('aria-checked') === 'true').map((o) => o.dataset.v);
        if (sel.length === values.length) filters.delete(idx);
        else { const set = new Set(sel); filters.set(idx, { values: sel, test: (v) => set.has(v) }); }
        setTitleClear(filters.has(idx));
        ctrl.apply();
      };
      opts.forEach((o) => o.addEventListener('click', () => { o.setAttribute('aria-checked', String(o.getAttribute('aria-checked') !== 'true')); commit(); }));
      $('[data-all]', body).addEventListener('click', () => { opts.forEach((o) => { if (!o.hidden) o.setAttribute('aria-checked', 'true'); }); commit(); });
      $('[data-none]', body).addEventListener('click', () => { opts.forEach((o) => { if (!o.hidden) o.setAttribute('aria-checked', 'false'); }); commit(); });
      $('.fm-search', body).addEventListener('input', (e) => {
        const q = e.target.value.trim().toLowerCase();
        opts.forEach((o) => { o.hidden = q !== '' && !(o.dataset.v + ' ' + o.textContent).toLowerCase().includes(q); });
      });
    };

    const buildNum = (idx, th, body, setTitleClear) => {
      const cur = filters.get(idx) || { op: 'greater', a: NaN, b: NaN };
      let op = cur.op;
      body.innerHTML =
        '<div class="fm-ops" role="group" aria-label="' + esc(M.comparison) + '">' +
        OPS.map(([v, s]) => '<button type="button" data-op="' + v + '" title="' + esc(T.operators[v]) + '" aria-label="' + esc(T.operators[v]) + '">' + s + '</button>').join('') +
        '</div><div class="fm-fields"><input type="number" step="any" autocomplete="off" class="fm-a"><input type="number" step="any" autocomplete="off" class="fm-b" placeholder="' + esc(M.maximum) + '" aria-label="' + esc(M.maximumInclusive) + '"></div>' +
        '<div class="fm-err" aria-live="polite" hidden></div>';
      const a = $('.fm-a', body), b = $('.fm-b', body), err = $('.fm-err', body);
      if (cur.as !== undefined) a.value = cur.as;
      if (cur.bs !== undefined) b.value = cur.bs;
      const update = () => {
        const between = op === 'between';
        b.hidden = !between;
        a.placeholder = between ? M.minimum : M.value;
        a.setAttribute('aria-label', between ? M.minimumInclusive : M.value);
        $$('[data-op]', body).forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.op === op)));
        const lo = a.valueAsNumber, hi = b.valueAsNumber;
        const reversed = between && Number.isFinite(lo) && Number.isFinite(hi) && lo > hi;
        err.hidden = !reversed;
        err.textContent = reversed ? M.reversed : '';
        a.setAttribute('aria-invalid', String(reversed)); b.setAttribute('aria-invalid', String(reversed));
        const active = Number.isFinite(lo) && (!between || Number.isFinite(hi)) && !reversed;
        if (active) { const f = { op, a: lo, b: hi, as: a.value, bs: b.value }; f.test = numTest(f); filters.set(idx, f); } else filters.delete(idx);
        setTitleClear(filters.has(idx));
        ctrl.apply();
      };
      $$('[data-op]', body).forEach((x) => x.addEventListener('click', () => { op = x.dataset.op; update(); }));
      [a, b].forEach((x) => x.addEventListener('input', update));
      $$('[data-op]', body).forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.op === op)));
      b.hidden = op !== 'between';
      a.placeholder = op === 'between' ? M.minimum : M.value;
      a.setAttribute('aria-label', op === 'between' ? M.minimumInclusive : M.value);
    };

    const buildText = (idx, th, body, setTitleClear) => {
      const cur = filters.get(idx);
      body.innerHTML = '<input type="search" class="fm-search" placeholder="' + esc(M.value) + '" aria-label="' + esc(M.containing) + '" autocomplete="off">';
      const inp = $('input', body);
      if (cur) inp.value = cur.q;
      inp.addEventListener('input', () => {
        const q = inp.value.trim().toLowerCase();
        if (q) filters.set(idx, { q: inp.value, test: (v) => v.toLowerCase().includes(q) }); else filters.delete(idx);
        setTitleClear(filters.has(idx));
        ctrl.apply();
      });
    };

    heads.forEach((th, idx) => {
      const sBtn = $('.hb-s', th), fBtn = $('.hb-f', th);
      if (!sBtn) return;
      sBtn.addEventListener('click', () => {
        if (!sort || sort.idx !== idx) sort = { idx, dir: 'asc' };
        else if (sort.dir === 'asc') sort.dir = 'desc';
        else sort = null;
        ctrl.apply();
      });
      fBtn.addEventListener('click', () => {
        const same = openMenu && openMenu.btn === fBtn;
        closeMenu();
        if (same) return;
        const kind = th.dataset.kind;
        const el = document.createElement('div');
        el.className = 'fmenu';
        el.setAttribute('role', 'dialog');
        el.setAttribute('aria-label', fmt(T.filterBy, { label: th.dataset.label }));
        el.innerHTML =
          '<div class="fm-handle" title="' + esc(M.drag) + '"><span>' + esc(M.move) + '</span><button type="button" class="fm-close" aria-label="' + esc(M.closeFilter) + '" title="' + esc(M.closeFilter) + '">×</button></div>' +
          '<div class="fm-in"><div class="fm-top"><span class="fm-title">' + esc(th.dataset.label) + '</span>' +
          '<button type="button" class="fm-clear" hidden>' + esc(M.clear) + '</button></div><div class="fm-body"></div></div>';
        document.body.appendChild(el);
        const body = $('.fm-body', el), clear = $('.fm-clear', el);
        const setTitleClear = (on) => { clear.hidden = !on; };
        const build = () => {
          if (kind === 'list') buildList(idx, th, body, setTitleClear);
          else if (kind === 'num') buildNum(idx, th, body, setTitleClear);
          else buildText(idx, th, body, setTitleClear);
          setTitleClear(filters.has(idx));
        };
        build();
        clear.addEventListener('click', () => { filters.delete(idx); build(); ctrl.apply(); });
        $('.fm-close', el).addEventListener('click', () => { closeMenu(); fBtn.focus(); });
        makeDraggable(el, $('.fm-handle', el));
        fBtn.setAttribute('aria-expanded', 'true');
        th.classList.add('menu-open');
        openMenu = { el, btn: fBtn };
        placeMenu(el, fBtn);
        const first = $('input:not([hidden]), .fm-ops button[aria-pressed="true"]', el);
        if (first) first.focus({ preventScroll: true });
      });
    });

    resetBtns.forEach((b) => b.addEventListener('click', () => ctrl.reset()));
    if (more) more.addEventListener('click', () => {
      limit += pageSize;
      ctrl.apply();
      // the button hides itself once everything is shown: keep the keyboard in the table
      if (more.hidden) { const box = table.closest('.tscroll'); if (box) box.focus({ preventScroll: true }); }
    });
    controllers.push(ctrl);
    if (pageSize) ctrl.apply();
    return ctrl;
  };

  /* toolbar controls of a table: name search box and segmented filters (rows carry data-name / data-flags) */
  const toolbarExtra = (id) => {
    const search = $('[data-search="' + id + '"]');
    /* a segment opens on the button the page marks pressed, and Reset comes back to it */
    const segs = $$('[data-seg="' + id + '"]').map((g) => {
      const btns = $$('button', g);
      const pressed = btns.find((b) => b.getAttribute('aria-pressed') === 'true');
      const start = pressed ? pressed.dataset.mode : 'all';
      return { btns, mode: start, start };
    });
    if (!search && !segs.length) return null;
    return {
      segs,
      search,
      active: () => (search && search.value.trim() !== '') || segs.some((s) => s.mode !== s.start),
      test: (r) => {
        const q = search ? search.value.trim().toLowerCase() : '';
        const name = r.dataset.name !== undefined ? r.dataset.name : cellVal0(r);
        if (q && !name.includes(q)) return false;
        const flags = (r.dataset.flags || '').split(' ');
        return segs.every((s) => s.mode === 'all' || flags.includes(s.mode));
      },
      reset: () => {
        if (search) search.value = '';
        segs.forEach((s) => { s.mode = s.start; s.btns.forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.mode === s.start))); });
      },
    };
  };
  const cellVal0 = (r) => { const c = r.cells[0]; return (c.dataset.v !== undefined ? c.dataset.v : c.textContent.trim()).toLowerCase(); };
  $$('table[data-table]').forEach((t) => {
    const extra = toolbarExtra(t.id);
    const c = makeTable(t, extra);
    if (!extra) return;
    extra.search && extra.search.addEventListener('input', () => c.apply());
    if (extra.segs.some((s) => s.start !== 'all')) c.apply();
    extra.segs.forEach((s) => s.btns.forEach((b) => b.addEventListener('click', () => {
      s.mode = b.dataset.mode;
      s.btns.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      c.apply();
    })));
  });
  resetAllBtn && resetAllBtn.addEventListener('click', () => controllers.forEach((c) => { if (c.isActive()) c.reset(); }));
  refreshGlobal();

  /* pinned name column: show its edge only while the table is scrolled sideways */
  $$('.tscroll').forEach((w) => {
    const upd = () => w.classList.toggle('is-scrolled', w.scrollLeft > 0);
    w.addEventListener('scroll', upd, { passive: true });
    upd();
  });

  /* hover / focus popups (values, lengths, formats) */
  let tipCell = null;
  const hideTip = () => {
    if (!tipCell) return;
    const t = $('.tip', tipCell);
    if (t) t.classList.remove('show');
    tipCell = null;
  };
  const showTip = (cell) => {
    const tip = $('.tip', cell);
    if (!tip) return;
    if (tipCell && tipCell !== cell) hideTip();
    tip.classList.add('show');
    tipCell = cell;
    const a = cell.getBoundingClientRect();
    const w = tip.offsetWidth, h = tip.offsetHeight;
    const overlap = 6; // small bridge so the pointer can move from the cell into the popup
    // align on the cell, shift left when it would come closer than EDGE px to the right edge
    let left = a.left;
    if (left + w > innerWidth - EDGE) left = innerWidth - EDGE - w;
    left = Math.max(EDGE, left);
    const below = a.bottom - overlap;
    let top = below + h <= innerHeight - EDGE ? below : a.top - h + overlap;
    top = Math.max(EDGE, Math.min(top, innerHeight - EDGE - h));
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
    tipRect = a;
  };
  $$('td.ex').forEach((cell) => {
    cell.addEventListener('pointerenter', (e) => { if (e.pointerType !== 'touch') showTip(cell); });
    cell.addEventListener('pointerleave', () => { if (tipCell === cell) hideTip(); if (document.activeElement === cell) cell.blur(); });
    cell.addEventListener('focus', () => { if (cell.matches(':focus-visible')) showTip(cell); });
    cell.addEventListener('blur', () => { if (tipCell === cell) hideTip(); });
    cell.addEventListener('click', () => { if (tipCell === cell) hideTip(); else showTip(cell); });
  });
  // a popup never stays on screen once the page or a table moves
  let tipRect = null;
  const onMove = (e) => {
    if (!tipCell || (e && e.target instanceof Element && e.target.closest('.tip'))) return;
    requestAnimationFrame(() => {
      if (!tipCell || !tipRect) return;
      const r = tipCell.getBoundingClientRect();
      if (Math.abs(r.top - tipRect.top) > 1 || Math.abs(r.left - tipRect.left) > 1) hideTip();
    });
  };
  document.addEventListener('scroll', onMove, { capture: true, passive: true });
  window.addEventListener('resize', () => hideTip());
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hideTip(); });
  document.addEventListener('pointerdown', (e) => { if (tipCell && !tipCell.contains(e.target)) hideTip(); });

  /* popovers: the columns and details behind a figure. The page holds one dialog; a button with
     data-pop names the <template> whose content fills it when it opens (contract 20.6), so the
     previews of a table are not in the DOM until asked for. Escape, a click outside, the Close
     button or the button again closes it, and the focus goes back to the button. Tab past either
     end of the dialog closes it and carries on from the button, since the dialog sits at the end
     of the body and would otherwise lead the focus out of the page. Nothing depends on hover, so
     touch and keyboard reach it. */
  const FOCUSABLE = 'a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex="-1"])';
  const dialog = document.getElementById('pop');
  let openPop = null;
  const placePop = (panel, btn) => {
    const a = btn.getBoundingClientRect();
    const left = Math.max(EDGE / 2, Math.min(a.left, innerWidth - panel.offsetWidth - EDGE / 2));
    const below = a.bottom + 8;
    const top = below + panel.offsetHeight <= innerHeight - EDGE / 2 ? below : a.top - panel.offsetHeight - 8;
    panel.style.left = left + 'px';
    panel.style.top = Math.max(EDGE / 2, Math.min(top, innerHeight - panel.offsetHeight - EDGE / 2)) + 'px';
  };
  const closePop = (focusBack) => {
    if (!openPop) return;
    const { panel, btn } = openPop;
    panel.hidden = true;
    panel.replaceChildren();
    panel.removeAttribute('aria-label');
    btn.setAttribute('aria-expanded', 'false');
    openPop = null;
    if (focusBack) btn.focus();
  };
  if (dialog) $$('[data-pop]').forEach((btn) => btn.addEventListener('click', () => {
    const source = document.getElementById(btn.getAttribute('data-pop'));
    if (!source) return;
    const same = openPop && openPop.btn === btn;
    closePop(false);
    if (same) return;
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'pop-x';
    close.textContent = T.close;
    close.addEventListener('click', () => closePop(true));
    dialog.replaceChildren(close, source.content.cloneNode(true));
    dialog.setAttribute('aria-label', source.dataset.label || '');
    dialog.scrollTop = 0;
    dialog.hidden = false;
    dialog.tabIndex = -1;
    btn.setAttribute('aria-expanded', 'true');
    openPop = { panel: dialog, btn };
    placePop(dialog, btn);
    dialog.focus({ preventScroll: true });
  }));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { closePop(true); return; }
    if (e.key !== 'Tab' || !openPop || !openPop.panel.contains(document.activeElement)) return;
    const items = $$(FOCUSABLE, openPop.panel).filter((el) => el.offsetParent !== null);
    const edge = e.shiftKey ? [openPop.panel, items[0]] : [items[items.length - 1]];
    // the focus lands on the button before the browser moves it, so the default action goes on from there
    if (!items.length || edge.includes(document.activeElement)) closePop(true);
  });
  document.addEventListener('pointerdown', (e) => {
    if (openPop && !openPop.panel.contains(e.target) && !openPop.btn.contains(e.target)) closePop(false);
  });
  document.addEventListener('scroll', (e) => {
    if (openPop && !openPop.panel.contains(e.target)) placePop(openPop.panel, openPop.btn);
  }, { capture: true, passive: true });
  window.addEventListener('resize', () => { if (openPop) placePop(openPop.panel, openPop.btn); });
  window.addEventListener('beforeprint', () => closePop(false));

  /* overview balance: the lists of the findings card and of the kinds show at least the rows the
     markup gives them, then as many more as fit under the height of Column types, so that the three
     blocks end together. The rest stays behind the "+ N" button or in the Findings section. */
  const balance = () => {
    const grid = document.querySelector('.ov-grid');
    const types = grid && grid.querySelector('.types');
    if (!types) return;
    const lists = $$('[data-fit]', grid);
    lists.forEach((list) => $$('.ov-x', list).forEach((li) => li.classList.remove('ov-on')));
    grid.style.alignItems = 'start';
    const room = types.offsetHeight;
    lists.forEach((list) => {
      const card = list.closest('.rcard, .focus');
      const extra = $$('.ov-x', list);
      let shown = 0;
      if (room > 0 && !grid.closest('[hidden]')) {
        for (const li of extra) {
          li.classList.add('ov-on');
          if (card.offsetHeight > room) { li.classList.remove('ov-on'); break; }
          shown += 1;
        }
      }
      const rest = extra.length - shown;
      const more = card.querySelector('.fk-more');
      if (more) { more.hidden = rest === 0; more.querySelector('[data-n]').textContent = rest; }
      const text = card.querySelector('[data-rest-text]');
      if (text) { text.hidden = rest === 0; text.querySelector('[data-n]').textContent = rest; }
    });
    grid.style.alignItems = '';
  };
  let balancing = 0;
  const rebalance = () => { cancelAnimationFrame(balancing); balancing = requestAnimationFrame(balance); };
  window.addEventListener('load', rebalance);
  // A width change, a panel opened again or a dataset shown are all a change of the grid.
  const ovGrid = document.querySelector('.ov-grid');
  if (ovGrid && window.ResizeObserver) new ResizeObserver(rebalance).observe(ovGrid);
  else window.addEventListener('resize', rebalance);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(rebalance);
  balance();

  /* copy hash */
  $$('[data-copy]').forEach((b) => b.addEventListener('click', async () => {
    const text = b.dataset.copy;
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch (e) {
      const t = document.createElement('textarea');
      t.value = text; document.body.appendChild(t); t.select();
      try { ok = document.execCommand('copy'); } catch (e2) { ok = false; }
      t.remove();
    }
    const label = b.textContent;
    b.textContent = ok ? T.copied : T.selectToCopy;
    setTimeout(() => { b.textContent = label; }, 2200);
  }));

  /* print: temporarily open collapsed sections */
  window.addEventListener('beforeprint', () => $$('.pbody[hidden]').forEach((b) => { b.dataset.wasHidden = '1'; b.hidden = false; }));
  window.addEventListener('afterprint', () => $$('.pbody[data-was-hidden]').forEach((b) => { b.hidden = true; delete b.dataset.wasHidden; }));
  /* the folded groups of a column page are open on paper, then back as the reader left them */
  window.addEventListener('beforeprint', () => $$('details.dsc:not([open])').forEach((d) => { d.dataset.wasClosed = '1'; d.open = true; }));
  window.addEventListener('afterprint', () => $$('details.dsc[data-was-closed]').forEach((d) => { d.open = false; delete d.dataset.wasClosed; }));
})();

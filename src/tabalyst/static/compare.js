// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Sorts and filters the tables of the columns of a comparison. It computes nothing:
   every figure is in the page, and the page reads without it. Its words come from the page.
   Each column is a tbody, so that its detail follows it. */
(() => {
  'use strict';
  const lang = document.documentElement.lang;
  const locale = lang === 'fr' ? 'fr-FR' : 'en-US';
  const text = new Intl.Collator(locale, { numeric: true, sensitivity: 'base' });

  const enhance = tools => {
    const table = document.getElementById(tools.dataset.table);
    if (!table) return;
    const bodies = [...table.tBodies];
    const name = tools.querySelector('[data-filter="name"]');
    // A select keeps the columns that have its value in the list of the same name.
    const lists = [...tools.querySelectorAll('select[data-filter]')];
    const measure = tools.querySelector('[data-measure-filter]');
    const shown = tools.querySelector('[data-shown-count]');
    const heads = [...table.querySelectorAll('th[data-sort]')];

    const filter = () => {
      const wanted = name.value.trim().toLowerCase();
      let count = 0;
      for (const body of bodies) {
        const visible = body.dataset.name.toLowerCase().includes(wanted) && lists.every(list =>
          !list.value || body.dataset[list.dataset.filter].split(' ').includes(list.value));
        body.hidden = !visible;
        if (visible) count += 1;
      }
      shown.textContent = tools.dataset.shown.replace('%(visible)s', count.toLocaleString(locale))
        .replace('%(total)s', bodies.length.toLocaleString(locale));
    };

    const sort = head => {
      const key = head.dataset.sort;
      const numeric = head.classList.contains('num');
      const current = head.getAttribute('aria-sort');
      // The first click on a figure shows the largest first.
      const direction = current ? (current === 'ascending' ? 'descending' : 'ascending')
        : (numeric ? 'descending' : 'ascending');
      const sign = direction === 'ascending' ? 1 : -1;
      for (const other of heads) other.removeAttribute('aria-sort');
      head.setAttribute('aria-sort', direction);
      const compare = (a, b) => sign * (numeric
        ? Number(a.dataset[key]) - Number(b.dataset[key])
        : text.compare(a.dataset[key], b.dataset[key]))
        || Number(a.dataset.position) - Number(b.dataset.position);
      for (const body of [...bodies].sort(compare)) table.append(body);
    };

    for (const head of heads) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'sorter';
      button.append(...head.childNodes);
      head.append(button);
      button.addEventListener('click', () => sort(head));
    }
    name.addEventListener('input', filter);
    for (const list of lists) list.addEventListener('change', filter);
    if (measure) {
      const cells = [...table.querySelectorAll('[data-measure]')];
      measure.addEventListener('change', () => {
        for (const cell of cells) cell.hidden = Boolean(measure.value) && cell.dataset.measure !== measure.value;
      });
    }
    tools.hidden = false;
    filter();
  };
  for (const tools of document.querySelectorAll('.tools[data-table]')) enhance(tools);
})();

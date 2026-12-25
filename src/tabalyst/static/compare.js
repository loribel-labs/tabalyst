// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Sorts and filters the table of the columns of a comparison. It computes nothing:
   every figure is in the page, and the page reads without it. Each column is a tbody,
   so that its detail follows it. */
(() => {
  'use strict';
  const table = document.getElementById('columns-table');
  if (!table) return;
  const bodies = [...table.tBodies];
  const name = document.getElementById('columns-name');
  const nature = document.getElementById('columns-nature');
  const shown = document.getElementById('columns-shown');
  const heads = [...table.querySelectorAll('th[data-sort]')];
  const text = new Intl.Collator('en', { numeric: true, sensitivity: 'base' });

  const filter = () => {
    const wanted = name.value.trim().toLowerCase();
    let count = 0;
    for (const body of bodies) {
      const visible = body.dataset.name.toLowerCase().includes(wanted) &&
        (!nature.value || body.dataset.natures.split(' ').includes(nature.value));
      body.hidden = !visible;
      if (visible) count += 1;
    }
    shown.textContent = count + ' of ' + bodies.length + ' columns';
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
  nature.addEventListener('change', filter);
  document.getElementById('columns-tools').hidden = false;
  filter();
})();

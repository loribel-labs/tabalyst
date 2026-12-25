// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Filters the rows of the rows page of a comparison by section and by text. The page
   reads without it. */
(() => {
  'use strict';
  const tools = document.getElementById('rows-tools');
  if (!tools) return;
  const text = document.getElementById('rows-text');
  const kind = document.getElementById('rows-kind');
  const shown = document.getElementById('rows-shown');
  const panels = [...document.querySelectorAll('.panel[id]')];
  const units = panels.map((panel) =>
    [...panel.querySelectorAll('[data-row]')].map((el) => ({ el, text: el.textContent.toLowerCase() })));

  const filter = () => {
    const wanted = text.value.trim().toLowerCase();
    let count = 0;
    let total = 0;
    panels.forEach((panel, at) => {
      panel.hidden = Boolean(kind.value) && panel.id !== kind.value;
      if (panel.hidden) return;
      for (const unit of units[at]) {
        const visible = unit.text.includes(wanted);
        unit.el.hidden = !visible;
        total += 1;
        if (visible) count += 1;
      }
    });
    shown.textContent = tools.dataset.shown.replace('%(count)s', count.toLocaleString('en-US')).replace('%(total)s', total.toLocaleString('en-US'));
  };
  text.addEventListener('input', filter);
  kind.addEventListener('change', filter);
  tools.hidden = false;
  filter();
})();

// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Filters the rows of the rows page of a comparison by file, by kind, by status and by text. The page
   reads without it. Its words come from the page. */
(() => {
  'use strict';
  const tools = document.getElementById('rows-tools');
  if (!tools) return;
  const text = document.getElementById('rows-text');
  const kind = document.getElementById('rows-kind');
  // Only the page of several files has it.
  const file = document.getElementById('rows-file');
  // Only the pages with a starting file have it.
  const status = document.getElementById('rows-status');
  const shown = document.getElementById('rows-shown');
  const panels = [...document.querySelectorAll('.panel[data-kind]')];
  const units = panels.map((panel) =>
    [...panel.querySelectorAll('[data-row]')].map((el) => ({ el, text: el.textContent.toLowerCase(), statuses: (el.dataset.statuses || '').split(' ') })));

  const locale = document.documentElement.lang === 'fr' ? 'fr-FR' : 'en-US';

  const filter = () => {
    const wanted = text.value.trim().toLowerCase();
    let count = 0;
    let total = 0;
    panels.forEach((panel, at) => {
      panel.hidden = (Boolean(kind.value) && panel.dataset.kind !== kind.value) ||
        (Boolean(file && file.value) && panel.dataset.file !== file.value);
      if (panel.hidden) return;
      for (const unit of units[at]) {
        const visible = unit.text.includes(wanted) &&
          (!status || !status.value || unit.statuses.includes(status.value));
        unit.el.hidden = !visible;
        total += 1;
        if (visible) count += 1;
      }
    });
    shown.textContent = tools.dataset.shown.replace('%(count)s', count.toLocaleString(locale)).replace('%(total)s', total.toLocaleString(locale));
  };
  text.addEventListener('input', filter);
  kind.addEventListener('change', filter);
  if (file) file.addEventListener('change', filter);
  if (status) status.addEventListener('change', filter);
  tools.hidden = false;
  filter();
})();

// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* Keeps the examples of one status, among those with the three values. The page reads
   without it. */
(() => {
  'use strict';
  const select = document.querySelector('[data-status-filter]');
  if (!select) return;
  const blocks = [...document.querySelectorAll('[data-examples]')].map(block =>
    ({ block, rows: [...block.querySelectorAll('tr[data-status]')] }));
  select.addEventListener('change', () => {
    for (const { block, rows } of blocks) {
      let count = 0;
      for (const row of rows) {
        row.hidden = Boolean(select.value) && row.dataset.status !== select.value;
        if (!row.hidden) count += 1;
      }
      block.hidden = !count;
    }
  });
  const tools = select.closest('[data-examples-tools]');
  if (tools) tools.hidden = false;
})();

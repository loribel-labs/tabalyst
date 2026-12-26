// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

/* The sidebar of the pages of a comparison: the theme, the printing and the section
   being read, as report.js does for the report. Its words come from the page. */
(() => {
  'use strict';
  const root = document.documentElement;
  const nav = document.querySelector('.cp-side .rep-nav');
  if (!nav) return;

  const button = document.getElementById('theme-toggle');
  const modes = ['auto', 'light', 'dark'];
  const media = window.matchMedia('(prefers-color-scheme: light)');
  const setMode = (mode) => {
    const theme = mode === 'auto' ? (media.matches ? 'light' : 'dark') : mode;
    root.dataset.themeMode = mode;
    // The charts are drawn again at each change of the attribute, even to the same value.
    if (root.dataset.theme !== theme) root.dataset.theme = theme;
    button.title = button.dataset[mode];
    button.setAttribute('aria-label', button.title);
    button.querySelectorAll('[data-icon]').forEach((icon) => icon.toggleAttribute('hidden', icon.dataset.icon !== mode));
  };
  setMode(root.dataset.themeMode || 'auto');
  media.addEventListener('change', () => { if (root.dataset.themeMode === 'auto') setMode('auto'); });
  button.addEventListener('click', () => {
    const mode = modes[(modes.indexOf(root.dataset.themeMode) + 1) % modes.length];
    setMode(mode);
    try {
      if (mode === 'auto') localStorage.removeItem('tabalyst-theme');
      else localStorage.setItem('tabalyst-theme', mode);
    } catch (e) { /* storage unavailable */ }
  });
  document.querySelector('.cp-side [data-print]').addEventListener('click', () => window.print());

  const links = [...nav.querySelectorAll('a[href^="#"]:not([aria-current])')];
  const panels = links.map((link) => document.getElementById(link.getAttribute('href').slice(1)));
  const reveal = (link) => {
    const box = nav.getBoundingClientRect();
    const at = link.getBoundingClientRect();
    if (at.left < box.left || at.right > box.right) nav.scrollLeft += at.left - box.left - 16;
    if (at.top < box.top || at.bottom > box.bottom) nav.scrollTop += at.top - box.top - box.height / 2;
  };
  // The rows of a file, among several, are folded.
  links.forEach((link, at) => link.addEventListener('click', () => { if (panels[at].matches('details')) panels[at].open = true; }));
  let current = null;
  const spy = () => {
    // The filter of the rows page hides panels, and their links with them.
    const shown = panels.map((panel, at) => at).filter((at) => !panels[at].hidden);
    links.forEach((link, at) => { link.hidden = panels[at].hidden; });
    for (const name of nav.querySelectorAll('.cp-file')) {
      let link = name.nextElementSibling;
      while (link && link.hidden) link = link.nextElementSibling;
      name.hidden = !link || !link.matches('.rep-tab');
    }
    const limit = window.innerHeight * 0.3;
    let found = shown[0];
    for (const at of shown) if (panels[at].getBoundingClientRect().top <= limit) found = at;
    if (window.scrollY > 0 && window.innerHeight + window.scrollY >= document.body.scrollHeight - 4) found = shown[shown.length - 1];
    const next = found === undefined ? null : links[found];
    if (next === current) return;
    if (current) current.removeAttribute('aria-current');
    current = next;
    if (!current) return;
    current.setAttribute('aria-current', 'true');
    reveal(current);
  };
  let waiting = false;
  const later = () => {
    if (waiting) return;
    waiting = true;
    requestAnimationFrame(() => { waiting = false; spy(); });
  };
  window.addEventListener('scroll', later, { passive: true });
  window.addEventListener('resize', later);
  panels.forEach((panel) => new MutationObserver(later).observe(panel, { attributes: true, attributeFilter: ['hidden'] }));
  spy();
  // Among many columns, the one of the page may be far down the list.
  const page = nav.querySelector('[aria-current="page"]');
  if (page && window.scrollY === 0 && nav.scrollHeight > nav.clientHeight) reveal(page);
})();

# The report is written in one language, with gettext and English as the source

Date: 2026-12-23

## Context

Tabalyst Report prints English only. The maintainer wants it in French as well, chosen
when the command starts, in a way that makes a third language cheap. The pages hold
about 2,050 distinct texts, in Python tables, in sentences built by Python and in
templates. The profile already carries codes and figures, never sentences, apart from
three texts whose codes are stored beside them.

## Decision

1. One page, one language: `--language`, `report.language`, `language=` in Python,
   English by default. No language button, no detection of the computer's language.
2. The language belongs to the pages. The profile is the same in every language and does
   not name one.
3. gettext, with the English text as the key and one catalogue per language. A missing
   translation prints in English.
4. The active language is a context variable set for the time of a rendering
   (`i18n.use_language`), so the functions that word a figure keep their signature.
5. Figures go through one function, `i18n.num`, which formats as before and then writes
   the result as the language does. English output cannot change by construction.
6. The texts are made translatable first, in English, lot by lot, with pages that stay
   identical byte for byte; the translation comes after.

## Alternatives

- Keys of our own (`report.title`) in one JSON per language: templates nobody can read,
  plurals and follow-up of the changes to write again.
- One Python module per language: the logic of the sentences copied for each.
- Translating the finished HTML: breaks at each change of a word.
- Texts in the profile, per language: a profile that differs by language, against the rule
  that documents carry codes.
- The locale module of Python or Babel at run time for the numbers: the first changes the
  whole process and depends on the computer, the second adds a dependency for three
  separators.

## Consequences

- No change of the profile format.
- Every new sentence of the report needs its French before a release; until then it prints
  in English.
- A sentence can no longer be built from pieces. This is most of the work of lots 1, 2, 4
  and 5.
- Babel joins the development tools in lot 1.
- Contract: `docs/dev/report/i18n.md`.

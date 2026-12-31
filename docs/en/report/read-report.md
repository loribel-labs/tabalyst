---
title: Read a Tabalyst Report
description: Read each table and indicator in a Tabalyst Report, including its purpose, columns and limits.
---

**Tabalyst Report** analyzes one dataset and creates an interactive HTML report
and a [JSON profile](json-profile.md). This guide follows the HTML sections in
display order. Use [Types and patterns](../reference/types-and-patterns/index.md) for
the complete list of inferred types, classification types and detectors.

```console
tabalyst report customers.csv
```

A dataset is the rows of a CSV file, one selected JSON collection, the object
lines of a JSONL file, or one selected Excel sheet or named table. In JSON, a
column is usually a scalar field path such as `address.city`. Section counts
refer to this dataset. The optional numeric, date, string, detector, pattern and
limits sections appear only when they have results to show.

## How counts are qualified

Every figure that could be misread says what it counts. Each label is a word
with a shape in front of it, never only a color:

| Label | Meaning |
| --- | --- |
| exact | Counted on every value of the file. |
| `≥` or at least | A scan limit stopped the count: the real figure is at least this. |
| `≈` or estimated | Estimated from a sample of the values, shown with its error. |
| sample | Counted on a sample of the distinct values, not on the whole file. |
| not computed | The scan did not compute it, for example when `scan.observations.enabled` is `false`, or the second pass did not run the analysis. |

A figure without a label is exact. An integer is always written with all its
digits, however large.

## How the report is organised

The report reads in four groups, each folded or unfolded from the navigation:

| Group | Sections | Question it answers |
| --- | --- | --- |
| Understand your data | Dataset overview, Dataset composition, Data highlights, Key distributions, Column overview, Data preview | What is in the data? |
| Data quality | Quality overview, Column quality, Observations | What needs attention? |
| Detailed analysis | Columns, JSON structure, Transformations, Numeric, Dates, Strings, Detectors, Patterns, Relationships, Insights | What else can be learned? |
| Technical reference | Second pass, Limits and diagnostics, Analysis settings, Glossary | How was it analyzed? |

The eyebrow of each section names its group and its place among the sections
shown, such as `Understand / 01`. The navigation names the first group "Understand data" and
shortens its counters (`100.0K` for 100,000, `1.2M` for 1,200,000); hovering a
counter gives the full figure.

## Reading the report without being a specialist

The report explains its figures as it goes, in plain sentences. Nothing is
removed for that: every table and every exact figure stays in its place.

| What to look for | Where | What it gives |
| --- | --- | --- |
| Summary | Top of the Dataset overview | What the data holds, how complete it is and what to look at first, in a few sentences. |
| Reading of a column | [Column overview](#column-overview), under the factual sentence, and the column pages | What the column can be used for, and what its blanks or its values may mean. |
| By theme | [Quality overview](#by-theme) | The findings in five questions, and what was not checked. |
| Where to start | [Quality overview](#where-to-start) | The findings in the order to look at them, why each one matters and what to do. |
| Worth a question | [Quality overview](#worth-a-question) | Unusual facts to check with someone who knows the source. |
| In this file | Top of the detailed sections | The conclusion of the section for this dataset. |
| Small words under a table heading | Numeric, Relationships, Insights | The plain meaning of a technical term, such as *middle value* for Median. |
| Glossary | End of the report | The words of the report in plain language. |

Percentages in these sentences are rounded ("88%", "less than 1%"); the tables
give the exact ones. A sentence with "may" or "probably" is an interpretation:
only someone who knows the source can confirm it. The sentences come from the
`guide` member of the [JSON profile](json-profile.md#guide).

The header names the file, its format, size and encoding. On the right it gives
the analysis time, the date of the report and the Tabalyst version that wrote it,
so that two reports can be compared knowingly.

## Dataset overview

**Purpose:** establish the size and completeness of the dataset before
investigating individual fields. The figures describe the file; none of them is
coloured as a problem. Below the figures, three cards share the first screen:
**Key facts** (the first Data highlights), then the two cards of the
[Dataset composition](#dataset-composition). A link leads to the
[Quality overview](#quality-overview).

| Indicator | What it measures | What to check |
| --- | --- | --- |
| Records | Records analyzed, excluding a CSV or Excel header. The note counts empty records. | Compare with the expected source size. Excluded malformed records appear as a separate quality observation. |
| Columns | Fields analyzed. The note counts the families of types. | Check whether the expected fields were found. |
| Data points | Cell positions analyzed: records × columns for a table; field occurrences plus absent positions under parent objects for JSON. | The scale of the analysis. |
| File size | Size of the source file and its format and encoding, shown only when the dataset is the whole file (CSV, JSON Lines). | Compare with the file you expected. |
| Data completeness | Present cells divided by all analyzed cell positions, with the present and missing counts below. Empty or whitespace-only values, configured markers and absent JSON members count as missing. | Check the affected columns in [Column quality](#column-quality) and the effective missing-value rules. |
| Exact duplicate records | Records equal to an earlier record by exact raw values across columns, excluding the first occurrence. | `≥` is a lower bound after the tracking limit; `–` means the check was disabled. |

The figures come from the `understand.overview` member of the
[JSON profile](json-profile.md#understand).

## Dataset composition

**Purpose:** see what the columns are before looking at their values. Part of
the Dataset overview (anchor `#composition`), it counts columns, not cells, in
two cards:

- **Families**: one row per family of the classification, the largest first,
  with its types, its number of columns and its share. Open a family to list
  its columns; each one links to its row in the [Column overview](#column-overview).
  Click a type, such as Enum, to list only the columns of that type; click it
  again to close the family.
- **Technical types**: what the values are made of (text, integer, number,
  date...), the largest first, each with the types of its columns: for example
  Text as Enum, Short string and ID. The types are shown only when they add
  something: Integer alone is not listed again under Integer. Open a technical
  type for its columns, or click one of its types for those columns only.

## Data highlights

**Purpose:** a few facts worth knowing before reading the columns. Up to sixteen
cards: eight are shown and **Show N more highlights** opens the others. They
always come in the same order, chosen by fixed rules from the counts of the
scan and the second pass, never by a score:

| Card | When it appears |
| --- | --- |
| Record identifier | A column identifies each record, possibly once exact duplicate records are set aside. |
| Time span | The date column with the most values: its first and last dates. |
| Dominant values | Two values make up at least half of a category of 3 to 50 values. |
| Equivalent columns | Two columns hold the same information, value for value (up to two cards). |
| Determined by another column | A column fixes another one, or its prefix, length or pattern, on every record examined. |
| Main measure | The main numeric column: its range and median, marked *est.* when one of these figures is estimated (never *at least*: an estimated median is not a minimum). |
| Complete columns, Constant columns, Empty columns | How many columns have a value in every record, a single value, or no value. |

The cards past the first one of each kind repeat a kind for other columns: other
identifiers, other date columns, other dominant values, other relations, and
other measures (a **Measure** card for a currency, quantity, percentage or
number column).

Each card links to its row in the [Column overview](#column-overview) or to the
section that shows it in full. A hidden column never gives a value to a card. The
section is left out when no rule applies. The facts come from the
`understand.highlights` member of the [JSON profile](json-profile.md#understand).

## Key distributions

**Purpose:** see how the values of a few main columns spread, without opening
each column. Up to twelve charts, drawn without any script; the first six are
shown and **Show N more charts** opens the others. The first charts are:

- **Categories** (up to two): the five most frequent values of a category of 3
  to 50 values, then the other values together (a single value left is shown as
  itself). Masked and hidden columns are
  never drawn.
- **Main measure**: the column of the Main measure highlight, in at most 12
  ranges of equal width, from the exact histogram of the second pass. When the
  last range has to be narrower, the chart says "ranges" instead of "equal
  ranges".
- **Main date column**: the column of the Time span highlight, by year (by five
  years beyond 30 years, the last period ending at the last year observed). A
  column whose dates fall in one year is not drawn.

The next charts take the other categories, numeric columns of a measure type
(an amount, a quantity, a percentage, a decimal number; never a plain integer,
which is as often a code) and date columns in turn. Each chart takes the colour of its column's family.

Hover a bar for its range and count. Counts are exact; each chart names its
source (scan or second pass). The bars come from the `understand.distributions`
member of the [JSON profile](json-profile.md#understand).

## Column overview

**Purpose:** read what each field is, in one row: its classification, a factual
sentence about it and a few of its values. Its completeness and its findings are
in [Column quality](#column-quality); the classic **Columns** table, with the
technical type, is in Detailed analysis. Each row is one field, identified by its
dataset and its field `id`, never by its name alone.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Column | Name and source position. JSON paths identify nested fields; names in a table may be blank or repeated. | Use position, the path under the name or the JSON profile's stable `id` when a name is ambiguous. |
| Type family | The family of the [classification](../scan/format.md#classification): `Identifier`, `Categorical`, `Numeric`, `Temporal`, `Contact`, `Geographic`, `Web / Network`, `Text` or `Other`. | Filter and sort here to see every field of a family; the filter is independent of **Type**. |
| Type | The type inside the family, such as `Unique ID`, `Enum`, `Email` or `Short string` (a [length type](../reference/types-and-patterns/types.md#lengths-and-long-texts)). | An identifier type is a candidate that rests on a name and the values; the JSON profile gives the `state` and the `evidence` of every type. See [Types](../reference/types-and-patterns/types.md#classification). |
| Overview | One factual sentence about the field: distinct values, range, recognized formats, median length. | The sentence states no business meaning and never repeats an Error or an Issue. `at least` marks a figure that is a lower bound. Under it, a second text says what the column can be used for and what its blanks or values may mean. |
| Details | A few values of the field on two lines at most. The hover (or focus, or a tap) holds the whole story: the values with their counts and shares, the groups of spelling variants with their spellings (the most frequent first) and the complementary measures. | A list can be complete or bounded. Sensitive values can be masked or hidden. |

The buttons above the table keep the columns of one use: **Identify**, **Group**,
**Measure**, **Place in time** or **Describe**. A use without a column has no button.
A constant, mixed or empty column has no use and shows only under **All**. A whole
number is under Measure, although it may be a code: its text says to check.

The technical type of the field (`inferred_type`) is not a column of this table;
it stays in the **Columns** table, in the JSON profile and on the column page.

## Data preview

**Purpose:** see real rows early: the first five rows are shown, and **Show
more** or the part buttons open the rest. The rows come in three labelled parts: the first
records (**Start**), records drawn at random from the interior (**Sampled**) and
the last records (**End**). The report shows 10 of each by default
(`report.row_sample`). The sampled rows are not uniform over the whole file: the
first and last records are kept separately. The sample does not limit the full
analysis, and sorting and filtering the table only change the display.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Row, Part | Record number in the dataset, starting at 1, and the part the row comes from. | A CSV or Excel header is excluded. |
| Each field | Raw source value under its column name and inferred type. | Sensitive values can be masked or hidden; `absent` in JSON differs from explicit `null`; `… cut` marks a cell the scan cut at `scan.records.sample.cell_chars` characters. |

## Quality overview

**Purpose:** see what needs attention: the kinds of finding, the columns they touch
and how far the checks went. It opens the Data quality group.

Two cards sum what the checks found and how far they went. They add up the
findings of [Column quality](#column-quality), column by column, and never
guess: a sum only joins findings of one kind counted in one unit, so no card adds up
Errors of different kinds. Every figure that stands for columns opens a popover (click,
Enter or Space; Escape closes it and gives the focus back) with the columns behind it.

- **Finding types** (the card with the notched corner) gives two figures: the **Error
  types** and the **Issue types**. A type is one kind of finding in one column (an
  invalid email value in `email` is one Error type), so the figures count kinds of
  problem, never values; each figure sits in a framed tile and the number of columns
  ("21 of 34 columns") is underneath (a column with both
  counts in both). Under them, every **affected column** with its widest finding: the
  share of the column's values that this finding touches, as a number and as a bar
  on a log scale (so that 0.01% and 10% stay readable), the class and name of that
  finding, and how many other types the column has (hovering the row lists all of them, with their counts). A line under the bars says what the bar is, and its `i` button says that the scale is logarithmic. Columns are ordered by that share;
  one with only findings without a share (spelling variants) comes last. The shares
  of two findings are never added. The names link to the row of the column in Column quality. At least eight columns are
  listed, more when the Errors and Issues card is taller, and the button
  "+ N more" opens all of them. The figures open the columns with their findings.
- **Errors and Issues** lists the kinds of finding present, Errors first and then
  Issues, each ordered by the columns touched. A row has a dot of its class before
  the title, the title, the sum of the finding
  over the columns that have it, a thin bar of that share on the same log scale as the columns of the first card, and a line with the class in words (so the colour is never the only cue), its unit, its share when it is
  known (two decimals, three for a very small one, `<0.001%` below), and the number of columns. The share is the sum out of every value the check
  looked at, in all the columns it covered, and is left out when the finding has no
  population (groups of spelling variants). `≥` marks a sum with a lower bound. A row
  opens a short sentence on what the finding is, then the columns with their figure and, by case, their details: the largest group
  of spelling variants of each column, or the note that Tabalyst does not guess the
  order of an ambiguous date. At least eight kinds are shown, more when the first card is taller, so that the two
  blocks end together; the others are in the Findings section (the line "+ N more"). A defect
  by the structure of the source (excluded records, blank or repeated column names)
  is listed after them as a *Dataset* row. A line says how many columns the checks
  did not completely cover, so that a zero is not read as a guarantee. Without any
  finding the card says that no Error and no Issue was detected.

### By theme

The findings in five rows, at the top of the Quality overview. A row gives each kind
of finding with its count, the columns concerned and a link to the details:

| Theme | What it gathers |
| --- | --- |
| Completeness | Missing values and empty columns. |
| Uniqueness | Exact duplicate records and repeated identifiers. |
| Validity | Dates that do not exist, invalid values, values outside the type of the column, mixed types. |
| Consistency | Spelling variants, extra spaces, ambiguous dates and numbers. |
| Rare values | Patterns and lengths unlike the others. |

The five rows are always there. Without a finding, a row says **None detected** only
when every check that applies looked at every value; otherwise it says **Partially
assessed**, **Not assessed** or **Not applicable**. The counts of two kinds of finding
are never added. A missing value has a neutral dot: it is no Error nor Issue.

### Where to start

The findings of the two cards again, as a list to work through. Each entry has a
level, its count, why it matters, what to do and the columns concerned:

| Level | Meaning |
| --- | --- |
| Fix | Values that are wrong for the type of their column (the Errors). |
| Decide | Needs an answer from someone who knows the source, such as the order of day and month in a date. |
| Clean | A simple rule can tidy it without losing information, such as removing extra spaces. |
| Check | Unusual, and possibly right. |

Inside a level, the finding that touches the largest share of the values comes
first. Exact duplicate records are in the list although they are neither an Error
nor an Issue. An identifier that repeats often is under Check, because it probably
names something else, such as the customer of an order. The first four entries are shown; a button opens the others.

### Worth a question

Unusual facts that no check calls an Error or an Issue, each with the question to
ask. They may be right, and they change no count of the report:

| Clue | When it appears |
| --- | --- |
| A date that may mean "none" | A year such as 9999 or 1900, far from all the other dates of the column. |
| A few amounts below zero | At most 1% of the numbers of a column are negative. |
| A value far above the others | The largest value is at least 100 times the median. |
| Rare values close to a frequent one | A value at least 100 times rarer than another one it nearly equals, such as `autos` beside `auto`. |
| Columns probably filled together | Several columns have the same number of cells without a value. |
| Columns filled for some records only | At least half of the cells of the column have no value. |

A masked or hidden column gives no value to a clue.

### Kinds of finding in the quality overview

Twelve kinds of finding have a row. The title and the line that says what it counts are
the ones below; the figure is the sum of the finding over the columns that have it, counted in
one unit.

| Kind | Class | What it counts | Counted in | Where it comes from |
| --- | --- | --- | --- | --- |
| Invalid dates | Error | Dates that do not exist in the calendar | values | The date detector, on a column established as dates |
| Invalid values | Error | Values failing a validation check | values | The email, phone, postal code, URL, IP address and UUID detectors |
| Type mismatches | Error | Values outside the inferred column type | values | A column typed Integer or Number |
| Ambiguous dates | Issue | Values matching multiple date orders | values | Dates that read as day-month or month-day; the order is never guessed |
| Ambiguous numbers | Issue | Values that read in more than one way | values | The number detector (decimal comma or point) |
| Spelling variants | Issue | Groups of different spellings | groups | Values that differ only by case, accents or spaces |
| Minority patterns | Issue | Distinct values in less-common patterns | distinct values | The patterns of a column |
| Minority lengths | Issue | Values with less-common lengths | values | The string lengths of a column |
| Mixed types | Issue | Values outside the closest type | values | A column whose values fit more than one type |
| ID repetitions | Issue | Repetitions beyond the first occurrence | values | An identifier whose distinct count is exact. The count is raw; the [column page](#column-page) separates the repetitions that copied rows explain |
| Surrounding whitespace | Issue | Values with leading or trailing whitespace | values | The scan observation of trimmed cells |
| Repeated whitespace | Issue | Values with repeated whitespace | values | The scan observation of collapsed whitespace |

The class is written before the title, so the colour is never the only cue. Tabalyst
has two classes of finding to act on, Error and Issue; it has no Warning class.

Two information findings, an empty column and a constant column, have no row: a
finding points at what to look at, and these say what a column is. They are in the
Overview of the column.

The quality overview, Column quality and the findings answer different questions: how
much and how far, which column, and what exactly. See
[Findings](json-profile.md#findings) and the
[Findings catalog](findings.md), which lists every finding code.

## Column quality

**Purpose:** see, per field, its missing values and its findings. The table opens
on **Quality issues**, the fields with an Error or an Issue; **With errors** keeps
the fields with an Error, **With observations** the fields the scan has an
observation about, remarks included, and **All** shows every field. **Reset**
comes back to **Quality issues**. The names of the Quality overview link to these
rows.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Column | Name and source position. JSON paths identify nested fields; names in a table may be blank or repeated. | Use position, the path under the name or the JSON profile's stable `id` when a name is ambiguous. |
| Missing | Missing positions as a count and percentage of this field's positions. Absent JSON members count in the denominator. | A missing value is never an Error or an Issue by itself. Check the missing markers in **Analysis settings**. |
| Errors | Values a deterministic rule proves invalid, such as an impossible date or a malformed email, in a field whose type is established. | Each label gives its count in its own unit and opens its preview. `None detected` means the checks ran everywhere; a dash (`-`) means `Not applicable`: no rule exists for this type. |
| Issues | Ambiguities and deviations to inspect, such as ambiguous dates, spelling variants or a minority length. | A rare value is not an invalid one. Under a list, a button such as `1 check partially assessed` opens the checks that did not cover every value. |

The states of Errors and Issues are written: `None detected`, `Not assessed`,
`Partially assessed`, `Not applicable` and `Assessment failed`. The only dash is
the `Not applicable` of an Errors cell, which keeps its word in the filter and for
a screen reader. Two labels are shown in a cell, then `+N more`.

### Previews of Errors and Issues

Each label of the Errors and Issues cells is a button. Click it, or focus it and
press `Enter` or `Space`, to open the preview of that finding; `+N more` opens the
previews of the other findings of the cell. A state without finding, such as
`Partially assessed`, opens the list of the checks behind it, with what each one
covered or why it did not run. The preview is also the way to read a finding on a
touch screen: nothing depends on hover.

A preview states, when the Scan knows it:

| Line | Meaning |
| --- | --- |
| What it is | The kind of value the finding counts, as a fact and never as a verdict. |
| Counted in | The unit of the count: occurrences, groups, distinct values, positions. |
| Count | The number, written `at least` when it is a lower bound. |
| Out of | The population the count is taken from, such as `100,000 eligible values`. |
| Share | The percentage with its numerator and its denominator. A share below 0.01 % is written `<0.01%`, never `0%`. |
| Accuracy | `Exact`, `At least` (a limit or a partial check stopped the count), `Sample` or `Estimate`. |
| Examples | At most two values the finding rests on. They go through the exposure of the column: masked values are marked, hidden values are not listed. Findings for which the Scan keeps no value (values outside a number type, minority lengths, whitespace) list none. |
| Limit | What the reading does not say, for example that an ambiguous date is not wrong. An Error counted as an Issue because the type of the column is not established says so. |

`Escape`, the **Close** button, a click or tap outside, or `Tab` past either end of
the preview closes it and gives the focus back to the button that opened it. On a
screen narrower than 640 px the preview opens as a sheet at the bottom of the
screen. Errors and Issues carry different marks (a diamond and a triangle) as well
as different colours, and the hidden text of each label starts with the class
(`Error:` or `Issue:`). Tabalyst aims at WCAG 2.2 AA for these controls without
claiming a certification.

## Observations

**Purpose:** list what the scan found, rule by rule, with its status, the
column concerned, the count and what it is out of. A count is exact unless its
accuracy says otherwise: *at least* when a limit stopped it, *sample* when it
was made on a sample of the distinct values.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Status | Confirmed issue, candidate anomaly or remark. | Missing values and constant columns are remarks, not issues. |
| Finding, Column | The rule and the column it concerns; a finding about the dataset has no column. | Filter by status to start with the issues. |
| Count, Out of | What was found, out of what: values, records, distinct values or columns. | Do not compare counts of different populations. |
| Accuracy | exact, at least or sample. | An *at least* count is a proven minimum, not an estimate. |
| Detail | The first record numbers, the patterns and the limits behind the finding. For spelling variants, the largest groups with their spellings and counts, the most frequent first. For ambiguous dates, the pairs of formats that fit the same values (for example `DD/MM/YYYY or MM/DD/YYYY`) with their counts, the unambiguous values of the column by day-month order and the formats it holds without doubt. For minority patterns, the dominant pattern and the rare ones with their distinct values and up to three example values each, taken from a sample. For minority lengths, the dominant length and the others with their counts and shares and up to three example texts each, read from the cases the scan kept for each length (lengths count the characters of the text after normalization, so an example is shown trimmed and with its whitespace collapsed). For surrounding and repeated whitespace, the number of cells of each kind (before the text, after it, repeated inside it) and up to three example texts of each, read from the cases the scan kept, with the whitespace made visible by marks (a dot for a space, an arrow for a tab, a return mark for a line break). For mixed types, the share of each technical type the scan recognized in the column and the type it comes closest to; no example is listed. | Use the record numbers to find the rows in the source. In a group of variants, the most frequent spelling is the likely target of a correction; the others are the candidates to review. For dates, the unambiguous values by order show which reading the column leans to; Tabalyst never picks one, so set `scan.detectors.date.ambiguous_order` once you know. The examples of a pattern are a sample: a pattern can show none, and that says nothing about the others. A masked column shows merged masks, a hidden one nothing; the formats of dates are shapes, not values, and stay. A masked or hidden column has no pattern detail at all, and its length and whitespace examples are masked or absent. The examples of whitespace and of lengths do not depend on the sample of distinct values: the scan keeps a few texts of each case with their exact counts, so two cells out of 100,000 are listed. The hover says when it lists every distinct text of a case and when it lists a selection of them. |

The table shows 25 findings at a time and up to 500; the JSON profile lists
them all. Without observations (`scan.observations.enabled` is `false`) the
section says that they are not computed.

## Columns

**Purpose:** locate fields that need investigation and compare their value
shape, detected meaning and completeness. Each row is one field. **Quality
issues** filters to fields with a confirmed issue or a candidate anomaly, such
as a `mixed` inferred type or ambiguous dates; **With observations** adds the
fields that only have remarks, such as missing values.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Column | Name and source position. JSON paths identify nested fields; names in a table may be blank or repeated. | Use position or the JSON profile's stable `id` when a name is ambiguous. |
| Missing | Missing positions as a count and percentage of this field's positions. Absent JSON members count in the denominator. | Check whether the missing markers in **Analysis settings** match your data. |
| Distinct | Different present values after analytical normalization (Unicode composition, trim and whitespace collapse when enabled). | Exact unless marked. `≥ 51` is a proven minimum after a scan limit, with its estimate below it when the scan made one (`≈ 2,031 est.`); `limited` means counting stopped and proved nothing. |
| Inferred type | Value family inferred from present values, such as `number`, `date` or `mixed`. | A `mixed` field did not meet the configured confidence threshold. See [all inferred types](../reference/types-and-patterns/types.md#inferred-types). |
| Type | The type of the column in the [classification](../scan/format.md#classification), such as `Unique ID`, `Enum`, `Email` or `Text / Short string`. | An identifier type is a candidate that rests on a name and the values, and the JSON profile gives the `state` and the `evidence` of every type. See [Types](../reference/types-and-patterns/types.md#classification). |
| Error | Count and percentage of present values outside the inferred type. | This is type disagreement, not malformed records or detector failures. It is unavailable for `mixed`. |
| Issues | Confirmed issues and candidate anomalies about this field, with the number of remarks below. | Open the column page or **Observations** for the detail. |
| Examples | A few retained values; the tooltip gives more values and counts. | A distribution can be complete or a bounded sample. Sensitive values can be masked or hidden. |

Missing values do not lower type confidence. For example, `not available` can
disagree with a numeric type if it was not configured as a missing marker. An
email field can have inferred type `text` and type `Email`: these
answer different questions. Add `--details` to link each column to its own
page with scan evidence and value counts:

```console
tabalyst report customers.csv --details
```

## Column page

**Purpose:** read everything the report knows about one column, in the reading order of the
report: what the column holds and what its values look like, then what is wrong with it, then
the technical reference. The page is written for each column when you add `--details`, and the
Column and Details cells of the [Column overview](#column-overview) link to it. A column
that lacks values also links to the [chart of the missing values](charts.md). It reads the
report document and computes nothing of its own: a figure here is the figure of the tables.

The header names the column, its position and its path, and links the **previous** and
**next** column pages. A strip under the title gives the family and the type, one sentence
that profiles the column, and the number of kinds of error and of issue (each opens the
Findings block). A column whose values are masked or hidden says so there. The side bar also
links the row of the column in the Column overview and, when it has an Error or an Issue,
in [Column quality](#column-quality).

| Block | What it shows | What to check |
| --- | --- | --- |
| Understand / Summary | Analyzable values, Missing (with what counts as missing), Distinct and the number of findings; the Interpretation of the type (state, basis, traits, alternatives, evidence, technical type and its confidence) and the types counted. An identifier column also has the card *Identifier uniqueness* (see below). | The type is a reading of the values, not a promise: check **state** and **basis**. |
| Understand / Values | The stored values, most frequent first, with their exact counts and a bar that compares them. | A list can be every distinct value or a sample; the first line says which. |
| Understand / Shape | The block takes the name of the type: Numbers (range, mean, median), Dates (valid, ambiguous, invalid), Text (lengths, character map) or Distribution. It holds the insight cards of the second pass. | Not drawn when there is nothing to show. |
| Understand / Formats and patterns | Every recognized format once, with how it is read and its share. The detectors and the pattern families are folded below. | Open **Detectors** to see the examples by outcome. |
| Understand / Data sample | The rows of the sample, for this column only, with their original row numbers. | The sample is not uniform over the file. |
| Quality / Findings | One card per Error, then per Issue: what it is, what it counts, how sure the count is, its limit, examples, and the detail beside it (see below). Remarks follow, and a folded list says which checks ran and found nothing. | A count marked *at least* or *sample* is not exact; see [How counts are qualified](#how-counts-are-qualified). |
| Quality / Cleaning | The normalization stages, with the number of values each one changed. | A stage that changed values is highlighted. The spelling variants are in the Findings. |
| Reference / Limits | The measures the scan could not establish for this column, its diagnostics and the meaning of each accuracy mark. | Read it before relying on a figure marked *at least*. |
| Reference / Scan evidence | The facts of the field as the Scan wrote them, in folded groups. | Raw material, for checking a figure. |

Blocks are numbered within their group, among the blocks shown.

**Identifier uniqueness.** A column the Scan classifies as an identifier can repeat an ID
because whole rows are copied, not because two different records share it. The card
*Identifier uniqueness* in the Summary block separates the two, from figures the report already
holds and, when you give one, a [Dedup](../dedup/index.md) report. It never reads the source
again and never runs Dedup. It shows one of five readings:

| Title | When | What it says |
| --- | --- | --- |
| Unique ID | Every ID is distinct across all the source records, none is missing, and the counts are exact. | The ID is unique before any deduplication. |
| Unique after row deduplication | The repetitions are exactly the extra copies of whole rows. | The ID repeats only because rows are copied; no ID conflict remains among the distinct rows. It is not called *Unique ID*, because the raw count still shows the repetitions. |
| ID repetitions | Some repetitions remain between distinct rows. | The figures give the repetitions explained by copies and those that remain. |
| Uniqueness not fully assessed | A needed count is estimated, limited, disabled or missing, or the scan did not cover every record. | No conclusion; the reason is stated. |
| Missing IDs | Some records have no ID. | Uniqueness after deduplication cannot be established. When the copies of the rows without an ID were counted, the card also gives the repetitions that copies explain and those that remain between the distinct rows that have an ID. |

Under *Missing IDs* a record without an ID stays among the distinct rows, so the ID is never
called unique. The second pass can still count the copies of the rows that have no ID
([`missing_id_copies`](../scan/deep.md#extra-copies-of-the-rows-without-an-id)); the card
then says how many of the rows that have an ID are exact copies of another row, and either that
no ID repeats between the distinct rows that have one, or how many repetitions remain.

Under *ID repetitions* the card adds a **near-unique** reading, which says whether the
repetitions that remain are few for the number of distinct rows. The tolerance is the smallest
of one in a hundred distinct rows, the square root of them and 1,000, so a fixed share does not
decide: 10 repetitions among 1,000 distinct rows are *Near-unique*, 11 are *Not near-unique*, and
below 100 distinct rows the card says it cannot tell. It is a statistical reading, not a
guarantee: the column stays an ID, the repetitions stay listed and the finding *ID repetitions*
stays. The model is provisional; see `near_unique` in the
[JSON profile](profile-changelog.md#version-020-revision-5).

The card gives the evidence of each figure (the Scan, the second pass or a Dedup report with
its file name) and the proofs it refused, with the reason. A repetition is an observation of
quality, not an Error: the finding *ID repetitions* stays raw and links to this card. Only a
Dedup report that matches the SHA-256 of the scanned source, is complete and counts the same
records is used; give it with `--dedup-report`, or keep `<name>.dedup.json` beside a CSV
source. The entry *Identifier uniqueness* of [Analysis settings](#analysis-settings) gives
the rule version and the sources actually used. When the scan could only bound the copies of rows, the report counts them
by itself with [`duplicate_rows_count`](../scan/deep.md#extra-copies-of-whole-rows) if the
table is small enough to be counted in memory and the number of distinct IDs is known; a larger
file needs `--deep` or a Dedup report. The same holds for the number of distinct IDs when the
scan stopped counting them and the normalization stages (trim, whitespace) changed some of the
values: [`analytical_distinct`](../scan/deep.md#exact-distinct-count-after-normalization)
counts them after the normalization, and the report runs it by itself for an identifier.

**A finding card.** The left side states what the finding is and how far to trust it. The
right side holds the detail that explains it: the groups of spelling variants, the formats
that fit the same ambiguous dates with the unambiguous values by day-month order, the
dominant length and the minority ones, the minority patterns, the kinds of whitespace made
visible, or the composition of a mixed column. These are the details of the
[Findings table](#observations), written in full instead of in a hover. A finding for which
the Scan keeps no value (values outside a number type) says so. Examples are a sample and
can be missing for a rare case; a masked column shows merged masks and a hidden one nothing.

The page works with the keyboard and by touch, reads in both themes, and prints with its
folded groups opened.

## JSON structure

**Purpose:** show the paths and containers behind the flattened columns. This
table appears for JSON and JSONL, including objects and arrays that are not
themselves scalar columns.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Path, Depth, Role | Location in each record, number of path segments and structural role. | Follow paths such as `orders[].total` back to their parent array. |
| Native types | JSON types encountered at the path, including containers and `null`. | Find fields that vary in shape between records. |
| Present, Absent | Occurrences and missing members relative to the path's parent. | Distinguish an absent field from an explicit JSON `null`. |
| Array length, Empty arrays | Array-size evidence when the path is an array. | Check whether empty or unusually sized arrays affect the data you expect. |

**Records**, **Paths** and **Maximum depth** summarize the structure above the
table. Field and depth limits appear under **Limits and diagnostics**.

## Transformations and variant groups

**Purpose:** reveal values written in several ways without changing the source
or the raw **Data sample**. Stages run in order: Unicode composition (`nfc`),
trim, internal whitespace collapse, case folding and accent removal.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Unicode composed, Trimmed, Whitespace collapsed | Number and percentage of occurrences changed by each enabled analytical stage. | Compare with the raw values when a stage changes many cells. |
| Case folded, Accents removed | Occurrences changed by the comparison stages. | These stages can group spellings without changing the analytical values. |
| Distinct | Distinct present values after the analytical stages. | Compare with **Compared distinct** to see the effect of comparison. |
| Compared distinct | Distinct keys after all enabled comparison stages. | A smaller count suggests case or accent variants. |
| Variant groups | Groups with at least two raw spellings that share a comparison key. | Open the groups table to inspect the actual spellings. |

In the **Variant groups** table, **Comparison key** is the value used for
comparison, **Occurrences** totals its appearances, **Spellings** counts raw
forms, and **Variants** lists bounded forms with counts. For example,
`Montréal`, `montreal` and `MONTREAL` can group together when the relevant
stages are enabled. A group is an analytical equivalence, not proof of equal
meaning. Counts or lists can be limited; the [normalization fields](json-profile.md#normalization)
record their statuses.

## Numeric analysis

**Purpose:** summarize accepted numeric values in inferred `integer` or
`number` columns. The table appears when numeric statistics are available.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Range | Maximum minus minimum. | A large span may suggest an outlier or mixed units. |
| Minimum, Maximum | Smallest and largest accepted numbers. | Compare with expected bounds. |
| Mean, Median | Arithmetic mean and middle value of accepted numbers. | A blank median means its measure reached a scan limit. When the second pass computed it, it is shown with `exact` (counted per integer) or `est.` (estimated from bins, with its bounds in the tooltip). |
| Distinct, Examples | Normalized value count and retained value examples. | These describe value representation, not the calculation of numeric statistics. |

Configured number conventions can accept comma decimals such as `12,5`. Check
type errors in **Columns** before treating these statistics as representative
of every present value.

## Date analysis

**Purpose:** separate recognized date and time values, ambiguous readings,
invalid date-shaped values and other present values.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Status | Summary of the field's date results, such as valid, ambiguous, invalid, mixed or multiple formats. | Use the counts before assuming the whole field is a date. |
| Breakdown | Counts by valid format and by ambiguous, invalid or non-date category. | See which form creates uncertainty. |
| Valid | Unambiguous recognized date, date-time or time values. | Percentages use eligible present values, not all rows. |
| Ambiguous | Values such as `02/03/2026` that fit both DMY and MDY. | Other values in the column do not resolve their order automatically. |
| Invalid | Date-shaped values with impossible content, such as `2026-02-30`. | Check the source value and the configured rules. |
| Other | Present values that did not match as dates or were not tested. | See whether a missing marker or another format was expected. |
| Distinct, Formats | Normalized distinct values and recognized date formats. | Open the formats tooltip for counts; ambiguity evidence is in the column details. |

Only an explicit `scan.detectors.date.ambiguous_order` setting resolves an
ambiguous order. The report shows unambiguous DMY/MDY evidence but does not
apply it to ambiguous values.

Below the table, **Distribution over time** counts the valid dates of a column per
day, month or year, exactly, when the second pass computed them. A date is placed
by the date it is written with; ambiguous dates are counted apart and never
placed, unless the unambiguous dates of the column prove one day-month order: the
second pass then reads them with it and the row says so. Open a column to see its periods; the table is the alternative to a chart.

## String analysis

**Purpose:** inspect the lengths of inferred `text` columns. Missing values
do not contribute to lengths.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Class | The length class: `very_short`, `short`, `medium`, `long` or `very_long`, based on the maximum observed length and the `scan.classification` bounds. | This is not the length type of the column: the **Type** column uses the same bounds on the median length, so the two can differ. Neither says the column holds [long texts](../reference/types-and-patterns/types.md#lengths-and-long-texts). |
| Fixed | One length when minimum and maximum agree. | A fixed width alone does not prove a field is an identifier. |
| Min, Max, Mean, Median | Length statistics for present text. | These cells are blank for a fixed-length field because **Fixed** already conveys its length. |
| Lengths | Frequency of each length, when the maximum fits the configured distribution limit. | The tooltip includes bounded examples per length. |
| Distinct, Examples | Value count and retained examples. | These concern values, not the number of distinct lengths. |

### Character map

The text panel of a column page ends with the character map. It says whether the figures count every
value of the column (the second pass, or a scan that kept every distinct value) or the sample of
distinct values the scan stored.

| Block | What it shows |
| --- | --- |
| Most frequent characters | The 20 most frequent characters, letters and digits included, with their code point and their share of all the characters. A space, a tab or an invisible character is drawn as a mark or its code point. |
| Scripts of the letters | The share of the characters of each script (Latin, Cyrillic, CJK...). |
| Kinds of characters | The share of each Unicode category: lowercase and uppercase letters, digits, punctuation, spaces... |
| Case of the values | The share of the values that end with a capital, end with a lowercase letter or are in title case. These shares are of the values, not of the characters. |
| Emoji | The values with an emoji and the most frequent emoji sequences. |

A masked or hidden column has no character map. A map that passed its bounds says so and lists nothing.

## Detectors and formats

**Purpose:** inspect the evidence behind the type of a column. Each row
pairs one column with a detector that found evidence or failed. See
[Recognized patterns](../reference/types-and-patterns/patterns.md#built-in-detectors) for
the complete detector catalog.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Column, Detector | Field and detector ID. `primary` marks the interpretation the classification starts from. | Several detectors may appear for one field. |
| Matched | Recognized values as a count and percentage of eligible values. | A match checks the detector's rules, not real-world existence. |
| Ambiguous, Invalid | Values with multiple readings or a recognized shape with invalid content. | These are separate from **Matched** and from column type errors. |
| Formats | Recognized forms with counts and percentages in the tooltip. | Formats describe syntax; their set varies by detector and configuration. |

A `failed` detector has no usable coverage for that field. Adaptive detection
can skip values after a warm-up; inspect tested and not-tested counts in the
[JSON profile](json-profile.md#detectors) or a standalone column page before
treating a low match rate as full-field coverage.

## Patterns

**Purpose:** show the structural patterns of text columns, inferred from the
distinct values the scan sampled, grouped by family. A family gathers the values
of one structure (capitals, a hyphen, digits); it is presented as its patterns,
each of a fixed length. A pattern writes `9` for a digit, `A` for a capital, `a`
for a lowercase letter, `@` for a letter of any case or script, `X` for a capital
or a digit, `x` for a lowercase letter or a digit and `#` for an ASCII letter or a
digit. Text between quotes is a constant that every value of the pattern shares:
`'AK-'9999`.

The table of the dataset has one row per pattern. Each column page has the whole
hierarchy, readable without JavaScript:

- a **family** block with its structure (`UP-D`), its distinct values and
  occurrences, and, when the second pass ran, how many values of the whole file it
  reads;
- its **patterns** (`'INV-'999`, `'INV-'9999`), with the commonest format, their
  token lengths, examples and counts;
- indented **nodes** under a pattern: a node fixes the start or the end of a
  token, or a short token (`'AK-'9999` under `AA-9999`), and its line shows the
  bits the choice saves. A node with children can be folded;
- **tables** of a family, for a facet that no node reads: its cells and an
  *others* row add up to the family.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Column, Family, Pattern | Field, family (structure and id) and pattern, with its role: `principal` for the most common. | A secondary pattern can be a second format in use, or a rare mistake. |
| Distinct values, Share | Distinct values the pattern takes, and their share of the distinct values read. | A share counts distinct values, never occurrences in the file. |
| Basis | exact when the scan held every distinct value of the field, sample when it held a sample of them. | The share is of distinct values, not of the file. |
| Validated on every value | When the second pass ran: how many values of the whole file the pattern reads, and their share of the values of the column. | Exact. A value is counted for one pattern, the one of its family that has its lengths. |
| Length, Examples | Length of the pattern in characters, and examples among the values the report keeps. | An example the report does not keep is not shown. |

A value counts for one pattern, the one of its family that has its lengths. The
row *unmatched* counts the values no pattern takes; with the second pass, its
validated figure is the number of values of the whole file that no pattern reads.
A column page also lists the *new variants* the second pass found in a known
family: a value whose lengths, or whose segment, the sample never showed. These
are observations about structure, not errors. A column with no pattern, such as a
number or a masked column, says why on its own page.

## Relationships

**Purpose:** show how one column relates to another, counted on every row by the
second pass. The section reads the pre-computed deductions in
`report.datasets[].relations` and sits before the Insights section.

| Report part | Meaning | What to check |
| --- | --- | --- |
| Summary strip | Counts of `1-1 equivalences`, `Primary relationships` (plus `secondary`), `Numeric correlations`, and `Withheld` when columns are masked or hidden. | Check whether masked or hidden columns caused analyses to be withheld. |
| 1-1 value equivalences | Exact `1-1` value bijections linking columns (`eq:01`...), with their canonical representative and distinct value count. | Verify whether two columns encode the exact same entity or lookup table. |
| Primary relationships | Overview table (`Pair`, `Kind`, `Feature`, `Purity`, `Baseline`, `Lift`, `Cramér's V`, `Exceptions`) followed by up to five detailed cards. | Compare `Purity` against `Baseline`: `Lift` is the gain over always predicting the most frequent class. |
| Primary cards | For each top primary table: classified rows, `Purity & lift`, bias-corrected Cramér's V, pre-computed contingency table (shares first, dominant class highlighted, empty `other` omitted), up to 5 inline exception cells (expandable if more), up to 3 candidate rules (expandable if more), and checked rules when provided. | Look at the exception rows to decide whether a pattern is a rule of the data or hides quality errors. Remaining primary tables stay summarized in the overview table and in the JSON profile. |
| Secondary, redundant, and low-signal relationships | A single collapsed block listing mirror directions, equivalent-member edges, direct transitive links, shadowed features, `low_lift` (`< 2 pp`) pairs, unstable tables without candidate rules, and tables without a defined score. | Open it to inspect why a pair was demoted (reason badges and reference note) without repeating dozens of full contingency matrices. |
| Correlations between numeric columns | Linear association of numeric pairs over common rows: `Signal` (`Primary` or `Secondary`), `Coefficient`, `Strength`, `Common rows`, `Note`, and `Accuracy` (`exact`). | A correlation is a linear association, not a cause. |
| Exploration & methodological note | What the planner explored on the scan's row sample, and the reminder that associations and candidate rules are descriptive only. | A relation not seen in the sample can still exist in the file; causal direction and domain validity remain external judgments. |

The association score is Cramér's V, corrected for the number of rows and
classes, with a word: negligible, weak, moderate, or strong. When expected counts
are too low to trust it, it says *Unstable: low counts*. A category or class of
fewer than 5 rows does not make a table unstable by itself. A table with only
one effective category or class has no score and says why. Every count is exact.
Columns whose `exposure` is `mask` or `hide` are never shown in Relationships.

Under `--details`, when at least one relationship is available, the section
header and the **Charts** sidebar group link to the dedicated
[Relationships chart page](charts.md#relationships-charts-relationshipshtml)
(`charts-relationships.html#<dataset>`), and involved non-withheld [column
pages](#column-page) link to it too. That page shows every `primary` and
`secondary` card with full contingency matrices, all listed exceptions and
rules, interactive ECharts relationship views, and client-side filtering and
sorting.

## Insights

**Purpose:** surface the strongest findings from the later analyses of the
second pass in a compact overview, with the accuracy of each figure. The section
reads `report.datasets[].insights_summary`, appears when the second pass
computed at least one report-eligible insight, and sits before the Second pass
section.

The main report keeps its **Insights** section bounded so large datasets remain easy to
scan:

- **Summary strip**: counts of total `Insights` (dataset and column cards),
  `Families covered` (out of 11 report families), `Columns covered`, `Featured`
  cards, and `Withheld` items when masked or hidden columns are involved.
- **Dataset insights**: dataset-scoped cards (`Missing together` and root JSON
  `Structure of the JSON`) are rendered in full. Under `--details`, `Missing
  together` links to `charts-missing.html`.
- **Most salient column insights**: up to 5 featured column cards (at most 2
  per family), selected deterministically by normalized salience score in
  `[0, 1]`. Under `--details`, each featured card links directly to its card on
  the column page.
- **All column insights by salience**: a searchable, filterable summary table
  (`All` / `Featured`) listing every column insight in rank order (`#`,
  `Family`, `Column(s)`, `Key metric`, `Salience`, `Accuracy`, `Featured`),
  linking to the column pages when `--details` is present.
- **Standalone fallback without `--details`**: when `--details` is omitted, a
  single collapsed block holds up to 25 remaining cards in salience order, with
  a note pointing to `--details`, `tabalyst insights`, or the JSON profile when
  more exist. Under `--details` and in `tabalyst insights`, every column page
  shows all of its cards in full, along with `Read from the Scan`.

| Family | What a card tells | What to check |
| --- | --- | --- |
| Values with a unit | The numbers read from amounts, percentages and quantities: how many, how many were ambiguous, invalid or not read, the numbers of each unit (minimum, median, mean, maximum) and their distribution. | Units are never converted. When a column mixes units, the overall figures are not shown and each unit is read alone. A percentage above 100 is counted, not corrected. |
| Shape of the numbers | Skewness, excess kurtosis, quartiles, the outliers of Tukey (mild beyond 1.5 and far beyond 3 interquartile ranges), the decimals the numbers are written with, and two views of their spread: bins of equal ratio and bins of about equal counts. | The outliers are a rule of thumb, not errors. With many distinct numbers the quartiles are estimates and the outliers are given as a range. |
| Parts of the dates | The day of the week, the hour, the month or year, the dates after a cut-off when one is configured, the invalid dates by reason and, for ambiguous dates, what each reading would change. | Dates are counted as written; an offset is never converted. The simulation changes nothing. |
| Values left out | The values no pattern reads and the values a detector finds invalid or does not match, with their exact counts and first record, and every pattern over every occurrence. | A list is bounded when it says so; the counts of the values it holds stay exact. |
| Repeated values | The values found more than once, their occurrences and first record, and the combinations of two columns when asked for. | Without the source, the first record is absent. |
| Numbers by category | For each value of a category, its rows, how many have a number, and the minimum, median, mean and maximum, with the share of the variance the categories explain. | It shows an association between two columns, not a cause. |
| Drift along the file | The records, values and missing values of each tenth of the file, how strongly the position tells them apart (Cramér's V), and for a column of few values their share in each tenth and the tenth where each first appears. | A change along the file shows that the column was filled or exported differently, not why. The tenths hold the same number of records, so a longer bar is a part of the file that misses more. |
| Missing together | For the dataset, the blocks of columns that go missing together, the combinations of columns the records lack a value in and the pairs of columns that lack a value in the same records; on a column page, the other columns that lack a value where it does, with their counts and the share where both do. | Every count is exact. It shows that values go missing together, not why. A pair of columns that miss often can overlap by chance: compare *Both* with what the two counts would give if independent. A block needs the combinations (`missing_patterns`): see [Combinations of missing values](../scan/deep.md#combinations-of-missing-values). |
| Structure of the JSON | The lengths of the arrays of a field (every length, the quantiles) and the sets of keys the objects have, with the keys each set lacks; the sets of keys of the records themselves sit in the dataset panel only. | Counts are exact. A list of sets that says it is not complete counts at least that many sets. It shows that objects differ, not why. |
| Long texts | The words, lines and digits of the texts by powers of two and by tenth of the characters, and the distinct texts told apart by a 128-bit fingerprint with the ones found most often, by digest. | The fingerprint count carries its own label: two different texts are taken for one only if their digests collide. The texts themselves are never kept. |
| Sensitive columns without a value | The masks of a masked column and their exact counts, and for addresses and phone numbers the count by class. | No value is listed, and no count below the floor of `deep.sensitive.min_count`: masks and classes with fewer values are summed up. The card is not printed for a column that hides its values, and the analysis is off until `deep.sensitive.enabled` is set. |
| Read from the Scan | On a column page only: the quartiles of the lengths, the values outside the listed frequencies, the dominant unit, the dates by decade and the empty periods. | Computed from the document, without reading the source. |

Every figure carries its own label (see [How counts are
qualified](#how-counts-are-qualified)), because one card can hold exact counts beside
an estimated median: when the distinct numbers pass `deep.measures.max_values`, counts,
sums and extremes stay exact and the quantiles are estimates between certain bounds.
A card from a report built from a scan document says which figures come from the values
the Scan kept.

When the unambiguous values of a column prove how its ambiguous ones are written, the
card says it: *150 read as DMY, proved by 150 unambiguous dates* for dates, or *75 with
the decimal comma convention, proved by 150 unambiguous values* for numbers. The
ambiguous values are then counted with the others. Values of a column with an exposure
of `mask` or `hide` are never listed.

## Second pass

**Purpose:** say what the second pass added to the report and what it left out. The
report runs it by itself for the analyses that are useful and cheap; `tabalyst
report --deep` forces it. The section is absent from a report made before the
second pass existed.

| Report part | Meaning | What to check |
| --- | --- | --- |
| Introduction | Who decided (automatic, forced or off) and how the second pass ended. | A report built from a scan document reads no source and says so. |
| Computed, Not computed | Analyses with a result, and those skipped or failed. | A skipped analysis says why in its row. |
| Already answered, Not selected | Analyses the scan already answers, and those the planner left out. | The reasons are listed under the table: too little benefit, a mixed type, a value too long for an exact set. |
| Table | Each analysis with its status, what it found and its accuracy. | Exact counts are marked exact; a stopped distinct count is a lower bound. |
| Footnote | Whether the source was read again and checked against the digest of the scan. | The source is checked, so no result mixes two versions of the file. |

The results of the later analyses are laid out in [Insights](#insights). The second
pass also completes figures elsewhere: the exact distinct count of a
column the scan stopped counting (marked *2nd pass*), the median of a numeric
column, the validated occurrences of each pattern and the distribution of dates
over time.

## Limits and diagnostics

**Purpose:** make incomplete measures and technical scan events visible.

| Report column | Meaning | What to check |
| --- | --- | --- |
| Field, Measure | Where and which measure stopped. A dataset-level measure has no field. | Check whether the affected measure is needed for your conclusion. |
| Reason, Limit | Why it stopped and the configured bound. | Adjust the relevant [scan limit](../reference/configuration.md#limits) if needed. |
| At least | A proven lower bound, when one is available. | Do not treat it as an estimate of the final count. |

The section also lists **Diagnostics** (code, level, count and bounded record
locations), **Untracked observations** beyond the field limit, and
**Truncated by depth** observations beyond the reader depth limit.

## Analysis settings

**Purpose:** reproduce and interpret the report. This final section gives the
effective scope, missing markers, normalization, type and date rules, detector
thresholds, exposure policy, value representation, row sample and source
SHA-256, and for the identifier columns the rule version, the sources of the
copies of rows actually used and the Dedup reports read or refused. Consult it whenever a count or match differs from your expectation;
the [configuration reference](../reference/configuration.md) explains how to
change the settings.

## Glossary

The last section of the report explains its words in plain language: accuracy,
median, purity, salience, functional dependency and others. It is the same in every
report and works without a connection.

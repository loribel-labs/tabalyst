---
title: Types and patterns
description: Tell apart the five kinds of type Tabalyst Scan and Report give a column, from the native type of a value to the classification and the patterns.
---

**Tabalyst Scan** describes each field with five separate answers, and
**Tabalyst Report** shows them in different places. They never replace one
another: a column of email addresses has the native type `string`, the
inferred type `text`, the detector interpretation `email` and the
classification type **Email**, and its values can follow a discovered pattern.

| Question | Answer | Values | In the Report | In the JSON |
| --- | --- | --- | --- | --- |
| How was each value stored in the source? | **Native type** | `string`, `integer`, `number`, `boolean`, `null`, `object`, `array` | Column page | Scan `native_types` |
| Which family do the present values belong to? | **Inferred type** | `integer`, `number`, `date`, `boolean`, `text`, `mixed`, `empty`, and `complex` in the Report | Columns table, **Inferred type** | Scan `technical_type`, Report `inferred_type` |
| Which shapes did a detector recognize? | **Detector interpretation** | `email`, `url`, `date`, `currency`... and `pattern:<id>` | **Detectors and formats** | Scan `interpretations` and `detectors` |
| What is the column? | **Classification**: a family and a type | 9 families and 28 types, such as Unique ID, Enum, Email or Text / Short string | Columns table, **Type** | `classification` |
| What structure do the text values follow? | **Discovered patterns** | Formats, patterns and families, such as `'INV-'9999` | **Patterns** | Scan `patterns` |

Each answer is computed from the one before it. The reader gives the native
type. The inferred type reads the native types and the `number`, `date` and
`boolean` rules. The detectors test the values for known shapes. The
classification reads the inferred type, the detectors, the lengths, the
cardinality and the column name, and decides one type. The pattern discovery
runs on the sampled text values and adds the `single_pattern` or
`multiple_patterns` trait to the classification.

## Same column, five answers

A scan of 600 rows gives, with the default settings:

| Column and values | Native type | Inferred type | Detector interpretation | Type (classification) | Discovered pattern |
| --- | --- | --- | --- | --- | --- |
| `customer_id`: `C-0001` to `C-0600` | `string` | `text` | none | Unique ID, a candidate | `'C-0'999` |
| `email`: `user1@example.com`... | `string` | `text` | `email` | Email | `'user'999'@example.com'` and others |
| `amount`: `713.67 EUR`... | `string` | `text` | `currency` | Currency | `999.99 'EUR'` and others |
| `created_at`: `2026-10-09T12:56Z`... | `string` | `text` | `date` | Datetime | `'2026-10-'99'T12:'99'Z'` |
| `comment`: free text, median length of about 80 characters | `string` | `text` | none | Text / Long string | none: free text has low relevance |

The inferred type `date` covers calendar dates only: date-times and times stay
`text` there, and the classification gives them their temporal type.

## Pages

- [Types](types.md): native and inferred types, detector interpretations, the
  classification with its 28 types, lengths and long texts, and the measures
  kept for each family of values.
- [Recognized patterns](patterns.md): every built-in detector, custom pattern
  detectors, discovered patterns and how to read detector evidence.
- [Reading a report](../../report/read-report.md) explains the HTML tables;
  the [Scan format](../../scan/format.md) and the
  [Report JSON profile](../../report/json-profile.md) give the
  machine-readable fields.

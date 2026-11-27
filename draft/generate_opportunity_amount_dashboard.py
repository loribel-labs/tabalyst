"""Générateur de dashboard HTML Apache ECharts pour `opportunity_amount`.

Lit exclusivement le rapport JSON Tabalyst (`crm-contacts.json`) sans
accéder au fichier CSV source, et produit un tableau de bord HTML autonome
exploitant l'ensemble des métriques et analyses approfondies disponibles pour
`opportunity_amount` (histogrammes linéaire, logarithmique et par quantiles,
statistiques de forme, segments `category_stats`, profil des valeurs, dérive
positionnelle, co-absence et contexte temporel).

Usage :
    python generate_opportunity_amount_dashboard.py
    python generate_opportunity_amount_dashboard.py --input crm-contacts.json --output opportunity_amount_dashboard.html
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

ECHARTS_VERSION = "5.6.0"
ECHARTS_CDN = f"https://cdn.jsdelivr.net/npm/echarts@{ECHARTS_VERSION}/dist/echarts.min.js"

DEFAULT_INPUT = Path(__file__).resolve().parent / "crm-contacts.json"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "opportunity_amount_dashboard.html"


def _find_field(report: dict[str, Any], name: str) -> dict[str, Any]:
    """Retourne le bloc `field` correspondant au nom de colonne demandé."""
    for ds in report.get("datasets", []):
        for field in ds.get("fields", []):
            if field.get("name") == name:
                return field
    raise KeyError(f"Champ {name!r} introuvable dans le rapport JSON.")


def _find_analyses(
    report: dict[str, Any],
    analyzer: str,
    field_id: str | None = None,
    partner_id: str | None = None,
) -> list[dict[str, Any]]:
    """Filtre les analyses approfondies complètes selon analyseur/champ/partenaire."""
    deep = (report.get("analyses") or {}).get("deep") or {}
    out: list[dict[str, Any]] = []
    for item in deep.get("analyses", []):
        if item.get("status") != "complete":
            continue
        if item.get("analyzer") != analyzer:
            continue
        if field_id is not None and item.get("field") != field_id:
            continue
        if partner_id is not None and item.get("partner") != partner_id:
            continue
        out.append(item)
    return out


def _bins_from_result(res: dict[str, Any]) -> list[dict[str, float | int]]:
    """Convertit `{edges, counts}` Tabalyst en liste de classes `{from, to, count}`."""
    edges = res.get("edges") or []
    counts = res.get("counts") or []
    return [
        {
            "from": float(edges[i]),
            "to": float(edges[i + 1]),
            "count": int(counts[i]),
        }
        for i in range(min(len(counts), max(0, len(edges) - 1)))
    ]


def _extract_histogram_payload(res: dict[str, Any]) -> dict[str, Any]:
    """Normalise un bloc histogramme (linéaire, log ou equal_count)."""
    return {
        "strategy": res.get("strategy"),
        "count": int(res.get("count", 0)),
        "min": float(res.get("min", 0.0)),
        "max": float(res.get("max", 0.0)),
        "outside": res.get("outside", {"below": 0, "above": 0}),
        "median": res.get("median"),
        "quantiles": res.get("quantiles", []),
        "bins": _bins_from_result(res),
    }


def _extract_category_stats(analyses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extrait les dimensions `category_stats` associées à `opportunity_amount`."""
    dimensions: list[dict[str, Any]] = []
    for item in analyses:
        res = item["result"]
        classes = res["categories"]["classes"]
        raw_groups = res["groups"]
        edges = [float(x) for x in res["bins"]["edges"]]
        groups: list[dict[str, Any]] = []
        for cls, grp in zip(classes, raw_groups):
            count = int(grp.get("count", 0))
            if count == 0:
                continue
            groups.append({
                "label": str(cls["label"]),
                "kind": cls.get("kind", "value"),
                "rows": int(grp.get("rows", 0)),
                "count": count,
                "missing": int(grp.get("value_missing", 0)),
                "min": grp.get("min"),
                "max": grp.get("max"),
                "sum": grp.get("sum"),
                "mean": grp.get("mean"),
                "std": grp.get("std"),
                "median": (grp.get("median") or {}).get("value"),
                "quantiles": grp.get("quantiles", []),
                "counts": [int(c) for c in grp.get("counts", [])],
            })
        dimensions.append({
            "field": res["categories"]["display"],
            "field_id": res["categories"]["field"],
            "counted": int(res["counted"]),
            "rows": int(res["rows"]),
            "excluded": res["excluded"],
            "association": res.get("association") or {},
            "edges": edges,
            "groups": groups,
        })
    dimensions.sort(
        key=lambda d: float((d["association"] or {}).get("eta_squared") or 0.0),
        reverse=True,
    )
    return dimensions


def _extract_missing_context(
    report: dict[str, Any],
    field_id: str,
    field_names: dict[str, str],
) -> dict[str, Any]:
    """Extrait la matrice de co-absence et les motifs impliquant `field_id`."""
    matrix_items = _find_analyses(report, "missing_matrix", field_id=field_id)
    matrix: list[dict[str, Any]] = []
    if matrix_items:
        for row in matrix_items[0]["result"].get("listed", []):
            matrix.append({
                "field_id": row["field"],
                "field": row["display"],
                "partner_missing": int(row["missing"]),
                "both_missing": int(row["both"]),
            })

    patterns_items = _find_analyses(report, "missing_patterns")
    patterns: list[dict[str, Any]] = []
    complete_records = 0
    if patterns_items:
        res = patterns_items[0]["result"]
        complete_records = int(res.get("complete_records", 0))
        for p in res.get("listed", []):
            cols = p.get("columns", [])
            if field_id in cols:
                patterns.append({
                    "columns": [field_names.get(c, c) for c in cols],
                    "count": int(p["count"]),
                    "includes_amount": True,
                })

    return {
        "complete_records": complete_records,
        "matrix": matrix,
        "patterns": patterns,
    }


def _extract_temporal_context(
    report: dict[str, Any],
    field_names: dict[str, str],
    amount_field: dict[str, Any],
    missing_ctx: dict[str, Any],
) -> dict[str, Any]:
    """Extrait les séries temporelles disponibles et documente l'absence de `date x montant`."""
    # Vérifie dynamiquement si une analyse temporelle croise column_24 avec une date.
    deep_list = ((report.get("analyses") or {}).get("deep") or {}).get("analyses") or []
    amount_id = amount_field["id"]
    date_field_ids = {
        fid for fid, name in field_names.items()
        if name in ("created_at", "last_activity_at", "opportunity_close_date")
    }
    has_amount_by_date = any(
        a.get("status") == "complete"
        and a.get("analyzer") not in ("missing_matrix", "missing_patterns")
        and amount_id in (a.get("field"), a.get("partner"))
        and ((a.get("field") in date_field_ids) or (a.get("partner") in date_field_ids))
        for a in deep_list
    )

    series: list[dict[str, Any]] = []
    for item in _find_analyses(report, "temporal_distribution"):
        res = item["result"]
        series.append({
            "field_id": item["field"],
            "field": item["display"],
            "granularity": res.get("granularity", "month"),
            "first": res.get("first"),
            "last": res.get("last"),
            "count": int(res.get("count", 0)),
            "periods": res.get("periods", []),
        })

    # Co-présence exacte entre opportunity_amount et opportunity_close_date
    total_records = int(amount_field["occurrences"])
    amt_missing = int(amount_field["missing"]["count"])
    amt_present = int(amount_field["values"]["count"])
    close_entry = next(
        (m for m in missing_ctx["matrix"] if m["field"] == "opportunity_close_date"),
        None,
    )
    copresence = None
    if close_entry is not None:
        close_missing = close_entry["partner_missing"]
        both_missing = close_entry["both_missing"]
        close_present = total_records - close_missing
        both_present = total_records - amt_missing - close_missing + both_missing
        copresence = {
            "total_records": total_records,
            "both_present": both_present,
            "amount_only": amt_present - both_present,
            "close_date_only": close_present - both_present,
            "both_missing": both_missing,
        }

    return {
        "has_amount_by_date": has_amount_by_date,
        "series": series,
        "copresence_with_close_date": copresence,
    }


def extract_dashboard_data(report: dict[str, Any], source_path: Path) -> dict[str, Any]:
    """Assemble toutes les données utiles à `opportunity_amount` depuis le JSON."""
    dataset = report["datasets"][0]
    field_names = {f["id"]: f["name"] for f in dataset["fields"]}
    oa = _find_field(report, "opportunity_amount")
    field_id = oa["id"]

    num = oa["numeric"]["value"]
    missing = oa["missing"]
    values = oa["values"]

    hist_analyses = _find_analyses(report, "numeric_histogram", field_id=field_id)
    if not hist_analyses:
        raise RuntimeError("Analyse `numeric_histogram` introuvable pour opportunity_amount.")
    linear_hist = _extract_histogram_payload(hist_analyses[0]["result"])

    shape_analyses = _find_analyses(report, "numeric_shape", field_id=field_id)
    if not shape_analyses:
        raise RuntimeError("Analyse `numeric_shape` introuvable pour opportunity_amount.")
    shape_res = shape_analyses[0]["result"]
    log_hist = _extract_histogram_payload(shape_res["log"])
    eq_hist = _extract_histogram_payload(shape_res["equal_count"])

    cat_stats = _extract_category_stats(
        _find_analyses(report, "category_stats", partner_id=field_id)
    )
    drift_items = _find_analyses(report, "position_drift", field_id=field_id)
    position_drift = drift_items[0]["result"] if drift_items else None

    char_items = _find_analyses(report, "character_profile", field_id=field_id)
    char_profile = char_items[0]["result"] if char_items else None

    missing_ctx = _extract_missing_context(report, field_id, field_names)
    temporal_ctx = _extract_temporal_context(report, field_names, oa, missing_ctx)

    src = report.get("source", {})
    rep = report.get("report", {})
    gen = rep.get("generator", {})

    return {
        "meta": {
            "json_file": source_path.name,
            "source_file": src.get("name", ""),
            "source_sha256": src.get("sha256", ""),
            "generator": f"{gen.get('name', 'tabalyst')} {gen.get('version', '')}".strip(),
            "generated_at": rep.get("generated_at", ""),
            "records": int(dataset["record_count"]),
            "columns": int(len(dataset["fields"])),
        },
        "overview": {
            "records": int(oa["occurrences"]),
            "present": int(values["count"]),
            "missing": int(missing["count"]),
            "missing_components": missing["components"],
            "distinct": int(values["cardinality"]["value"]),
            "min": float(num["min"]),
            "max": float(num["max"]),
            "sum": float(num["sum"]),
            "mean": float(num["mean"]),
            "std": float(num["population_std"]),
            "variance": float(num["population_variance"]),
            "median": float(num["median"]["value"]),
            "positive": int(num["positive"]),
            "negative": int(num["negative"]),
            "zero": int(num["zero"]),
            "integral_decimals": int(num["integral_decimals"]),
            "fractional_decimals": int(values["count"]) - int(num["integral_decimals"]),
            "first": values.get("first"),
            "last": values.get("last"),
        },
        "shape": {
            "moments": shape_res["moments"],
            "tukey": shape_res["tukey"],
            "scale": shape_res["scale"],
        },
        "histograms": {
            "linear": linear_hist,
            "log": log_hist,
            "equal_count": eq_hist,
        },
        "category_stats": cat_stats,
        "frequencies": {
            "distinct": int(values["frequencies"]["value"]["distinct"]),
            "listed": values["frequencies"]["value"]["listed"],
            "samples": values.get("samples", {}).get("listed", []),
        },
        "strings": {
            "lengths": oa["string_lengths"]["value"],
            "characters": char_profile,
        },
        "position_drift": position_drift,
        "missing": missing_ctx,
        "temporal": temporal_ctx,
    }


_CSS = r"""
:root {
  color-scheme: light;
  --bg: #f3f4f6;
  --surface: #ffffff;
  --surface-alt: #f8fafc;
  --border: #e2e8f0;
  --grid: #eef2f6;
  --text: #0f172a;
  --text-2: #475569;
  --muted: #64748b;
  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.12);
  --s1: #2563eb;
  --s2: #ea580c;
  --s3: #0d9488;
  --s4: #7c3aed;
  --warn-bg: #fffbeb;
  --warn-border: #f59e0b;
  --warn-text: #92400e;
  --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 1px 2px rgba(15, 23, 42, 0.04);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --bg: #0b1120;
    --surface: #111827;
    --surface-alt: #1e293b;
    --border: #263144;
    --grid: #1f2937;
    --text: #f1f5f9;
    --text-2: #cbd5e1;
    --muted: #94a3b8;
    --accent: #3b82f6;
    --accent-soft: rgba(59, 130, 246, 0.18);
    --s1: #3b82f6;
    --s2: #f97316;
    --s3: #14b8a6;
    --s4: #a78bfa;
    --warn-bg: rgba(245, 158, 11, 0.12);
    --warn-border: #d97706;
    --warn-text: #fcd34d;
    --shadow: 0 1px 3px rgba(0, 0, 0, 0.35);
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #0b1120;
  --surface: #111827;
  --surface-alt: #1e293b;
  --border: #263144;
  --grid: #1f2937;
  --text: #f1f5f9;
  --text-2: #cbd5e1;
  --muted: #94a3b8;
  --accent: #3b82f6;
  --accent-soft: rgba(59, 130, 246, 0.18);
  --s1: #3b82f6;
  --s2: #f97316;
  --s3: #14b8a6;
  --s4: #a78bfa;
  --warn-bg: rgba(245, 158, 11, 0.12);
  --warn-border: #d97706;
  --warn-text: #fcd34d;
  --shadow: 0 1px 3px rgba(0, 0, 0, 0.35);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font: 14px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
.container {
  max-width: 1440px;
  margin: 0 auto;
  padding: 24px 20px 56px;
}
header.top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}
h1 {
  margin: 0 0 4px;
  font-size: 1.65rem;
  letter-spacing: -0.02em;
}
.subtitle {
  margin: 0;
  color: var(--text-2);
  max-width: 80ch;
}
.meta-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-2);
  font-size: 0.78rem;
}
.pill b { color: var(--text); }
button, select {
  font: inherit;
  font-size: 0.85rem;
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 6px 12px;
  cursor: pointer;
}
button:hover, select:hover { border-color: var(--accent); }
button.active, button[aria-pressed="true"] {
  background: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
  font-weight: 600;
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(215px, 1fr));
  gap: 12px;
  margin-bottom: 24px;
}
.kpi {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 16px;
  box-shadow: var(--shadow);
}
.kpi .label {
  font-size: 0.78rem;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.kpi .value {
  font-size: 1.42rem;
  font-weight: 700;
  margin: 4px 0 2px;
  font-variant-numeric: tabular-nums;
}
.kpi .sub {
  font-size: 0.8rem;
  color: var(--text-2);
}
section.block {
  margin-top: 26px;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.section-head h2 {
  margin: 0;
  font-size: 1.18rem;
}
.section-head p {
  margin: 0;
  color: var(--muted);
  font-size: 0.85rem;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px;
  box-shadow: var(--shadow);
}
.card h3 {
  margin: 0 0 4px;
  font-size: 0.98rem;
}
.card .card-sub {
  margin: 0 0 12px;
  color: var(--muted);
  font-size: 0.82rem;
}
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
}
.toolbar .sep {
  width: 1px;
  height: 22px;
  background: var(--border);
  margin: 0 4px;
}
.toolbar label {
  font-size: 0.82rem;
  color: var(--text-2);
}
.segmented {
  display: inline-flex;
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
}
.segmented button {
  border: 0;
  border-right: 1px solid var(--border);
  border-radius: 0;
}
.segmented button:last-child { border-right: 0; }
.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}
@media (max-width: 1080px) {
  .grid-3 { grid-template-columns: 1fr; }
}
@media (max-width: 900px) {
  .grid-2 { grid-template-columns: 1fr; }
}
.chart-box { width: 100%; height: 430px; }
.chart-sm { width: 100%; height: 300px; }
.chart-md { width: 100%; height: 360px; }
.notice {
  border: 1px solid var(--warn-border);
  background: var(--warn-bg);
  color: var(--warn-text);
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 0.86rem;
  margin-bottom: 14px;
}
.stat-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
  font-size: 0.8rem;
  color: var(--text-2);
}
.stat-badge {
  background: var(--surface-alt);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 4px 8px;
  font-variant-numeric: tabular-nums;
}
.table-wrap {
  overflow-x: auto;
  max-height: 420px;
  border: 1px solid var(--border);
  border-radius: 8px;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.83rem;
  font-variant-numeric: tabular-nums;
}
th, td {
  padding: 6px 10px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  white-space: nowrap;
}
th {
  position: sticky;
  top: 0;
  background: var(--surface-alt);
  color: var(--text-2);
  font-weight: 600;
  z-index: 1;
}
td.num, th.num { text-align: right; }
footer {
  margin-top: 32px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-size: 0.8rem;
}
"""

_DASHBOARD_JS = r"""
const D = __DATA__;
const root = document.documentElement;
const charts = [];

const fmtInt = n => n == null ? '–' : Math.round(Number(n)).toLocaleString('fr-FR');
const fmtDec = (n, d = 2) => n == null ? '–' : Number(n).toLocaleString('fr-FR', {
  minimumFractionDigits: d, maximumFractionDigits: d
});
const fmtPct = (x, d = 2) => x == null ? '–' : (Number(x) * 100).toLocaleString('fr-FR', {
  minimumFractionDigits: d, maximumFractionDigits: d
}) + ' %';
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const compactNum = v => {
  const a = Math.abs(v);
  if (a >= 1e9) return fmtDec(v / 1e9, 2) + ' Md';
  if (a >= 1e6) return fmtDec(v / 1e6, 2) + ' M';
  if (a >= 1e3) return fmtDec(v / 1e3, a >= 1e4 ? 0 : 1) + ' k';
  return fmtDec(v, 0);
};

function css(name) {
  return getComputedStyle(root).getPropertyValue(name).trim();
}
function tokens() {
  return {
    bg: css('--bg'),
    surface: css('--surface'),
    border: css('--border'),
    grid: css('--grid'),
    text: css('--text'),
    text2: css('--text-2'),
    muted: css('--muted'),
    accent: css('--accent'),
    s1: css('--s1'),
    s2: css('--s2'),
    s3: css('--s3'),
    s4: css('--s4'),
    font: getComputedStyle(document.body).fontFamily,
  };
}
function baseTooltip(t) {
  return {
    backgroundColor: t.surface,
    borderColor: t.border,
    borderWidth: 1,
    textStyle: { color: t.text, fontFamily: t.font, fontSize: 12 },
    extraCssText: 'border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,0.16);',
  };
}
function registerChart(elId, builder) {
  const el = document.getElementById(elId);
  const instance = echarts.init(el, null, { renderer: 'canvas' });
  const entry = { instance, builder };
  charts.push(entry);
  instance.setOption(builder(tokens()), true);
  return entry;
}
function refreshChart(entry) {
  entry.instance.setOption(entry.builder(tokens()), true);
}
function refreshAll() {
  const t = tokens();
  charts.forEach(c => c.instance.setOption(c.builder(t), true));
}
window.addEventListener('resize', () => charts.forEach(c => c.instance.resize()));
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', refreshAll);

// Theme toggle
(function initTheme() {
  const btn = document.getElementById('theme-toggle');
  try {
    const saved = localStorage.getItem('oa-dash-theme');
    if (saved) root.dataset.theme = saved;
  } catch (e) {}
  const isDark = () => root.dataset.theme
    ? root.dataset.theme === 'dark'
    : window.matchMedia('(prefers-color-scheme: dark)').matches;
  const sync = () => { btn.textContent = isDark() ? 'Thème clair' : 'Thème sombre'; };
  sync();
  btn.addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    try { localStorage.setItem('oa-dash-theme', root.dataset.theme); } catch (e) {}
    sync();
    refreshAll();
  });
})();

// =========================================================================
// Helpers histogrammes
// =========================================================================
function groupBins(bins, targetCount) {
  const k = Math.max(1, Math.floor(bins.length / targetCount));
  if (k <= 1) return bins;
  const out = [];
  for (let i = 0; i < bins.length; i += k) {
    const slice = bins.slice(i, i + k);
    out.push({
      from: slice[0].from,
      to: slice[slice.length - 1].to,
      count: slice.reduce((acc, b) => acc + b.count, 0),
    });
  }
  return out;
}

function makeMarkers(t, includeTukey) {
  const ov = D.overview;
  const tukey = D.shape.tukey;
  const q1 = tukey.q1.value;
  const q3 = tukey.q3.value;
  const fence15 = tukey.fences.find(f => f.factor === 1.5);
  const fence30 = tukey.fences.find(f => f.factor === 3.0);

  const lines = [
    {
      xAxis: ov.median,
      lineStyle: { color: t.s3, width: 2, type: 'solid' },
      label: { formatter: 'Médiane ' + fmtInt(ov.median), color: t.s3, fontSize: 11, position: 'insideEndTop' },
    },
    {
      xAxis: ov.mean,
      lineStyle: { color: t.s2, width: 2, type: 'dashed' },
      label: { formatter: 'Moyenne ' + fmtInt(ov.mean), color: t.s2, fontSize: 11, position: 'insideMiddleTop' },
    },
  ];
  if (includeTukey && fence15) {
    lines.push({
      xAxis: fence15.high,
      lineStyle: { color: '#eab308', width: 1.5, type: 'dotted' },
      label: { formatter: '1,5×IQR (' + fmtInt(fence15.high) + ')', color: '#eab308', fontSize: 10, position: 'insideEndBottom' },
    });
  }
  if (includeTukey && fence30) {
    lines.push({
      xAxis: fence30.high,
      lineStyle: { color: '#ef4444', width: 1.5, type: 'dotted' },
      label: { formatter: '3×IQR (' + fmtInt(fence30.high) + ')', color: '#ef4444', fontSize: 10, position: 'insideStartBottom' },
    });
  }
  return {
    lines,
    iqrArea: [[{ xAxis: q1 }, { xAxis: q3 }]],
  };
}

// =========================================================================
// 1. Explorateur principal d'histogrammes (Linear / Log / Equal-count)
// =========================================================================
const histState = {
  mode: 'linear',      // 'linear' | 'log' | 'equal_count'
  bins: 100,           // 100 | 50 | 25 | 20 | 10
  yScale: 'value',     // 'value' | 'log'
  eqView: 'index',     // 'index' (100 tranches de quantiles) | 'density' (densité sur axe valeur)
  cumul: true,
  markers: true,
};

function buildMainHistOption(t) {
  const total = D.overview.present;
  const mode = histState.mode;
  const rawBins = D.histograms[mode].bins;
  const B = groupBins(rawBins, histState.bins);

  // Cas 1 : equal_count en mode "index" (chaque barre = 1 tranche quantile lisible)
  if (mode === 'equal_count' && histState.eqView === 'index') {
    const labels = B.map((b, idx) => '#' + (idx + 1) + ' [' + compactNum(b.from) + ' ; ' + compactNum(b.to) + '[');
    const counts = B.map(b => b.count);
    let cum = 0;
    const cumPct = counts.map(c => { cum += c; return +(cum * 100 / total).toFixed(2); });

    const series = [{
      name: 'Opportunités',
      type: 'bar',
      data: counts,
      itemStyle: { color: t.s4, borderRadius: [3, 3, 0, 0] },
      barMaxWidth: 26,
    }];
    if (histState.cumul) {
      series.push({
        name: 'Cumul (%)',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        symbol: 'none',
        lineStyle: { color: t.s2, width: 2 },
        data: cumPct,
      });
    }
    return {
      animationDuration: 250,
      textStyle: { fontFamily: t.font },
      grid: { left: 56, right: histState.cumul ? 54 : 20, top: 44, bottom: 72 },
      tooltip: {
        ...baseTooltip(t),
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: items => {
          const i = items[0].dataIndex;
          const b = B[i];
          const w = b.to - b.from;
          const dens = w > 0 ? (b.count / (w / 1000)) : 0;
          return '<b>Tranche quantile #' + (i + 1) + ' / ' + B.length + '</b><br>'
            + 'Intervalle : [' + fmtDec(b.from, 2) + ' ; ' + fmtDec(b.to, 2) + '[<br>'
            + 'Largeur : ' + fmtDec(w, 2) + '<br>'
            + 'Effectif : <b>' + fmtInt(b.count) + '</b> (' + fmtPct(b.count / total, 2) + ')<br>'
            + 'Densité : ' + fmtDec(dens, 1) + ' opp. / 1 000<br>'
            + 'Cumul : ' + fmtDec(cumPct[i], 2) + ' %';
        },
      },
      legend: { top: 4, textStyle: { color: t.text2 } },
      dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 10, height: 20 }],
      xAxis: {
        type: 'category',
        data: labels,
        axisLabel: { color: t.muted, interval: Math.max(0, Math.floor(B.length / 10) - 1), rotate: 18 },
        axisLine: { lineStyle: { color: t.border } },
      },
      yAxis: [
        {
          type: histState.yScale === 'log' ? 'log' : 'value',
          min: histState.yScale === 'log' ? 1 : 0,
          name: 'Effectif',
          nameTextStyle: { color: t.muted },
          axisLabel: { color: t.muted, formatter: v => fmtInt(v) },
          splitLine: { lineStyle: { color: t.grid } },
        },
        {
          type: 'value',
          min: 0,
          max: 100,
          show: histState.cumul,
          name: 'Cumul %',
          nameTextStyle: { color: t.muted },
          axisLabel: { color: t.muted, formatter: '{value} %' },
          splitLine: { show: false },
        },
      ],
      series,
    };
  }

  // Cas 2 : Barres géométriques exactes [from, to] sur axe valeur ou log
  const isLogX = mode === 'log';
  const isDensity = mode === 'equal_count' && histState.eqView === 'density';
  let cum = 0;
  const dataRows = B.map(b => {
    const w = Math.max(1e-9, b.to - b.from);
    const val = isDensity ? (b.count / (w / 1000)) : b.count;
    cum += b.count;
    return [b.from, b.to, val, b.count, +(cum * 100 / total).toFixed(2)];
  });
  const linePts = dataRows.map(r => [(r[0] + r[1]) / 2, r[4]]);
  const minPosVal = Math.max(0.01, Math.min(...dataRows.map(r => r[2] > 0 ? r[2] : 1)));
  const yType = (histState.yScale === 'log' && !isDensity) ? 'log' : 'value';
  const barColor = mode === 'linear' ? t.s1 : (mode === 'log' ? t.s3 : t.s4);

  const series = [{
    name: isDensity ? 'Densité (opp. / 1 000)' : 'Opportunités',
    type: 'custom',
    data: dataRows,
    encode: { x: [0, 1], y: 2 },
    itemStyle: { color: barColor },
    renderItem: (params, api) => {
      const yVal = api.value(2);
      const yBase = yType === 'log' ? 0.8 : 0;
      const a = api.coord([api.value(0), Math.max(yVal, yBase)]);
      const b = api.coord([api.value(1), yBase]);
      const rawW = b[0] - a[0];
      const gap = rawW > 5 ? 1 : 0;
      const h = Math.max(0, b[1] - a[1]);
      return {
        type: 'rect',
        shape: { x: a[0] + gap, y: a[1], width: Math.max(1, rawW - 2 * gap), height: h, r: [2, 2, 0, 0] },
        style: { fill: api.visual('color'), opacity: 0.9 },
        emphasis: { style: { opacity: 1 } },
      };
    },
  }];

  if (histState.cumul) {
    series.push({
      name: 'Cumul (%)',
      type: 'line',
      yAxisIndex: 1,
      smooth: true,
      symbol: 'none',
      lineStyle: { color: t.s2, width: 2 },
      data: linePts,
    });
  }

  if (histState.markers) {
    const mk = makeMarkers(t, true);
    series.push({
      name: 'Repères',
      type: 'line',
      data: [],
      silent: true,
      markArea: {
        silent: true,
        itemStyle: { color: t.text, opacity: 0.06 },
        label: { show: true, position: 'insideTop', color: t.text2, fontSize: 10, formatter: 'IQR [Q1–Q3]' },
        data: mk.iqrArea,
      },
      markLine: { silent: true, symbol: 'none', data: mk.lines },
    });
  }

  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 62, right: histState.cumul ? 54 : 24, top: 44, bottom: 72 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'item',
      formatter: p => {
        if (p.seriesType !== 'custom') return '';
        const [from, to, val, count, cpct] = p.value;
        return '<b>[' + fmtDec(from, 2) + ' ; ' + fmtDec(to, 2) + '[</b><br>'
          + 'Largeur : ' + fmtDec(to - from, 2) + '<br>'
          + 'Effectif : <b>' + fmtInt(count) + '</b> (' + fmtPct(count / total, 2) + ')<br>'
          + (isDensity ? 'Densité : <b>' + fmtDec(val, 2) + '</b> opp. / 1 000<br>' : '')
          + 'Cumul à cette classe : ' + fmtDec(cpct, 2) + ' %';
      },
    },
    legend: { top: 4, textStyle: { color: t.text2 } },
    dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 10, height: 20 }],
    xAxis: {
      type: isLogX ? 'log' : 'value',
      logBase: 10,
      min: D.overview.min,
      max: D.overview.max,
      name: isLogX ? 'Montant (échelle logarithmique)' : 'Montant',
      nameLocation: 'middle',
      nameGap: 28,
      nameTextStyle: { color: t.muted },
      axisLabel: { color: t.muted, formatter: compactNum, hideOverlap: true },
      axisLine: { lineStyle: { color: t.border } },
      splitLine: { show: isLogX, lineStyle: { color: t.grid } },
    },
    yAxis: [
      {
        type: yType,
        min: yType === 'log' ? Math.min(1, minPosVal) : 0,
        name: isDensity ? 'Densité / 1 000' : 'Opportunités',
        nameTextStyle: { color: t.muted },
        axisLabel: { color: t.muted, formatter: v => fmtInt(v) },
        splitLine: { lineStyle: { color: t.grid } },
      },
      {
        type: 'value',
        min: 0,
        max: 100,
        show: histState.cumul,
        name: 'Cumul %',
        nameTextStyle: { color: t.muted },
        axisLabel: { color: t.muted, formatter: '{value} %' },
        splitLine: { show: false },
      },
    ],
    series,
  };
}

// =========================================================================
// 2. Trois mini-vues comparatives (Normal, Log, Bins Quantiles)
// =========================================================================
function buildMiniCustomHist(t, key, color, logX) {
  const bins = D.histograms[key].bins;
  const total = D.overview.present;
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 48, right: 14, top: 22, bottom: 38 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'item',
      formatter: p => {
        const [f, to, c] = p.value;
        return '<b>[' + fmtDec(f, 0) + ' ; ' + fmtDec(to, 0) + '[</b><br>'
          + fmtInt(c) + ' (' + fmtPct(c / total, 2) + ')';
      },
    },
    xAxis: {
      type: logX ? 'log' : 'value',
      min: D.overview.min,
      max: D.overview.max,
      axisLabel: { color: t.muted, fontSize: 10, formatter: compactNum, hideOverlap: true },
      axisLine: { lineStyle: { color: t.border } },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: t.muted, fontSize: 10, formatter: compactNum },
      splitLine: { lineStyle: { color: t.grid } },
    },
    series: [{
      type: 'custom',
      data: bins.map(b => [b.from, b.to, b.count]),
      encode: { x: [0, 1], y: 2 },
      itemStyle: { color },
      renderItem: (params, api) => {
        const a = api.coord([api.value(0), api.value(2)]);
        const b = api.coord([api.value(1), 0]);
        return {
          type: 'rect',
          shape: { x: a[0], y: a[1], width: Math.max(1, b[0] - a[0]), height: Math.max(0, b[1] - a[1]) },
          style: { fill: api.visual('color'), opacity: 0.9 },
        };
      },
    }],
  };
}

function buildMiniEqualCount(t) {
  const bins = D.histograms.equal_count.bins;
  const total = D.overview.present;
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 46, right: 14, top: 22, bottom: 38 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      formatter: items => {
        const i = items[0].dataIndex;
        const b = bins[i];
        return '<b>Bin quantile #' + (i + 1) + '</b><br>[' + fmtDec(b.from, 0) + ' ; ' + fmtDec(b.to, 0) + '[<br>'
          + fmtInt(b.count) + ' (' + fmtPct(b.count / total, 2) + ')';
      },
    },
    xAxis: {
      type: 'category',
      data: bins.map((_, i) => '#' + (i + 1)),
      axisLabel: { color: t.muted, fontSize: 10, interval: 19 },
      axisLine: { lineStyle: { color: t.border } },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: t.muted, fontSize: 10, formatter: compactNum },
      splitLine: { lineStyle: { color: t.grid } },
    },
    series: [{
      type: 'bar',
      data: bins.map(b => b.count),
      itemStyle: { color: t.s4 },
    }],
  };
}

// =========================================================================
// 3. Boîte à moustaches & Quantiles (linéaire vs log vs exact Tukey)
// =========================================================================
function buildQuantileComparisonOption(t) {
  const tukey = D.shape.tukey;
  const ov = D.overview;
  const extractQ = h => {
    const m = Object.fromEntries(h.quantiles.map(q => [q.level, q.value]));
    return [m[0.05], m[0.25], m[0.5], m[0.75], m[0.95]];
  };
  const lin = extractQ(D.histograms.linear);
  const log = extractQ(D.histograms.log);
  const eq = extractQ(D.histograms.equal_count);
  const labels = ['P05', 'Q1 (P25)', 'Médiane (P50)', 'Q3 (P75)', 'P95'];
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 72, right: 20, top: 44, bottom: 32 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      valueFormatter: v => fmtDec(v, 2),
    },
    legend: { top: 4, textStyle: { color: t.text2 } },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { color: t.muted },
      axisLine: { lineStyle: { color: t.border } },
    },
    yAxis: {
      type: 'log',
      logBase: 10,
      name: 'Montant (log)',
      nameTextStyle: { color: t.muted },
      axisLabel: { color: t.muted, formatter: compactNum },
      splitLine: { lineStyle: { color: t.grid } },
    },
    series: [
      { name: 'Exact (JSON/Tukey)', type: 'bar', data: [null, tukey.q1.value, ov.median, tukey.q3.value, null], itemStyle: { color: t.text2 } },
      { name: 'Estimé (Linéaire)', type: 'bar', data: lin, itemStyle: { color: t.s1 } },
      { name: 'Estimé (Log)', type: 'bar', data: log, itemStyle: { color: t.s3 } },
      { name: 'Estimé (Equal-count)', type: 'bar', data: eq, itemStyle: { color: t.s4 } },
    ],
  };
}

// =========================================================================
// 4. Segments (category_stats)
// =========================================================================
const catState = { idx: 0, metric: 'mean' };

function getActiveCategoryDim() {
  return D.category_stats[catState.idx] || D.category_stats[0];
}

function buildCategoryBarOption(t) {
  const dim = getActiveCategoryDim();
  const groups = [...dim.groups];
  const metric = catState.metric;
  if (dim.field !== 'company_size' && dim.field !== 'opportunity_probability') {
    groups.sort((a, b) => (b[metric] || 0) - (a[metric] || 0));
  } else if (dim.field === 'opportunity_probability') {
    groups.sort((a, b) => {
      const na = Number(a.label), nb = Number(b.label);
      if (Number.isNaN(na) && Number.isNaN(nb)) return 0;
      if (Number.isNaN(na)) return 1;
      if (Number.isNaN(nb)) return -1;
      return na - nb;
    });
  } else {
    const order = ['1-10', '11-50', '51-200', '201-1000', '1001+'];
    groups.sort((a, b) => order.indexOf(a.label) - order.indexOf(b.label));
  }

  const labels = groups.map(g => g.label);
  const seriesMean = groups.map(g => g.mean);
  const seriesMed = groups.map(g => g.median);
  const seriesSum = groups.map(g => g.sum);
  const seriesCount = groups.map(g => g.count);

  const isVolume = metric === 'sum' || metric === 'count';
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 72, right: 20, top: 44, bottom: 52 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: items => {
        const g = groups[items[0].dataIndex];
        return '<b>' + dim.field + ' = ' + g.label + '</b><br>'
          + 'Effectif : <b>' + fmtInt(g.count) + '</b> (' + fmtPct(g.count / dim.counted, 1) + ')<br>'
          + 'Somme : <b>' + compactNum(g.sum) + '</b> (' + fmtPct(g.sum / D.overview.sum, 1) + ')<br>'
          + 'Moyenne : <b>' + fmtDec(g.mean, 2) + '</b><br>'
          + 'Médiane est. : ' + fmtDec(g.median, 2) + '<br>'
          + 'Min / Max : ' + fmtDec(g.min, 2) + ' / ' + fmtDec(g.max, 2);
      },
    },
    legend: { top: 4, textStyle: { color: t.text2 } },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { color: t.muted, rotate: labels.length > 10 ? 35 : 0 },
      axisLine: { lineStyle: { color: t.border } },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: t.muted, formatter: compactNum },
      splitLine: { lineStyle: { color: t.grid } },
    },
    series: isVolume
      ? [{
          name: metric === 'sum' ? 'Montant total' : 'Nombre d\'opportunités',
          type: 'bar',
          data: metric === 'sum' ? seriesSum : seriesCount,
          itemStyle: { color: t.s1, borderRadius: [4, 4, 0, 0] },
        }]
      : [
          {
            name: 'Moyenne',
            type: 'bar',
            data: seriesMean,
            itemStyle: { color: t.s1, borderRadius: [4, 4, 0, 0] },
          },
          {
            name: 'Médiane estimée',
            type: 'bar',
            data: seriesMed,
            itemStyle: { color: t.s3, borderRadius: [4, 4, 0, 0] },
          },
        ],
  };
}

function buildCategoryDistOption(t) {
  const dim = getActiveCategoryDim();
  const edges = dim.edges;
  const midpoints = [];
  for (let i = 0; i < edges.length - 1; i++) {
    midpoints.push([edges[i], edges[i + 1]]);
  }
  const topGroups = [...dim.groups]
    .filter(g => g.kind === 'value')
    .sort((a, b) => b.count - a.count)
    .slice(0, 6);
  const palette = [t.s1, t.s2, t.s3, t.s4, '#eab308', '#ec4899'];

  // Limite l'affichage aux tranches ayant au moins 1 observation sur les top groupes
  let lastNonZero = 0;
  topGroups.forEach(g => {
    g.counts.forEach((c, idx) => { if (c > 0 && idx > lastNonZero) lastNonZero = idx; });
  });
  const limit = Math.min(midpoints.length, lastNonZero + 2);
  const xLabels = midpoints.slice(0, limit).map(m => compactNum(m[0]) + '–' + compactNum(m[1]));

  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 52, right: 16, top: 44, bottom: 56 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      valueFormatter: v => fmtDec(v, 2) + ' %',
    },
    legend: { top: 4, textStyle: { color: t.text2 } },
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLabel: { color: t.muted, interval: Math.max(0, Math.floor(limit / 8) - 1), rotate: 20 },
      axisLine: { lineStyle: { color: t.border } },
    },
    yAxis: {
      type: 'value',
      name: 'Part du groupe (%)',
      nameTextStyle: { color: t.muted },
      axisLabel: { color: t.muted, formatter: '{value} %' },
      splitLine: { lineStyle: { color: t.grid } },
    },
    series: topGroups.map((g, idx) => ({
      name: g.label,
      type: 'line',
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 2, color: palette[idx % palette.length] },
      itemStyle: { color: palette[idx % palette.length] },
      data: g.counts.slice(0, limit).map(c => +(c * 100 / g.count).toFixed(2)),
    })),
  };
}

// =========================================================================
// 5. Top valeurs fréquentes & format texte
// =========================================================================
function buildTopValuesOption(t) {
  const items = D.frequencies.listed.slice(0, 25).slice().reverse();
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 82, right: 24, top: 16, bottom: 28 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: p => {
        const it = items[p[0].dataIndex];
        return '<b>' + it.value + '</b><br>' + fmtInt(it.count) + ' occurrences ('
          + fmtPct(it.count / D.overview.present, 3) + ')';
      },
    },
    xAxis: {
      type: 'value',
      axisLabel: { color: t.muted, formatter: fmtInt },
      splitLine: { lineStyle: { color: t.grid } },
    },
    yAxis: {
      type: 'category',
      data: items.map(x => x.value),
      axisLabel: { color: t.text2, fontSize: 11 },
      axisLine: { lineStyle: { color: t.border } },
    },
    series: [{
      type: 'bar',
      data: items.map(x => x.count),
      itemStyle: { color: t.s1, borderRadius: [0, 3, 3, 0] },
    }],
  };
}

function buildStructureOption(t) {
  const ov = D.overview;
  const lens = D.strings.lengths.length_histogram;
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: [
      { left: 54, right: 24, top: 38, height: '38%' },
      { left: 54, right: 24, top: '58%', bottom: 32 },
    ],
    tooltip: { ...baseTooltip(t), trigger: 'item' },
    xAxis: [
      {
        type: 'category',
        gridIndex: 0,
        data: lens.map(l => l.length + ' car.'),
        axisLabel: { color: t.muted },
        axisLine: { lineStyle: { color: t.border } },
      },
      {
        type: 'value',
        gridIndex: 1,
        max: ov.present,
        axisLabel: { color: t.muted, formatter: compactNum },
        splitLine: { lineStyle: { color: t.grid } },
      },
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        axisLabel: { color: t.muted, formatter: compactNum },
        splitLine: { lineStyle: { color: t.grid } },
      },
      {
        type: 'category',
        gridIndex: 1,
        data: ['Entiers (.00) vs Décimaux'],
        axisLabel: { color: t.muted },
        axisLine: { lineStyle: { color: t.border } },
      },
    ],
    series: [
      {
        name: 'Longueur chaîne',
        type: 'bar',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: lens.map(l => l.count),
        itemStyle: { color: t.s3, borderRadius: [4, 4, 0, 0] },
        label: { show: true, position: 'top', color: t.text2, formatter: p => fmtInt(p.value) },
      },
      {
        name: 'Entiers (.00)',
        type: 'bar',
        stack: 'dec',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: [ov.integral_decimals],
        itemStyle: { color: t.s1 },
        label: { show: true, position: 'inside', formatter: () => 'Entiers .00 : ' + fmtPct(ov.integral_decimals / ov.present, 1) },
      },
      {
        name: 'Centimes non nuls',
        type: 'bar',
        stack: 'dec',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: [ov.fractional_decimals],
        itemStyle: { color: t.s2 },
        label: { show: true, position: 'inside', formatter: () => 'Centimes : ' + fmtPct(ov.fractional_decimals / ov.present, 1) },
      },
    ],
  };
}

// =========================================================================
// 6. Dérive positionnelle & Co-absence
// =========================================================================
function buildDriftOption(t) {
  const slices = D.position_drift.slices;
  const labels = slices.map(s => compactNum(s.first_record) + '–' + compactNum(s.first_record + s.records - 1));
  const rates = slices.map(s => +(s.values * 100 / s.records).toFixed(2));
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 54, right: 20, top: 38, bottom: 42 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      formatter: items => {
        const s = slices[items[0].dataIndex];
        return '<b>Lignes ' + fmtInt(s.first_record) + ' à ' + fmtInt(s.first_record + s.records - 1) + '</b><br>'
          + 'Présents : <b>' + fmtInt(s.values) + '</b> (' + fmtPct(s.values / s.records, 2) + ')<br>'
          + 'Manquants : ' + fmtInt(s.missing);
      },
    },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { color: t.muted, rotate: 20 },
      axisLine: { lineStyle: { color: t.border } },
    },
    yAxis: {
      type: 'value',
      min: 28,
      max: 36,
      axisLabel: { color: t.muted, formatter: '{value} %' },
      splitLine: { lineStyle: { color: t.grid } },
    },
    series: [{
      name: 'Taux de présence',
      type: 'line',
      smooth: false,
      data: rates,
      lineStyle: { color: t.s1, width: 2.5 },
      itemStyle: { color: t.s1 },
      areaStyle: { color: t.s1, opacity: 0.12 },
      markLine: {
        silent: true,
        symbol: 'none',
        lineStyle: { color: t.s2, type: 'dashed' },
        data: [{ type: 'average', name: 'Moyenne' }],
      },
    }],
  };
}

function buildMissingPatternsOption(t) {
  const pats = D.missing.patterns.slice(0, 10).slice().reverse();
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 230, right: 28, top: 20, bottom: 28 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: items => {
        const p = pats[items[0].dataIndex];
        return '<b>' + p.columns.join(' + ') + '</b><br>'
          + fmtInt(p.count) + ' lignes (' + fmtPct(p.count / D.overview.records, 2) + ' du dataset)';
      },
    },
    xAxis: {
      type: 'value',
      axisLabel: { color: t.muted, formatter: compactNum },
      splitLine: { lineStyle: { color: t.grid } },
    },
    yAxis: {
      type: 'category',
      data: pats.map(p => p.columns.map(c => c.replace('opportunity_', 'opp.')).join(' + ')),
      axisLabel: { color: t.text2, fontSize: 11 },
      axisLine: { lineStyle: { color: t.border } },
    },
    series: [{
      type: 'bar',
      data: pats.map(p => p.count),
      itemStyle: { color: t.s2, borderRadius: [0, 4, 4, 0] },
      label: { show: true, position: 'right', color: t.muted, fontSize: 11, formatter: p => compactNum(p.value) },
    }],
  };
}

// =========================================================================
// 7. Contexte temporel disponible dans le JSON (volume mensuel)
// =========================================================================
function buildTemporalOption(t) {
  const seriesList = D.temporal.series;
  const allPeriods = Array.from(
    new Set(seriesList.flatMap(s => s.periods.map(p => p.period)))
  ).sort();
  const colors = {
    opportunity_close_date: t.s2,
    created_at: t.s1,
    last_activity_at: t.s3,
  };
  return {
    animationDuration: 250,
    textStyle: { fontFamily: t.font },
    grid: { left: 54, right: 20, top: 44, bottom: 72 },
    tooltip: {
      ...baseTooltip(t),
      trigger: 'axis',
      valueFormatter: v => v == null ? '–' : fmtInt(v) + ' enregistrements',
    },
    legend: { top: 4, textStyle: { color: t.text2 } },
    dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 10, height: 20 }],
    xAxis: {
      type: 'category',
      data: allPeriods,
      axisLabel: { color: t.muted, interval: 5 },
      axisLine: { lineStyle: { color: t.border } },
    },
    yAxis: {
      type: 'value',
      name: 'Volume mensuel',
      nameTextStyle: { color: t.muted },
      axisLabel: { color: t.muted, formatter: compactNum },
      splitLine: { lineStyle: { color: t.grid } },
    },
    series: seriesList.map(s => {
      const lookup = Object.fromEntries(s.periods.map(p => [p.period, p.count]));
      return {
        name: s.field,
        type: 'line',
        smooth: true,
        symbol: 'none',
        lineStyle: { width: s.field === 'opportunity_close_date' ? 2.5 : 1.7, color: colors[s.field] || t.s4 },
        itemStyle: { color: colors[s.field] || t.s4 },
        areaStyle: s.field === 'opportunity_close_date' ? { color: colors[s.field], opacity: 0.14 } : undefined,
        data: allPeriods.map(p => lookup[p] ?? null),
      };
    }),
  };
}

// =========================================================================
// Tables & interactions
// =========================================================================
function renderDataTable(tab) {
  const wrap = document.getElementById('data-table-wrap');
  const total = D.overview.present;
  if (tab === 'linear' || tab === 'log' || tab === 'equal_count') {
    const bins = D.histograms[tab].bins;
    let cum = 0;
    const rows = bins.map((b, idx) => {
      cum += b.count;
      const w = b.to - b.from;
      return `<tr>
        <td class="num">${idx + 1}</td>
        <td class="num">${fmtDec(b.from, 2)}</td>
        <td class="num">${fmtDec(b.to, 2)}</td>
        <td class="num">${fmtDec(w, 2)}</td>
        <td class="num">${fmtInt(b.count)}</td>
        <td class="num">${fmtPct(b.count / total, 2)}</td>
        <td class="num">${fmtPct(cum / total, 2)}</td>
      </tr>`;
    }).join('');
    wrap.innerHTML = `<table><thead><tr>
      <th class="num">#</th><th class="num">De</th><th class="num">À (exclu)</th>
      <th class="num">Largeur</th><th class="num">Effectif</th><th class="num">Part</th><th class="num">Cumul</th>
    </tr></thead><tbody>${rows}</tbody></table>`;
  } else if (tab === 'segments') {
    const dim = getActiveCategoryDim();
    const rows = dim.groups.map(g => `<tr>
      <td>${esc(g.label)}</td>
      <td class="num">${fmtInt(g.rows)}</td>
      <td class="num">${fmtInt(g.count)}</td>
      <td class="num">${fmtInt(g.missing)}</td>
      <td class="num">${fmtDec(g.sum, 2)}</td>
      <td class="num">${fmtDec(g.mean, 2)}</td>
      <td class="num">${fmtDec(g.median, 2)}</td>
      <td class="num">${fmtDec(g.min, 2)}</td>
      <td class="num">${fmtDec(g.max, 2)}</td>
    </tr>`).join('');
    wrap.innerHTML = `<table><thead><tr>
      <th>${esc(dim.field)}</th><th class="num">Lignes</th><th class="num">Montants</th>
      <th class="num">Vides</th><th class="num">Somme</th><th class="num">Moyenne</th>
      <th class="num">Médiane est.</th><th class="num">Min</th><th class="num">Max</th>
    </tr></thead><tbody>${rows}</tbody></table>`;
  } else {
    const rows = D.frequencies.listed.map((it, idx) => `<tr>
      <td class="num">${idx + 1}</td>
      <td class="num">${esc(it.value)}</td>
      <td class="num">${fmtInt(it.count)}</td>
      <td class="num">${fmtPct(it.count / total, 3)}</td>
    </tr>`).join('');
    wrap.innerHTML = `<table><thead><tr>
      <th class="num">Rang</th><th class="num">Valeur</th><th class="num">Occurrences</th><th class="num">Part</th>
    </tr></thead><tbody>${rows}</tbody></table>`;
  }
}

function updateSegmentMeta() {
  const dim = getActiveCategoryDim();
  const a = dim.association || {};
  document.getElementById('cat-assoc-meta').textContent =
    `Dimension : ${dim.field} · ${dim.groups.length} groupes · η² = ${fmtDec(a.eta_squared, 4)} · ε² = ${fmtDec(a.epsilon_squared, 4)} · score = ${fmtDec(a.score, 4)}`;
}

// Montage des graphiques
const mainHistEntry = registerChart('chart-main-hist', buildMainHistOption);
registerChart('chart-mini-linear', t => buildMiniCustomHist(t, 'linear', t.s1, false));
registerChart('chart-mini-log', t => buildMiniCustomHist(t, 'log', t.s3, true));
registerChart('chart-mini-equal', buildMiniEqualCount);
registerChart('chart-quantiles', buildQuantileComparisonOption);
const catBarEntry = registerChart('chart-cat-bar', buildCategoryBarOption);
const catDistEntry = registerChart('chart-cat-dist', buildCategoryDistOption);
registerChart('chart-top-values', buildTopValuesOption);
registerChart('chart-structure', buildStructureOption);
registerChart('chart-drift', buildDriftOption);
registerChart('chart-missing', buildMissingPatternsOption);
registerChart('chart-temporal', buildTemporalOption);

// Contrôles histogramme principal
function syncHistControls() {
  document.querySelectorAll('[data-hist-mode]').forEach(b => {
    b.classList.toggle('active', b.dataset.histMode === histState.mode);
  });
  document.getElementById('eq-view-wrap').style.display = histState.mode === 'equal_count' ? 'inline-flex' : 'none';
  document.getElementById('btn-cumul').setAttribute('aria-pressed', String(histState.cumul));
  document.getElementById('btn-markers').setAttribute('aria-pressed', String(histState.markers));
  document.getElementById('btn-ylog').setAttribute('aria-pressed', String(histState.yScale === 'log'));
  document.querySelectorAll('[data-eq-view]').forEach(b => {
    b.classList.toggle('active', b.dataset.eqView === histState.eqView);
  });
}

document.querySelectorAll('[data-hist-mode]').forEach(btn => {
  btn.addEventListener('click', () => {
    histState.mode = btn.dataset.histMode;
    syncHistControls();
    refreshChart(mainHistEntry);
  });
});
document.querySelectorAll('[data-eq-view]').forEach(btn => {
  btn.addEventListener('click', () => {
    histState.eqView = btn.dataset.eqView;
    syncHistControls();
    refreshChart(mainHistEntry);
  });
});
document.getElementById('hist-bins').addEventListener('change', e => {
  histState.bins = Number(e.target.value);
  refreshChart(mainHistEntry);
});
document.getElementById('btn-ylog').addEventListener('click', () => {
  histState.yScale = histState.yScale === 'log' ? 'value' : 'log';
  syncHistControls();
  refreshChart(mainHistEntry);
});
document.getElementById('btn-cumul').addEventListener('click', () => {
  histState.cumul = !histState.cumul;
  syncHistControls();
  refreshChart(mainHistEntry);
});
document.getElementById('btn-markers').addEventListener('click', () => {
  histState.markers = !histState.markers;
  syncHistControls();
  refreshChart(mainHistEntry);
});

// Contrôles segments
document.getElementById('cat-dim').addEventListener('change', e => {
  catState.idx = Number(e.target.value);
  updateSegmentMeta();
  refreshChart(catBarEntry);
  refreshChart(catDistEntry);
  if (document.querySelector('[data-table-tab].active')?.dataset.tableTab === 'segments') {
    renderDataTable('segments');
  }
});
document.getElementById('cat-metric').addEventListener('change', e => {
  catState.metric = e.target.value;
  refreshChart(catBarEntry);
});

// Contrôles tableaux
document.querySelectorAll('[data-table-tab]').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('[data-table-tab]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    renderDataTable(btn.dataset.tableTab);
  });
});

syncHistControls();
updateSegmentMeta();
renderDataTable('linear');
"""


def _fr_int(value: float | int) -> str:
    return f"{round(value):,}".replace(",", "\u202f")


def _fr_dec(value: float, decimals: int = 2) -> str:
    return f"{value:,.{decimals}f}".replace(",", "\u202f").replace(".", ",")


def _fr_pct(part: float, total: float, decimals: int = 2) -> str:
    pct = (part / total * 100.0) if total else 0.0
    return f"{_fr_dec(pct, decimals)}\u202f%"


def build_html(data: dict[str, Any]) -> str:
    """Assemble la page HTML autonome avec Apache ECharts."""
    meta = data["meta"]
    ov = data["overview"]
    shape = data["shape"]
    tukey = shape["tukey"]
    moments = shape["moments"]
    f15 = next(f for f in tukey["fences"] if f["factor"] == 1.5)
    f30 = next(f for f in tukey["fences"] if f["factor"] == 3.0)

    cat_options = "".join(
        f'<option value="{i}">{html.escape(dim["field"])} (η² = {_fr_dec(dim["association"].get("eta_squared", 0.0), 4)})</option>'
        for i, dim in enumerate(data["category_stats"])
    )

    copres = data["temporal"]["copresence_with_close_date"]
    copres_badge = ""
    if copres:
        copres_badge = (
            f'<div class="stat-badges">'
            f'<span class="stat-badge">Montant + Date clôture présents : <b>{_fr_int(copres["both_present"])}</b></span>'
            f'<span class="stat-badge">Date clôture sans montant : <b>{_fr_int(copres["close_date_only"])}</b></span>'
            f'<span class="stat-badge">Montant sans date clôture : <b>{_fr_int(copres["amount_only"])}</b></span>'
            f'<span class="stat-badge">Absents tous deux : <b>{_fr_int(copres["both_missing"])}</b></span>'
            f'</div>'
        )

    temporal_notice = (
        '<div class="notice">'
        '<strong>Information sur « opportunity_amount par date » :</strong> '
        'Le rapport JSON <code>crm-contacts.json</code> ne contient pas de croisement '
        '<code>date × opportunity_amount</code> (ni somme ni moyenne des montants par mois). '
        'Il fournit toutefois les séries mensuelles exactes des 3 colonnes temporelles '
        '(<code>opportunity_close_date</code>, <code>created_at</code>, <code>last_activity_at</code>) '
        'ainsi que la co-présence exacte avec <code>opportunity_amount</code>, présentées ci-dessous.'
        '</div>'
        if not data["temporal"]["has_amount_by_date"]
        else ""
    )

    payload_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    # Échappe </script> éventuel dans le JSON embarqué
    payload_json = payload_json.replace("</", "<\\/")

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dashboard opportunity_amount — {html.escape(meta["source_file"])}</title>
<style>{_CSS}</style>
<script src="{ECHARTS_CDN}"></script>
</head>
<body>
<div class="container">
  <header class="top">
    <div>
      <h1>Dashboard analytique — <code>opportunity_amount</code></h1>
      <p class="subtitle">
        Exploration complète de la distribution, des classes (linéaire, logarithmique, quantiles),
        des facteurs explicatifs et de la qualité de <code>opportunity_amount</code> à partir du seul profil JSON Tabalyst.
      </p>
      <div class="meta-pills">
        <span class="pill">Source JSON : <b>{html.escape(meta["json_file"])}</b></span>
        <span class="pill">Dataset : <b>{html.escape(meta["source_file"])}</b> ({_fr_int(meta["records"])} lignes × {meta["columns"]} cols)</span>
        <span class="pill">Moteur : <b>{html.escape(meta["generator"])}</b></span>
        <span class="pill">Généré le : <b>{html.escape(meta["generated_at"])}</b></span>
      </div>
    </div>
    <button id="theme-toggle" type="button">Thème sombre</button>
  </header>

  <section class="kpi-grid">
    <div class="kpi">
      <div class="label">Montant total (exact)</div>
      <div class="value">{_fr_dec(ov["sum"] / 1e9, 3)} Md</div>
      <div class="sub">{_fr_dec(ov["sum"], 2)} sur {_fr_int(ov["present"])} opportunités</div>
    </div>
    <div class="kpi">
      <div class="label">Moyenne vs Médiane exacte</div>
      <div class="value">{_fr_int(ov["mean"])} / {_fr_int(ov["median"])}</div>
      <div class="sub">Ratio moyenne/médiane : {_fr_dec(ov["mean"] / ov["median"], 2)}× · σ = {_fr_int(ov["std"])}</div>
    </div>
    <div class="kpi">
      <div class="label">Quartiles exacts (Tukey)</div>
      <div class="value">{_fr_int(tukey["q1"]["value"])} – {_fr_int(tukey["q3"]["value"])}</div>
      <div class="sub">IQR = {_fr_dec(tukey["iqr"], 2)} · Min {_fr_dec(ov["min"], 2)} · Max {_fr_dec(ov["max"], 2)}</div>
    </div>
    <div class="kpi">
      <div class="label">Asymétrie &amp; Outliers</div>
      <div class="value">{_fr_int(f15["above"]["certain"])} ({_fr_pct(f15["above"]["certain"], ov["present"], 2)})</div>
      <div class="sub">&gt; 1,5×IQR ({_fr_int(f15["high"])}) · dont {_fr_int(f30["above"]["certain"])} &gt; 3×IQR · Skew {_fr_dec(moments["skewness"], 2)}</div>
    </div>
    <div class="kpi">
      <div class="label">Complétude</div>
      <div class="value">{_fr_pct(ov["present"], ov["records"], 2)}</div>
      <div class="sub">{_fr_int(ov["present"])} renseignés · {_fr_int(ov["missing"])} vides (empty)</div>
    </div>
    <div class="kpi">
      <div class="label">Cardinalité &amp; Format</div>
      <div class="value">{_fr_int(ov["distinct"])} distincts</div>
      <div class="sub">{_fr_int(ov["integral_decimals"])} entiers .00 ({_fr_pct(ov["integral_decimals"], ov["present"], 1)}) · {shape["scale"]["trailing_zero"]} finissent par 0</div>
    </div>
  </section>

  <section class="block">
    <div class="section-head">
      <h2>1. Histogrammes de répartition (Normal, Logarithmique et Quantiles)</h2>
      <p>100 classes calculées en seconde passe par Tabalyst (<code>numeric_histogram</code> &amp; <code>numeric_shape</code>)</p>
    </div>
    <div class="card">
      <div class="toolbar">
        <div class="segmented" role="group" aria-label="Mode d'histogramme">
          <button type="button" data-hist-mode="linear" class="active">Normal (Linéaire)</button>
          <button type="button" data-hist-mode="log">Logarithmique (Log)</button>
          <button type="button" data-hist-mode="equal_count">Bins Quantiles (Equal-count)</button>
        </div>
        <div class="segmented" id="eq-view-wrap" style="display:none">
          <button type="button" data-eq-view="index" class="active">100 Tranches (indexées)</button>
          <button type="button" data-eq-view="density">Densité sur axe valeur</button>
        </div>
        <span class="sep"></span>
        <label for="hist-bins">Regroupement :</label>
        <select id="hist-bins">
          <option value="100" selected>100 classes (détail max)</option>
          <option value="50">50 classes</option>
          <option value="25">25 classes</option>
          <option value="20">20 classes</option>
          <option value="10">10 classes</option>
        </select>
        <button type="button" id="btn-ylog" aria-pressed="false">Axe Y log</button>
        <button type="button" id="btn-cumul" aria-pressed="true">Courbe cumulée (%)</button>
        <button type="button" id="btn-markers" aria-pressed="true">Repères (Médiane, Moyenne, IQR, Tukey)</button>
      </div>
      <div id="chart-main-hist" class="chart-box"></div>
      <div class="stat-badges">
        <span class="stat-badge">Skewness : <b>{_fr_dec(moments["skewness"], 3)}</b></span>
        <span class="stat-badge">Kurtosis excès : <b>{_fr_dec(moments["excess_kurtosis"], 3)}</b></span>
        <span class="stat-badge">Seuil 1,5×IQR : <b>{_fr_dec(f15["high"], 2)}</b> ({_fr_int(f15["above"]["certain"])} opp.)</span>
        <span class="stat-badge">Seuil 3,0×IQR : <b>{_fr_dec(f30["high"], 2)}</b> ({_fr_int(f30["above"]["certain"])} opp.)</span>
        <span class="stat-badge">1ʳᵉ valeur (ligne {ov["first"]["record"]}) : <b>{ov["first"]["value"]}</b></span>
        <span class="stat-badge">Dernière (ligne {ov["last"]["record"]}) : <b>{ov["last"]["value"]}</b></span>
      </div>
    </div>
  </section>

  <section class="block">
    <div class="grid-3">
      <div class="card">
        <h3>Vue comparative — Linéaire (100 bins)</h3>
        <p class="card-sub">Pas constant de 5 239,18 : met en évidence la forte concentration sous 30 k et la longue traîne.</p>
        <div id="chart-mini-linear" class="chart-sm"></div>
      </div>
      <div class="card">
        <h3>Vue comparative — Logarithmique (100 bins)</h3>
        <p class="card-sub">Largeur géométrique constante : révèle la structure quasi log-normale centrée autour de 15,7 k.</p>
        <div id="chart-mini-log" class="chart-sm"></div>
      </div>
      <div class="card">
        <h3>Vue comparative — Bins Quantiles (100 tranches)</h3>
        <p class="card-sub">Bornes issues de <code>equal_count</code> : chaque pic reflète les valeurs rondes fréquentes aux frontières.</p>
        <div id="chart-mini-equal" class="chart-sm"></div>
      </div>
    </div>
  </section>

  <section class="block">
    <div class="section-head">
      <h2>2. Quantiles comparés &amp; Facteurs explicatifs (<code>category_stats</code>)</h2>
      <p>5 analyses croisées de <code>opportunity_amount</code> avec 50 bins linéaires par sous-groupe</p>
    </div>
    <div class="card" style="margin-bottom:14px">
      <h3>Précision des quantiles selon la méthode (échelle logarithmique)</h3>
      <p class="card-sub">Comparaison entre les valeurs exactes (médiane exacte, Q1/Q3 Tukey) et les estimations issues des 3 histogrammes.</p>
      <div id="chart-quantiles" class="chart-sm"></div>
    </div>
    <div class="card">
      <div class="toolbar">
        <label for="cat-dim">Dimension :</label>
        <select id="cat-dim">{cat_options}</select>
        <label for="cat-metric">Mesure barres :</label>
        <select id="cat-metric">
          <option value="mean" selected>Moyenne &amp; Médiane</option>
          <option value="sum">Montant total (somme)</option>
          <option value="count">Nombre d'opportunités</option>
        </select>
        <span id="cat-assoc-meta" class="pill"></span>
      </div>
      <div class="grid-2">
        <div>
          <h3>Montants par catégorie</h3>
          <p class="card-sub">La taille d'entreprise (<code>company_size</code>, η² = 0,1474) est le seul facteur structurant fort.</p>
          <div id="chart-cat-bar" class="chart-md"></div>
        </div>
        <div>
          <h3>Profil de distribution par groupe (50 bins, % du groupe)</h3>
          <p class="card-sub">Décalage des courbes de distribution entre les principaux sous-groupes.</p>
          <div id="chart-cat-dist" class="chart-md"></div>
        </div>
      </div>
    </div>
  </section>

  <section class="block">
    <div class="section-head">
      <h2>3. Valeurs fréquentes, Format, Stabilité positionnelle &amp; Co-absence</h2>
      <p>Données issues de <code>values.frequencies</code>, <code>string_lengths</code>, <code>position_drift</code>, <code>missing_patterns</code></p>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3>Top 25 des montants exacts les plus fréquents</h3>
        <p class="card-sub">Sur {_fr_int(ov["distinct"])} valeurs distinctes, les montants ronds par centaines dominent (mode = 4300.00 ×290).</p>
        <div id="chart-top-values" class="chart-md"></div>
      </div>
      <div class="card">
        <h3>Structure textuelle &amp; précision décimale</h3>
        <p class="card-sub">Longueurs de chaîne ({data["strings"]["lengths"]["min_length"]} à {data["strings"]["lengths"]["max_length"]} car., moy. {_fr_dec(data["strings"]["lengths"]["mean_length"], 2)}, {data["strings"]["characters"]["distinct"]} caractères distincts) et part des entiers <code>.00</code>.</p>
        <div id="chart-structure" class="chart-md"></div>
      </div>
      <div class="card">
        <h3>Stabilité de présence sur le fichier (<code>position_drift</code>)</h3>
        <p class="card-sub">Taux de présence par tranches de 30 000 lignes (Cramér's V = {_fr_dec(data["position_drift"]["missing_association"]["cramers_v"], 4)} — répartition homogène).</p>
        <div id="chart-drift" class="chart-sm"></div>
      </div>
      <div class="card">
        <h3>Top combinaisons de valeurs manquantes impliquant <code>opportunity_amount</code></h3>
        <p class="card-sub">Co-absence forte avec <code>opportunity_probability</code> et <code>opportunity_close_date</code> (contacts sans opportunité).</p>
        <div id="chart-missing" class="chart-sm"></div>
      </div>
    </div>
  </section>

  <section class="block">
    <div class="section-head">
      <h2>4. Dimension temporelle (données disponibles dans le JSON)</h2>
      <p>Distribution mensuelle des dates CRM et co-présence avec <code>opportunity_amount</code></p>
    </div>
    <div class="card">
      {temporal_notice}
      <h3>Volume mensuel des dates CRM (<code>opportunity_close_date</code>, <code>created_at</code>, <code>last_activity_at</code>)</h3>
      <p class="card-sub">104 069 dates de clôture (2024-01 à 2027-09) · 300 000 créations · 269 274 dernières activités.</p>
      <div id="chart-temporal" class="chart-md"></div>
      {copres_badge}
    </div>
  </section>

  <section class="block">
    <div class="section-head">
      <h2>5. Tables détaillées</h2>
      <p>Consultation complète des 100 classes, des segments et du top 100 fréquences</p>
    </div>
    <div class="card">
      <div class="toolbar">
        <div class="segmented">
          <button type="button" data-table-tab="linear" class="active">Bins Linéaire (100)</button>
          <button type="button" data-table-tab="log">Bins Log (100)</button>
          <button type="button" data-table-tab="equal_count">Bins Quantiles (100)</button>
          <button type="button" data-table-tab="segments">Segments actifs</button>
          <button type="button" data-table-tab="top">Top 100 valeurs</button>
        </div>
      </div>
      <div class="table-wrap" id="data-table-wrap"></div>
    </div>
  </section>

  <footer>
    Généré à partir de <code>{html.escape(meta["json_file"])}</code> (SHA-256 source : <code>{html.escape(meta["source_sha256"][:16])}…</code>) · Apache ECharts {ECHARTS_VERSION}
  </footer>
</div>

<script>
{_DASHBOARD_JS.replace("__DATA__", payload_json, 1)}
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Génère un dashboard HTML ECharts complet sur opportunity_amount depuis crm-contacts.json."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help=f"Chemin vers le rapport JSON Tabalyst (défaut : {DEFAULT_INPUT})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Chemin du fichier HTML généré (défaut : {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()

    with args.input.open(encoding="utf-8") as fh:
        report = json.load(fh)

    dashboard_data = extract_dashboard_data(report, args.input)
    page_html = build_html(dashboard_data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page_html, encoding="utf-8")
    print(f"Dashboard genere -> {args.output} ({len(page_html):,} octets)")


if __name__ == "__main__":
    main()

# Graph Generation — Resistor-Based AIDC Analysis

This folder contains Python scripts and generated figures for the resistor-based AIDC reading accuracy analysis report.

## Folder Structure

```
Graph/
├── PLAN.md                 # Implementation plan (delegable to subagents)
├── README.md               # This file
├── pyproject.toml          # uv dependencies
├── src/
│   ├── __init__.py
│   ├── utils.py            # Shared plotting utilities
│   ├── plot_analyze1.py    # Graphs A1–A4 (old database data)
│   ├── plot_analyze2.py    # Graphs B1–B4 (new database data)
│   ├── plot_analyze3.py    # Graphs C1–C4 (temperature sweep data)
│   └── plot_all.py         # Master script to run all graphs
├── figures/
│   ├── analyze1/           # Analyze 1 figures (4 graphs, PNG + PDF)
│   ├── analyze2/           # Analyze 2 figures (4 graphs, PNG + PDF)
│   └── analyze3/           # Analyze 3 figures (4 graphs, PNG + PDF)
└── report_figures/         # All figures copied here for easy report inclusion
```

---

## Generated Figures

### Analyze 1 — Old Database Data (4 graphs)

| File | Type | Description |
|------|------|-------------|
| `A1_floating_bar_db_ranges` | Floating bar | Database calibrated ranges per slot (from `final_ranges.csv`) |
| `A2_floating_bar_optimized_ranges` | Floating bar | Optimized ranges after calibration (from `optimized_boundaries.csv`) |
| `A3_confusion_matrix` | Heatmap (16×16) | Actual vs predicted label confusion matrix |
| `A4_raincloud_distributions` | Box/range plot | P1–P99 distributions with median and expected range overlay |

### Analyze 2 — New Database Data (4 graphs)

| File | Type | Description |
|------|------|-------------|
| `B1_floating_bar_db_ranges` | Floating bar | Expected database ranges per slot (from `distribution_summary.csv`) |
| `B2_confusion_matrix` | Heatmap (16×16) | Actual vs predicted label confusion matrix |
| `B3_raincloud_distributions` | Box/range plot | P1–P99 distributions with median and expected range overlay |
| `B4_bar_accuracy_per_slot` | Vertical bar | Accuracy % per slot with 90% threshold line |

### Analyze 3 — Temperature Sweep Data (4 graphs)

| File | Type | Description |
|------|------|-------------|
| `C1_heatmap_accuracy_temp` | Heatmap | Accuracy % per slot × temperature bin (24–46°C) |
| `C2_line_accuracy_vs_temp` | Line plot | Overall accuracy trend across temperature bins |
| `C3_raincloud_per_slot` | Box/range plot | P1–P99 distributions with calibrated range overlay |
| `C4_bar_drift_per_slot` | Dual bar chart | Drift in ADC units and drift % per slot |

---

## File Formats

Each graph is saved in two formats:
- **PNG** (300 DPI) — for digital reports and presentations
- **PDF** (vector) — for LaTeX and print publications

All figures are in `Graph/report_figures/` for easy copying into reports.

---

## Usage

### Run all graphs:
```bash
cd Graph
uv run python3 src/plot_all.py --all
```

### Run specific analysis:
```bash
uv run python3 src/plot_all.py --analyze 1
uv run python3 src/plot_all.py --analyze 2
uv run python3 src/plot_all.py --analyze 3
```

### Run individual analysis scripts:
```bash
uv run python3 src/plot_analyze1.py
uv run python3 src/plot_analyze2.py
uv run python3 src/plot_analyze3.py
```

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| matplotlib | >=3.8.0 | Core plotting |
| seaborn | >=0.13.0 | Statistical visualizations |
| pandas | >=2.2.0 | Data loading and manipulation |
| numpy | >=1.26.0 | Numerical operations |

Install with:
```bash
cd Graph
uv sync
```

---

## Input Data (Read-Only)

All input data is read from `../Analisis/` — no files are modified there:

| Analysis | Source Directory |
|----------|-----------------|
| Analyze 1 | `../Analisis/Analyze 1/result/` |
| Analyze 2 | `../Analisis/Analyze 2/` |
| Analyze 3 | `../Analisis/Analyze 3/` |

---

## Design Specifications

| Parameter | Value |
|-----------|-------|
| PNG DPI | 300 |
| Vector format | PDF |
| Default figure size | 10×6 inches |
| Confusion matrix/heatmap size | 12×10 / 14×8 inches |
| Font | DejaVu Sans |
| Base font size | 10pt |
| Color palette | Seaborn "colorblind" (16 colors) |
| Grid | Alpha 0.3, dashed |

---

## Notes

- All scripts are idempotent — can be re-safely re-run
- If an input CSV is missing, the script logs a warning and skips that graph
- No files in `../Analisis/` are modified — read-only access only
- Figures use consistent styling across all three analyses for report cohesion
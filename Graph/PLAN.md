# Graph Generation Plan — Resistor-Based AIDC Analysis

## Goal
Generate publication-quality graphs for Analyze 1, Analyze 2, and Analyze 3 results to be used in a technical report.

## Workspace
- **Root**: `/home/pascalis/project/metopen/resistor-based-AIDC/Graph/`
- **Input data**: `../Analisis/Analyze 1/`, `../Analisis/Analyze 2/`, `../Analisis/Analyze 3/`
- **Output**: `Graph/figures/`, `Graph/src/`

---

## Tech Stack

| Component | Choice |
|-----------|--------|
| Language | Python 3.10+ |
| Package Manager | **uv** |
| Plotting | **matplotlib** + **seaborn** |
| Data | **pandas** |
| Environment | Reuse `../Analisis/.venv` or create new venv in Graph |

---

## Input Data Inventory

### Analyze 1 (Old database data)
| File | Path | Use |
|------|------|-----|
| distribution_summary.csv | `../Analisis/Analyze 1/result/distributions/distribution_summary.csv` | Raincloud/box plot per slot |
| confusion_matrix.csv | `../Analisis/Analyze 1/result/confusion/confusion_matrix.csv` | Confusion matrix heatmap |
| final_ranges.csv | `../Analisis/Analyze 1/result/final_ranges/final_ranges.csv` | Floating bar (range) plot |
| optimized_boundaries.csv | `../Analisis/Analyze 1/result/optimized/optimized_boundaries.csv` | Floating bar (optimized range) |

### Analyze 2 (New database data)
| File | Path | Use |
|------|------|-----|
| distribution_summary.csv | `../Analisis/Analyze 2/distributions/distribution_summary.csv` | Raincloud/box plot per slot |
| confusion_matrix.csv | `../Analisis/Analyze 2/confusion/confusion_matrix.csv` | Confusion matrix heatmap |
| accuracy_per_slot.csv | `../Analisis/Analyze 2/accuracy_per_slot.csv` | Bar chart of accuracy per slot |
| final_update_ranges.sql | `../Analisis/Analyze 2/final_update_ranges.sql` | Reference for ranges |

### Analyze 3 (Temperature sweep data)
| File | Path | Use |
|------|------|-----|
| accuracy_by_temperature.csv | `../Analisis/Analyze 3/temperature/accuracy_by_temperature.csv` | Heatmap (slot × temp bin) |
| per_slot_summary.csv | `../Analisis/Analyze 3/summary/per_slot_summary.csv` | Raincloud/box plot per slot |
| temperature_summary.csv | `../Analisis/Analyze 3/summary/temperature_summary.csv` | Line plot (accuracy vs temp) |
| reading_drift.csv | `../Analisis/Analyze 3/drift/reading_drift.csv` | Bar chart (drift per slot) |

---

## Graph Deliverables

### Group A: Analyze 1 Graphs (`Graph/figures/analyze1/`)

| # | Graph | Type | Input File | Description |
|---|-------|------|------------|-------------|
| A1 | Floating bar: Database ranges | Floating bar (min-max per slot) | `final_ranges.csv` | Show analog_min–analog_max per slot with labels |
| A2 | Floating bar: Optimized ranges | Floating bar (min-max per slot) | `optimized_boundaries.csv` | Show recalibrated ranges per slot |
| A3 | Confusion matrix | Heatmap (16×16) | `confusion_matrix.csv` | Actual vs predicted label matrix |
| A4 | Raincloud/box plot: Distributions | Raincloud or box per slot | `distribution_summary.csv` | Min/P1/median/P99/max per slot with range overlay |

### Group B: Analyze 2 Graphs (`Graph/figures/analyze2/`)

| # | Graph | Type | Input File | Description |
|---|-------|------|------------|-------------|
| B1 | Floating bar: Database ranges | Floating bar (min-max per slot) | `distribution_summary.csv` + expected ranges | Show expected vs actual ranges per slot |
| B2 | Confusion matrix | Heatmap (16×16) | `confusion_matrix.csv` | Actual vs predicted label matrix |
| B3 | Raincloud/box plot: Distributions | Raincloud or box per slot | `distribution_summary.csv` | Min/P1/median/P99/max per slot with range overlay |
| B4 | Bar chart: Accuracy per slot | Vertical bar | `accuracy_per_slot.csv` | Accuracy % per slot with threshold line |

### Group C: Analyze 3 Graphs (`Graph/figures/analyze3/`)

| # | Graph | Type | Input File | Description |
|---|-------|------|------------|-------------|
| C1 | Heatmap: Accuracy vs Temperature | 2D heatmap (slot × temp bin) | `accuracy_by_temperature.csv` | Color-coded accuracy matrix across temperatures |
| C2 | Line plot: Overall accuracy vs temp | Line with markers | `temperature_summary.csv` | Accuracy trend across temperature bins |
| C3 | Raincloud/box plot: Per-slot distributions | Raincloud or box per slot | `per_slot_summary.csv` | Distribution per slot with calibrated range overlay |
| C4 | Bar chart: Drift per slot | Vertical bar | `reading_drift.csv` | Drift ADC and drift % per slot |

---

## Implementation Plan (Delegatable to Subagents)

### Phase 1: Setup (1 subagent)
- Create `Graph/` directory structure
- Set up Python environment with uv (matplotlib, seaborn, pandas)
- Create shared plotting utilities (color palette, font size, figure style, save utilities)
- Verify all input CSVs are readable

### Phase 2: Analyze 1 Graphs (1 subagent, independent)
- Generate A1–A4
- Save as PNG (300 DPI) and PDF (vector)
- Create a summary `README.md` in `Graph/figures/analyze1/`

### Phase 3: Analyze 2 Graphs (1 subagent, independent)
- Generate B1–B4
- Save as PNG (300 DPI) and PDF (vector)
- Create a summary `README.md` in `Graph/figures/analyze2/`

### Phase 4: Analyze 3 Graphs (1 subagent, independent)
- Generate C1–C4
- Save as PNG (300 DPI) and PDF (vector)
- Create a summary `README.md` in `Graph/figures/analyze3/`

### Phase 5: Final Report Figure Pack (1 subagent, depends on Phases 2–4)
- Copy all figures to `Graph/report_figures/`
- Create a combined PDF or HTML gallery
- Write `Graph/README.md` with figure descriptions and file paths

---

## Graph Specifications

| Parameter | Value |
|-----------|-------|
| DPI (PNG) | 300 |
| Vector format | PDF |
| Figure size | 10×6 inches (default), 12×8 for confusion matrix/heatmap |
| Font | DejaVu Sans, size 10–12 |
| Color palette | Seaborn "colorblind" or "viridis" for heatmaps |
| Line width | 1.5 |
| Marker size | 6 |
| Grid | Alpha 0.3, linestyle "--" |

### Floating Bar Specification
- Each bar spans `[analog_min, analog_max]` for a slot
- Y-axis: Slot labels (ONE, TWO, ..., SIXTEEN)
- X-axis: Analog value (0–4095)
- Color: Different color per slot or grouped by accuracy tier
- Overlay: Actual reading min/max as thinner bars or error bars

### Raincloud/Box Plot Specification
- X-axis: Slot labels
- Y-axis: Analog value (0–4095)
- Overlay: Calibrated range as shaded region or horizontal lines
- Show: Box (Q1–Q3), median line, whiskers, individual points (raincloud)

### Heatmap Specification (Analyze 3 C1)
- X-axis: Temperature bins (24–26, 26–28, ..., 44–46)
- Y-axis: Slot labels (ONE...SIXTEEN)
- Color: Accuracy % (red = low, green = high)
- Annotate: Exact percentage in each cell

---

## CLI Interface

```bash
uv run python3 scripts/plot_all.py --analyze 1 --output figures/analyze1/
uv run python3 scripts/plot_all.py --analyze 2 --output figures/analyze2/
uv run python3 scripts/analyze3_plots.py --output figures/analyze3/
uv run python3 scripts/plot_all.py --all
```

---

## File Structure

```
Graph/
├── PLAN.md                 # This file
├── README.md               # Usage and figure descriptions
├── pyproject.toml          # uv dependencies
├── src/
│   ├── __init__.py
│   ├── utils.py            # Shared plotting utilities
│   ├── plot_analyze1.py    # Graphs A1–A4
│   ├── plot_analyze2.py    # Graphs B1–B4
│   ├── plot_analyze3.py    # Graphs C1–C4
│   └── plot_all.py         # Master script to run all
├── figures/
│   ├── analyze1/
│   ├── analyze2/
│   └── analyze3/
└── report_figures/         # Final figures copied for report
```

---

## Acceptance Criteria

- [ ] All 11 graphs generated (A1–A4, B1–B4, C1–C4)
- [ ] Each graph saved as both PNG (300 DPI) and PDF
- [ ] Graphs use consistent styling (fonts, colors, sizes)
- [ ] Floating bars correctly show min–max ranges
- [ ] Confusion matrices show actual vs predicted labels
- [ ] Heatmap shows accuracy % per slot × temperature bin
- [ ] Raincloud/box plots show distribution with calibrated range overlay
- [ ] Scripts are idempotent (can be re-run without errors)
- [ ] `Graph/README.md` documents how to reproduce

---

## Notes for Subagents

- Do **not** modify any files in `../Analisis/` — read-only access to input CSVs
- All output goes under `Graph/`
- If a CSV is missing or malformed, log a warning and skip that specific graph (do not crash)
- Use `uv` for package management; create `pyproject.toml` with `matplotlib`, `seaborn`, `pandas`, `numpy`
- Figures should be suitable for inclusion in a LaTeX or Word report (high resolution, clean styling)

---

Ready to implement.
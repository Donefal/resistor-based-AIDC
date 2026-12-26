# PLAN: Combine Diagrams into Article Figures

## Goal
Create three combined figure layouts in `src/Article/`, each stacking two diagrams vertically with `(a)` and `(b)` labels, suitable for academic articles.

## Combinations

### 1. `combine_A1.py`
- **(a)** Top: `distribution.py` with `"A1"` parameter → `Data/A1_distribution_summary.csv`
- **(b)** Bottom: `confussion_matrix.py` with `"A1"` parameter → `Data/A1_confusion_matrix.csv`
- Output: `Figures/combined/A1_combined.png`
- Layout: 2 rows, vertically stacked. Row (a) contains the distribution comparison (expected vs actual range + in-range accuracy bar). Row (b) contains the confusion matrix heatmap.

### 2. `combine_A2.py`
- **(a)** Top: `distribution.py` with `"A2"` parameter → `Data/A2_distribution_summary.csv`
- **(b)** Bottom: `confussion_matrix.py` with `"A2"` parameter → `Data/A2_confusion_matrix.csv`
- Output: `Figures/combined/A2_combined.png`
- Layout: Same as A1 but with A2 data.

### 3. `combine_A3.py`
- **(a)** Top: `a3_heatmap.py` → `Data/A3_accuracy_by_temperature.csv`
- **(b)** Bottom: `a3_drift.py` → `Data/A3_reading_drift.csv`
- Output: `Figures/combined/A3_combined.png`
- Layout: 2 rows, vertically stacked. Row (a) contains the accuracy heatmap + sample distribution bar. Row (b) contains the reading drift plot with broken axis.

## Technical Approach
- Each script is self-contained in `src/Article/` (no modification to original `src/*.py` files).
- Uses `matplotlib.gridspec.GridSpec` with `subgridspec` to nest internal sub-panels within each row.
- `(a)` and `(b)` labels placed at top-left of each row using `fig.text()`.
- Paths resolved relative to the script location (`../../Data/` and `../../Figures/combined/`).
- Output saved at 300 DPI with `bbox_inches="tight"`.
- `plt.show()` is omitted; figures are saved only (suitable for article pipelines).

## File Locations
- `src/Article/PLAN.md` — this file
- `src/Article/combine_A1.py`
- `src/Article/combine_A2.py`
- `src/Article/combine_A3.py`
- Output PNGs: `Figures/combined/A1_combined.png`, `A2_combined.png`, `A3_combined.png`
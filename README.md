# Orange County Affordable Housing Need Map

Interactive fullscreen map showing housing need across Orange County, California.

## Files

| File | Description |
|------|-------------|
| `generate_map.py` | **Main script** - generates the map from data files |
| `fullscreen_map.html` | Pre-generated interactive map (open in browser) |
| `HousingCentersOCFinalData_updated.xlsx` | Housing data with pre-computed scores (All_Tracts_Scores sheet) |
| `oc_tracts.geojson` | Census tract boundaries for Orange County |
| `oc_cities.geojson` | City boundaries for Orange County |
| `ces50_oc.json` | CalEnviroScreen 5.0 percentiles by tract |
| `poverty_oc.json` | Poverty data by tract |
| `tract_centroids.json` | Tract center points for marker placement |
| `requirements.txt` | Python dependencies |

## Quick Start

### View the map
```bash
# Open the pre-generated map directly
open fullscreen_map.html
```

### Regenerate the map
```bash
# Install dependencies
pip install -r requirements.txt

# Run the generator
python generate_map.py

# Open the result
open fullscreen_map.html
```

## Map Features

- **Bivariate Choropleth**: Housing Need Score × CES 5.0 (3×3 color matrix)
  - Rows: Environmental burden (CES 5.0 percentile) — Low → High
  - Columns: Housing need (rent burden, income, poverty) — Low → High
  - Green = Low burden/need | Red = High burden/need (priority areas)

- **Affordable Housing Locations**: Orange circles at tract centers, sized by affordable unit count

- **City Boundaries**: Blue lines showing municipal borders

- **Layer Toggles** (top-right): Show/hide each layer
  - Housing Need × CES 5.0
  - Affordable Housing Locations
  - City Boundaries

- **Bivariate Legend**: Built into the toggle panel

- **Fullscreen**: No tabs, sidebars, or extra UI — just the map

## Data

The map uses pre-computed housing need scores from the `All_Tracts_Scores` sheet in the Excel file, which includes:
- Housing Need Score (composite of poverty, rent burden, income, CES)
- Bivariate Bin (0-8) for choropleth coloring
- Affordable Units per tract
- Percentile data: Rent Burden, Median Income, Poverty, CES 5.0

## Publishing to GitHub

1. Copy the `mapv2` folder to your repository
2. The `fullscreen_map.html` can be hosted via GitHub Pages
3. To regenerate: `python generate_map.py` (requires the data files)

## Requirements

- Python 3.8+
- `openpyxl` >= 3.1.0
- `plotly` >= 5.18.0

```bash
pip install -r requirements.txt
```
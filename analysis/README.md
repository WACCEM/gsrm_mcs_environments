# Analysis

Notebooks and helper modules to filter MCS tracks, combine them with the extracted environmental statistics, and produce the manuscript figures.

Environmental statistics (parquet) and land fractions are produced beforehand with the scripts in `../extract_environments/`.

## Subfolders

### `manuscript_figures/`
One notebook per manuscript / supplementary (SI) figure. The notebooks import the helper modules from this `analysis/` directory (`sys.path.append('..')`) and read the track files from `../df_filtered_mcs_track_ids/`.

| Notebook | Figures |
|---|---|
| `Figure1_SI_S2-S5.ipynb` | Figures 1-2, SI Figures S2-S5 (mean-state biases vs. ERA5/IMERG) |
| `Figure_3.ipynb` | Figure 3 (MCS feature comparison) |
| `Figure4_5.ipynb` | Figure 4 (distributions at initiation) and Figure 5 (time evolution of environmental variables) |
| `Figures_6_7_SI_S8.ipynb` | Figures 6-7, SI Figure S8 (bivariate composites) |
| `Figure_8.ipynb` | Figure 8 (conditional rain distributions) |
| `SI_S1_tcwv_comparison.ipynb` | SI Figure S1 (TCWV: ERA5 vs. observations) |
| `SI_S7_jointKDE_env_variables.ipynb` | SI Figure S7 (joint KDEs, initiation vs. peak values) |
| `SI_S9-check_large_scale_mcs_case.ipynb` | SI Figure S9 (large-scale snapshots of selected MCS cases) |
| `SI_correlograms.ipynb` | Correlograms of environmental variables at initiation for each model |

### `df_filtered_mcs_track_ids/`
Filtered MCS track tables (pickle) used by the figure notebooks:
- `with_start_basetimedf_trop_<model>_min2v.pkl`: tropical, oceanic MCS tracks for each model, created by `compare_mcs_conditions.ipynb`
- `criterion_tracks/criterion_i_<MODEL>.pkl`: track IDs used in `SI_S9-check_large_scale_mcs_case.ipynb`

### `plots/`
Output directory for figures saved by the notebooks.

## Notebooks in this directory

- `compare_mcs_conditions.ipynb`: applies the MCS filters and writes the track files in `df_filtered_mcs_track_ids/`.
- `MCS_workflow_from_scratch.ipynb`: step-by-step workflow from the raw MCS track files to filtered tracks matched with environmental data.
- `MCS_analysis_workflow_example.ipynb`: shorter example of loading, filtering and plotting environmental data.

## Helper modules

- `tools_mcs_stats.py`: statistics and plotting functions used by the figure notebooks.
- `mcs_analysis_utils.py`: MCS filtering and data loading functions used by the workflow notebooks.
- `utils_comparing_large_scale.py`: functions for the large-scale (mean-state) comparisons.
- `helper_2d_sample.py`: HEALPix / catalog helper functions (used by `utils_comparing_large_scale.py`).
- `mycolors.py`: custom colormaps.

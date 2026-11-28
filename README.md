# MCS Environmental Analysis for Global Storm-Resolving Models

Analysis of the environmental conditions around Mesoscale Convective Systems (MCSs) in global storm-resolving models (GSRMs: SCREAM, ICON, IFS, NICAM, UM) and in observations/reanalysis (ERA5 + IMERG).

**Author:** Laura Paccini  
**Last Updated:** November 2026

---

## Repository Structure

### `extract_environments/`
Scripts to extract environmental statistics around MCS tracks:
- **Model output:** HEALPix grid data (SCREAM, ICON, IFS, NICAM, UM)
- **Reanalysis:** ERA5 regular grid data
- **Methods:** Circular area extraction, mask-based extraction
- **Land fractions:** Circular land fractions around each track (`get_land_fractions.py`)
- **Output:** Statistics (mean, median, std, etc.) in parquet format

See `extract_environments/README.md` for detailed documentation.

### `pre_process/`
Scripts to pre-compute derived variables and perform preliminary calculations:
- Wind shear calculations (deep shear, low-level shear)
- Monthly mean statistics

### `analysis/`
Notebooks and helper modules for filtering MCS tracks and producing the manuscript figures:
- `manuscript_figures/`: one notebook per manuscript / supplementary figure
- `compare_mcs_conditions.ipynb`: builds the filtered MCS track files used by the figure notebooks
- `MCS_workflow_from_scratch.ipynb`, `MCS_analysis_workflow_example.ipynb`: step-by-step workflow examples
- Helper modules: `tools_mcs_stats.py`, `mcs_analysis_utils.py`, `utils_comparing_large_scale.py`, `helper_2d_sample.py`, `mycolors.py`

See `analysis/README.md` for details.

---

## Quick Start

1. **Extract environmental statistics and land fractions** (batch jobs on NERSC):
   ```bash
   cd extract_environments/
   sbatch run_get_env_vars_SCREAM.sh   # or the script for another model
   sbatch run_get_land_fractions.sh
   ```

2. **Pre-compute derived variables** (if needed):
   ```bash
   cd pre_process/
   sbatch run_compute_wind_shear.sh
   ```

3. **Filter MCS tracks:** run `analysis/compare_mcs_conditions.ipynb` to create the filtered track files in `analysis/df_filtered_mcs_track_ids/`.

4. **Make the figures:** run the notebooks in `analysis/manuscript_figures/`.

---

## Documentation

- **Extraction workflows:** `extract_environments/README.md`, `extract_environments/README_ERA5.md`, `extract_environments/README_mask_extraction.md`
- **Pre-processing:** see the scripts in `pre_process/`
- **Analysis and figures:** `analysis/README.md`
- **Changes in the `dev` branch:** `DEVELOPMENT_CHANGES.md`

---

## Related Resources

- **MCS Tracking:** WACCEM MCS tracking workflows (PyFLEXTRKR)
- **Model Data:** Digital Earths Global Hackathon catalog
- **ERA5 Data:** `/global/cfs/cdirs/m1867/zfeng/gpm/mcs_global`

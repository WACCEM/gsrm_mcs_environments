#!/bin/bash
#SBATCH -N 1
#SBATCH -C cpu
#SBATCH -q regular
#SBATCH -t 01:00:00
#SBATCH -J scream_ta_hus_levels
#SBATCH -A m1867
#SBATCH --mail-user=lpaccini@pucp.edu.pe
#SBATCH --mail-type=FAIL,END
# Submit 12 tasks (one per pressure level), max 2 running at once to stay
# within the debug QOS node limit per user at NERSC.
# To lift the concurrency cap (e.g. if the limit is higher), change %2 below.
#SBATCH --array=0-10%2
#SBATCH --output=logfiles/scream_ta_hus_levels_%A_%a.out
#SBATCH --error=logfiles/scream_ta_hus_levels_%A_%a.err

# ===== PRESSURE LEVEL FOR THIS TASK =====
ALL_LEVELS=(950 900 850 800 750 700 600 500 400 300 200)
PRESSURE_LEVEL=${ALL_LEVELS[$SLURM_ARRAY_TASK_ID]}
echo "Array task ${SLURM_ARRAY_TASK_ID}: processing pressure level ${PRESSURE_LEVEL} hPa"

module load python
conda activate /global/common/software/m1867/python/lp_env/easy

# ===== PATHS =====
ROOT_DIR="/global/cfs/cdirs/m4581/gsharing/hackathon"
TRACK_FILE="${ROOT_DIR}/tracking/mcs/scream/stats/mcs_tracks_final_20190801.0000_20200901.0000.nc"
OUTPUT_DIR="/pscratch/sd/p/paccini/temp/hackathon/updated_environmental_variables/SCREAM_all"

LAND_FRACTION_FILE=""

mkdir -p "$OUTPUT_DIR"
mkdir -p logfiles

# ===== MODEL / CATALOG SETTINGS =====
CATALOG_URL="https://digital-earths-global-hackathon.github.io/catalog/catalog.yaml"
CURRENT_LOCATION="NERSC"
CATALOG_MODEL="scream_ne120"
CATALOG_PARAMS='{"zoom": 8}'

# ===== SPATIAL / TEMPORAL SETTINGS =====
MIN_LAT="-90"
MAX_LAT="90"
MIN_LON="-180"
MAX_LON="180"
RADII="2"
LAT_VAR="meanlat"
LON_VAR="meanlon"
HOURS_BEFORE_INIT="24"
BATCH_SIZE="500"
MODEL_TIME_FREQ="3H"

# ===== VARIABLES (both processed together per level) =====
VARIABLES=("ta" "hus")

# ===== DATE RANGE =====
DATE_RANGES=(
  "2019-08-01 2020-09-02"
)

# ===== BUILD OPTIONAL PARAMS =====
OPTIONAL_PARAMS="--pressure_levels ${PRESSURE_LEVEL}"
if [ -n "$MODEL_TIME_FREQ" ]; then
    OPTIONAL_PARAMS="$OPTIONAL_PARAMS --model_time_freq $MODEL_TIME_FREQ"
fi

echo "Starting extraction for level ${PRESSURE_LEVEL} hPa at $(date)"
echo "Variables: ${VARIABLES[*]}"

srun -n 1 -c 32 --cpu_bind=cores python get_env_vars.py \
  --catalog_url "$CATALOG_URL" \
  --current_location "$CURRENT_LOCATION" \
  --catalog_model "$CATALOG_MODEL" \
  --catalog_params "$CATALOG_PARAMS" \
  --trackfile "$TRACK_FILE" \
  --output_dir "$OUTPUT_DIR" \
  --variables "${VARIABLES[@]}" \
  --date_ranges "${DATE_RANGES[@]}" \
  --min_lat "$MIN_LAT" \
  --max_lat "$MAX_LAT" \
  --min_lon "$MIN_LON" \
  --max_lon "$MAX_LON" \
  --radii "$RADII" \
  --lat_var "$LAT_VAR" \
  --lon_var "$LON_VAR" \
  --hours_before_init "$HOURS_BEFORE_INIT" \
  --batch_size "$BATCH_SIZE" \
  $OPTIONAL_PARAMS

echo "Completed level ${PRESSURE_LEVEL} hPa at $(date)"

# Source from any working directory; never modifies conda base or shell profiles.
RL_PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export RL_PROJECT_ROOT
export PATH="$RL_PROJECT_ROOT/.conda/sc2/bin:$PATH"
export SC2PATH="$RL_PROJECT_ROOT/work/runtime/StarCraftII"
export STRAT_BASE_MAPS="$RL_PROJECT_ROOT/work/repos/StratagemDSL-RL/assets/base_maps"
export STRAT_COMPILER_ROOT="$RL_PROJECT_ROOT/work/repos/StratagemDSL-RL/vendor/galaxy_compiler"
export STORMLIB_PATH="$RL_PROJECT_ROOT/work/repos/StratagemDSL-RL/assets/native/libstorm.so"
export STRAT_BUILD_DIR="$RL_PROJECT_ROOT/build"
export PYTHONNOUSERSITE=1
export OMP_NUM_THREADS=4
export OPENBLAS_NUM_THREADS=4
export MKL_NUM_THREADS=4

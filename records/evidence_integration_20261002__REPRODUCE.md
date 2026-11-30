# Reproduce the integration

This stage re-evaluates stored schedules and reassembles valid bounds. It does not run an optimizer, alter customer sets, modify archived inputs or rerun time-limited experiments.

Run from the project root `/Users/diwang/Desktop/无人机论文`:

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  '/Users/diwang/Desktop/无人机论文/experiments/publication_selection/.venv/bin/python' \
  experiments/urban_topics_v2/city_acoustic/evidence_integration_20261002/integrate.py

/Applications/anaconda3/bin/python \
  experiments/urban_topics_v2/city_acoustic/evidence_integration_20261002/figures.py

python experiments/urban_topics_v2/city_acoustic/evidence_integration_20261002/build_manuscript.py
python experiments/urban_topics_v2/city_acoustic/evidence_integration_20261002/build_supplements.py
python experiments/urban_topics_v2/city_acoustic/evidence_integration_20261002/check_integration.py
```

`integrate.py` uses four CPU workers. It reconstructs original route geometry at both source levels, then checks schedules under each target configuration. The eight-receiver conditions restrict only the quiet check; peak and cumulative exposure remain defined at all 32 receivers. Every source file is hashed before and after processing. Repeated invocation overwrites this stage's derived outputs; raw archives are read-only inputs.

Capacity upper bounds and completion-time lower bounds transfer from weaker feasible domains to stronger domains. Feasible upper-bound schedules are checked directly under the receiving constraints. Customer identities and option coordinates must match the frozen original set and catalogue. Original per-selected-customer exposure anchors remain absolute across source changes. Source and fleet interventions cannot supply exclusions for weaker models by reversing these implications.

`check_integration.py` also compares all nominal intervals with the completed operational comparison, verifies that archived evidence has not been weakened, checks table partitions, preserves all 20 references and resolves local manuscript links. Scientific claims use optimization bounds and complete paired cohorts.

The same solver and plotting environments were reused without installing dependencies. The complete policy experiment and its own reproduction commands remain in `operations_comparison_20261002/REPRODUCE.md`.

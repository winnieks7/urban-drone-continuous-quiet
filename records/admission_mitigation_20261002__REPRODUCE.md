# Reproduce the broader-acceptance resource study

This completed stage contains 36 groups, 432 settings and 242 new MILP calls. The frozen design is `registration.json`; each group has its original `result.json` and `raw_solves.jsonl`. Existing nominal evidence was reused after 108 domain-equivalence checks. Do not overwrite these archives to rerun a time-limited solver.

## Rebuild analysis without optimization

Run from this stage directory. The following commands read the saved solver results and overwrite only derived tables, reports, figures and document checks:

```sh
python collect.py
/Applications/anaconda3/bin/python figures.py
python write_report.py
python build_publication.py
python check_publication.py
```

`collect.py` verifies frozen hashes, complete outcome partitions, fixed customer identities, bound transfer and the archived schedule-check records. It does not independently prove the solver's optimality bounds. `check_publication.py` verifies manuscript tables against the complete aggregates and checks preservation of the earlier manuscript's tables and references.

The 16-option case enumeration can be rebuilt separately without optimization:

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  '/Users/diwang/Desktop/无人机论文/experiments/publication_selection/.venv/bin/python' case_analysis.py
```

The geometry checks can also be recomputed with the same environment and `finish_checks.py`. This uses four CPU workers and explicitly disables optimization calls. It rebuilds completion receipts and check files; run `collect.py` afterwards to refresh their hashes. Copy the stage first if preserving the exact timestamps and check durations is necessary.

## Execution history and fresh runs

The original commands were `run.py freeze` and `run.py run` in the solver environment. All 36 groups saved their solver outputs, but the historical checking wrapper then failed on missing `capacity_upper` metadata. The original exit status, traceback files and empty `checks.jsonl` files are preserved. The separate `finish_checks.py` adapter directly invoked the geometry checker, verified all 673 schedules and saved `checks_repaired.jsonl`. It made no additional solver calls. `CHECK_REPAIR_REGISTRATION.json` records the unchanged result hashes.

For an independent fresh solver replication, create a separate output stage and register its input hashes before running. The frozen runner intentionally refuses to overwrite an incomplete group. Its post-solve adapter issue requires the documented direct-checker step. The total design budget permits at most 540 calls; request allocation depends on existing feasible schedules and closed bounds. Runtime-limited optimizer trajectories may differ across machines. Preserve every returned result and compare valid bounds and complete partitions, rather than requiring identical incumbents.

The original solver runtime was Python 3.12.14, NumPy 2.5.3 and SciPy 1.18.1. Four CPU workers were used, with one HiGHS thread and OMP/OPENBLAS/MKL thread limits set to one. Figures used the existing Anaconda Python and Matplotlib 3.7.2. No new environment or remote compute was provisioned.

## Comparison scope

All resource arms use the same 315 group-specific accepted customer records and physical route–departure catalogue. Target-specific acoustic screening can reopen options after source reduction. Absolute exposure budgets retain nominal-source anchors. Source reduction is a hypothetical uniform −3 dB change, with flying and hovering mean-square contributions multiplied by 10^(−3/10).

The earlier 275-record resource study uses different accepted sets and a strict catalogue. Resource comparisons are matched within each study. Cross-study differences include both acceptance and catalogue effects. All exclusions, unresolved outcomes and numerical-zero time differences remain available. Reported intervals are optimization bounds, not confidence intervals.

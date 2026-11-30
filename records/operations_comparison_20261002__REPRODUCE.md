# Reproduction and source records

The experiment reuses the existing local CPU environment; no GPU, remote service or new package installation is required. The exact executable and versions are in `registration.json`. Scenario inputs and all historical witness sources are covered by its SHA256 map.

## Verify and regenerate analysis

From this directory, use the existing environment:

```sh
PAPER_PY='/Users/diwang/Desktop/无人机论文/experiments/publication_selection/.venv/bin/python'
PLOT_PY='/Applications/anaconda3/bin/python'
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
"$PAPER_PY" collect.py
"$PAPER_PY" verify.py
"$PAPER_PY" route_identity_check.py
"$PLOT_PY" figures.py
"$PLOT_PY" mechanism_figure.py
"$PAPER_PY" write_report.py
```

`collect.py` reads all 36 primary and 36 extension result files and reconstructs the 1,296-setting comparison. It checks model nesting before transferring bounds and checks candidate applicability before sharing new witnesses. `verify.py` checks frozen input/code hashes, raw objectives, objective intervals, complete group coverage and final customer identities. `figures.py` creates the aggregate figures; `mechanism_figure.py` selects the first qualifying unchanged-route example in a fixed order. `write_report.py` generates the Chinese report and English Results section directly from these tables.

Plotting uses the existing Anaconda environment (Matplotlib 3.7.2, NumPy 1.26.4, SciPy 1.17.1), because the solver environment does not contain Matplotlib. No packages were installed. All MILP runs used the registered solver environment; the plot scripts do not solve optimization problems.

## Original execution

The primary experiment used `run.py freeze` followed by `run.py run`. Its 36 groups each contain 28 settings: 20 strict-catalogue policy settings, four broad-catalogue fixed-A settings and four settings for the newly selected broad-catalogue reference set. Identical effective catalogues and identical customer sets are recorded as aliases rather than fresh solves. Exposure settings can require two optimization calls; unavailable full-customer witnesses trigger the separately recorded capacity request.

The stronger-baseline extension was frozen with `extend_baselines.py freeze`. It adds two policies at four quiet durations per group, giving 288 settings. Its 190-rule batch library is listed in `baseline_extension/registration.json`. `queue_extension.py` ran the registered per-group evaluator as primary workers became free. It conservatively counts every unfinished primary group against a shared maximum of four concurrent workers. It waits for a group's primary result before running that group's extension; model definitions and solve budgets are unchanged. The scheduler hash and execution policy are in `baseline_extension/execution_receipt.json`.

Existing run directories are never overwritten. For a fresh computational repetition, copy the code and plans into a new sibling experiment directory under `city_acoustic`, preserve the same input paths, rerun the sanity checks and freeze a new registration before launch. Retain the new timestamp and raw solver outputs: finite-time MILP incumbent discovery can vary, so compare feasibility and bound intervals rather than expecting byte-identical schedules.

## File map

| File or folder | Content |
|---|---|
| `runs/gXX/raw_solves.jsonl` | Every primary raw solve, original-coordinate options and bounds |
| `runs/gXX/result.json` | Primary policy and catalogue results, shared checked witness bank |
| `runs/gXX/geometry_checks.jsonl` | Reconstruction from route-node coordinates |
| `baseline_extension/gXX/` | Stronger route and batch results, new witnesses and checks |
| `summary/gXX_evidence.json` | Final common-evidence assembly, leaving raw records unchanged |
| `summary/all_settings.csv` | All 1,296 settings |
| `summary/policy_comparisons.csv` | Same-customer paired time differences |
| `summary/quiet_premiums.csv` | Within-catalogue and within-customer-set quiet premiums |
| `summary/exposure_tradeoffs.csv` | Exposure-objective differences under common time caps |
| `summary/exposure_witness_pairs.csv` | Actual paired witness metrics, including zero and adverse changes |
| `summary/catalogue_effects.csv` | Fixed-A effects of removing strict pre-screening |
| `summary/new_acceptance.csv` | New reference sets and acceptance-capacity bounds |
| `figures/mechanism_selection.json` | Exact selected example, schedules and selection rule |
| `VERIFICATION.json` | Check counts and scope |

The primary and extension computational budgets are distinguished in their registrations. The extension was added after the primary experiment began; it is not represented as part of the original registration. These records provide experiment traceability, not an external preregistration service or independent human peer review.

# Computational provenance and development history

This companion record preserves computational checks and historical processing details relocated during the 2 October 2026 prose revision. The manuscript and supplementary methods describe the final models, settings and results. The entries below describe the research workflow and do not constitute new experiments or a portable code release.

Numerical data and the original linked records remain unchanged. The historical metadata-wrapper repair is retained below; the recorded repair changed the checker invocation after solver outputs had been saved and made no further optimization calls. Original experiment records remain the authority for exact processing details.

## Additional computational details

### Capacity and fixed-customer comparisons

The restricted problem assessed retention of A, while the global F problem allowed customer selection from all offered orders. A feasible $`F_A`$ schedule was also globally F feasible. Upper bounds for $`F_A`$ applied to retention of A, while global F capacity required a separate bound. The original Salford study solved both global-capacity problems and supplied the six equal-capacity identity cases. Later demand, city and intervention studies evaluated fixed-customer retention and time.

### Time formulations and solver bounds

The duration and intervention studies minimized $`-M\sum_o x_o+\sum_o\ell_o x_o`$, where $`M=1+\sum_{j\in A}\max_{o:j(o)=j}\ell_o`$. Because a full-A feasible solution was already known, the lexicographic objective first retained all A and then minimized total time. Full-A incumbents supplied time upper bounds; partial incumbents were retained as capacity evidence.

A solver dual bound D supplied the shifted time bound $`D+M|A|`$. The reported lower bound combined this with the sum of per-order minimum option times, subtracted 0.0001 s, and respected nonnegativity. Upper bounds came only from checked full-A schedules. Given time intervals $`[L_R,U_R]`$ and $`[L_F,U_F]`$, we reported the premium interval in main Equation (8).

A lower endpoint above 0.001 s was classified as positive; an upper endpoint at most 0.001 s was numerical zero; the remainder was unresolved. The tolerance applied to each problem’s total cost. Valid cross-arm implications were recorded separately: an F witness was also R feasible, and an R lower bound also bounded F. The operational-policy time models instead selected exactly one option per required customer and minimized total completion time directly. Both formulations supply bounds on the same full-customer optimum. Bound propagation followed completion of the allocated solves.

### Acoustic parameter estimation

An approximate digital A-weighting filter preceded 100 ms mean-square binning. Flyover background was estimated from the first and last 2 s and subtracted before fitting. Two central-microphone flyovers fitted K and selected $`\beta`$ from the fixed grid 0–4 in steps of 0.25. The chosen parameters were $`K=0.376676\ \mathrm{Pa^2m^2}`$ and $`\beta=1.75`$. A separate central hover recording set $`K_h=0.066661\ \mathrm{Pa^2m^2}`$, retaining its background contribution.

### Solve allocation and evidence reuse

Each capacity or time request had a nominal 30 s budget, with one solver thread and at most four local workers. Checked schedules and valid bounds were reused across nested settings. Supplement S2 gives the preprocessing, solve allocation and bound propagation procedures. Supplement S1 describes the supporting Salford and Bristol studies, which used distinct demand and boundary designs.

For the original customer sets, duration and resource configurations were reassembled from a common pool of archived schedules and bounds, including the operational-policy results. A reused schedule was checked under the target constraints. A setting was weaker if its quiet requirement was no longer, its fleet no smaller and its source level no higher. Its capacity upper bound and time lower bound then also applied to a stronger setting. The q = 0 reference retained the common acoustic and operating constraints with joint quiet removed. Algorithm 1 describes the evaluation, and Supplement S2 gives the solve order and reuse of earlier nominal results.

### Intervention constraints

Peak and quiet thresholds, flight budgets, deadlines, edge and depot resources were unchanged. Nominal per-order exposure budgets were preserved for every selected subset of A. The implementation obtained this fixed absolute budget by scaling source and route-energy coefficients and applying exposure factor $`1.05/s`$ to the scaled route anchors.

### Operational-policy computation

Each time solve had a 30 s limit; the exposure policy used two 15 s stages. When no full-customer witness was found, an additional capacity solve evaluated retained count. This capacity solve omitted the full-customer time cap. Its partial schedules therefore contributed capacity evidence separately from full-customer time comparisons. Supplement S3 gives all policy definitions, the initial and expanded baseline libraries, and the allocation of 1,614 MILP calls across 1,296 settings.

### Broader-catalogue resource computation

Each intervention received a 30 s capacity request when no full-customer schedule was available, followed by a 30 s equality-constrained time request after feasibility was established. Existing closed time bounds were reused. The completed study used 242 MILP calls and 673 geometry-based schedule checks. Each reported comparison uses the final common evidence for this customer set and catalogue. Supplement S4 gives allocation details, individual-flight eligibility and complete outcomes.

### Perturbation computation

Reoptimization used all 36 groups at both quiet durations, including those without a nominal full-customer schedule. It minimized total completion time while serving every accepted customer once, with each perturbation known before scheduling. Each setting received at most one 20 s MILP request. Necessary singleton screening and minimum-exposure bounds could exclude full retention analytically. Bounds and checked schedules were reused only under valid domain implications. Fixed-execution recovery required a different feasible schedule for the same customers after the frozen schedule failed. The three position fields were reported separately; comparisons were descriptive and optimum-value intervals retained solver uncertainty.

### Computational implementation

The duration and intervention requests used the feasibility-gated lexicographic formulation; the operational policies used full-customer equality constraints. Supplements S2 and S3 specify these request rules. Reassembly of the original-customer study added no optimization calls and checked 576 configuration-specific schedules. At eight protected receivers, quiet checks used that subset while peak and aggregate exposure constraints continued to cover all 32 receivers.

The intervention run fixed 83 source and input files before solving and used Python 3.12.14, NumPy 2.5.3 and SciPy 1.18.1. It assessed 432 arms: 144 q = 0 references and 288 protected settings. Among the protected settings, 72 nominal arms reused earlier results and 216 assessed new interventions. Feasibility-dependent allocation led to 329 new MILP calls out of a planned maximum of 540. Figures were generated with Python 3.11.5 and Matplotlib 3.7.2.

Of the 329 new intervention MILPs, 264 returned solver status 0 and 65 reached their limits with status 1. Schedule reconstruction covered 1,306 group–source route records and 1,227 feasibility checks.

Per-group records retain solver outputs, intermediate and final schedules, and sources of transferred bounds. The numeric reconstruction recomputed 280 raw time-bound identities, 1,825 uses of retention upper bounds and 570 uses of time lower bounds, together with classifications and aggregates. Feasibility and interval arithmetic were checked from the stored records; the reported optimal-value bounds use the floating-point solver outputs.

The integrated [configuration table](../source_data/evidence_integration_20261002__summary__all_settings.csv) contains 576 arms across the 36 groups. These include 216 protected nominal duration/coverage settings, 216 protected intervention settings and 144 q = 0 resource references. The shared nominal settings appear once. Main Tables 1, 2, 4 and 5 use this final common evidence pool, so nominal classifications agree throughout the manuscript.

Reassembly held original customer identities, the strict catalogue and absolute nominal-source exposure anchors fixed. It collected schedules from the duration, intervention and operational-policy studies, excluding options outside that common catalogue or customers outside the original set. All schedules were rechecked under their target constraints. At eight protected receivers, quiet was checked only on those receivers; peak and cumulative exposure retained their 32-receiver definitions. Bound propagation additionally respected receiver-set inclusion. Geometry reconstruction checked 576 reported schedules and all source-input hashes remained unchanged. No new MILP call was made.

The final nominal partition at q = 180 s and 32 receivers is 35 full-retention groups, one exclusion and zero unresolved groups. At q = 360 s it is 18, eight and ten. Relative to the archived intervention analysis, group 28 gains a full-customer witness at 180 s under nominal and source-reduced configurations. Group 23 gains an exclusion at 360 s under nominal resources. The [evidence changes](../source_data/evidence_integration_20261002__summary__evidence_changes.csv) record these updates and the tightening of time bounds. They are updates to the evidence for the same models.

All previously established duration and intervention witnesses remain represented or improved. The [verification record](evidence_integration_20261002__VERIFICATION.json) reports input hashes, schedule checks and nesting checks. The new operational-policy and acceptance comparisons appear in Supplement S3.

The figure files include editable PDF/SVG exports, PNG previews, trajectory-segment and schedule-time CSVs, and rolling-window values. Dense building surfaces are rasterized at 600 dpi in vector exports; axes, labels and trajectory lines remain vector elements. Reconstruction scripts and input records are linked in the provenance index.

The first experimental registration used a route-first version that selected from all original physical routes and a 40-rule batch library restricted to periods up to 300 s. A documented extension added the eligible-route and 190-rule versions across all groups and quiet durations. Both original variants remain in the source tables. The stronger versions are used for the main operational comparison.

All distinct retained witnesses were reconstructed from the original route-node coordinates. Checks covered flight and delivery times, fleet and shared-resource occupancy, acoustic envelopes and cumulative exposure. Policy restrictions and the padded rolling-window criterion were then checked for each reported full-customer witness. Source inputs, experimental code and plans were hashed before execution; complete raw records, including unresolved cases, accompany the comparison tables.

The primary run contained 1,008 settings and the expanded baseline run added 288, for 1,296 settings across 36 groups. They executed 1,614 MILP calls, with 969 geometry-based witness checks across both runs. Analytic returns and shared-domain aliases are recorded separately. Verification metadata and unresolved outcomes are documented in the [operational verification record](operations_comparison_20261002__VERIFICATION.json) and [reproduction instructions](../DATA_GUIDE.md).

The final nominal-resource intervals were compared with the integrated duration/resource evidence. They agree to numerical tolerance, so the operational comparisons and main intervention tables refer to the same nominal costs and classifications. The integration adds no solver calls. Numerical source data are mapped in the [data guide](../DATA_GUIDE.md).

The experiment contained 432 arms across 36 groups: 144 q = 0 references and 288 protected settings. The customer sets were frozen after the archived acceptance counts closed. Nominal-model equivalence was checked in 108 group–duration combinations. The new intervention requests made 242 MILP calls, of which 172 returned optimal status and 70 reached their limits. All 673 returned or reported schedules passed geometry, resource and acoustic reconstruction, covering 1,306 group–source route records. Forty-eight constructed configurations were also compared against exhaustive enumeration, including options made eligible by source reduction.

Capacity upper bounds and time lower bounds transferred from weaker domains to stronger domains. Reused schedules were rechecked under the target configuration. No new nominal full-retention or exclusion classifications arose from the final evidence pool. The archived and final nominal partitions therefore agree with main Table 3.

The [source-data index](../DATA_GUIDE.md) maps all 432 arms, paired contrasts and blocked-customer identities to the accompanying numerical data. The frozen input and source hashes remained unchanged. A metadata mismatch in the historical checking wrapper was repaired using the direct geometry checker after solver outputs had been saved. This repair made no additional optimization calls; the [repair record](../DATA_GUIDE.md) and original logs are retained.

The original-customer resource study used 275 customer records and a strict catalogue; this study uses 315 records and the complete physical catalogue. Within each study, all resource comparisons fix customer identities and candidate options. Cross-study differences include both acceptance and catalogue effects. Source reductions are hypothetical, and neither study measures resident response or procurement costs.

The design contained 648 perturbed settings and 369 fixed-execution comparisons, with 41 additional nominal execution checks. It required 209 MILP calls: 104 returned optimal status, 20 returned infeasibility and 85 reached the time limit. Analytic bounds and existing schedules handled the other settings. Independent route reconstruction covered 4,840 group–condition route records and 782 schedule evaluations. Invalid frozen executions were retained with their constraint outcomes. No new nominal full-retention classification arose from the final schedule pool.

The original Salford time study included all 116 eligible customer sets. New-demand and Bristol studies evaluated every planned problem, allocating retention and time solves when their feasibility conditions were met. Reference and quiet-constrained time solves alternated in order by problem index. Each had a nominal 10 s limit, zero relative MIP gap, presolve enabled and one solver thread, with two local workers. Capacity requests included preprocessing according to the stored protocol. The original retention study also reused earlier valid schedules and bounds. These procedures support feasibility and optimal-value comparisons; solver speed was not an evaluated outcome.

The tested allowances were 0, 1, 5, 10 and 30 s per customer, with b = 0 using the numerical-zero convention. These analyst-selected values apply to the average change in optimized completion time; individual customer delays can differ. Every duration–allowance combination used the same 72 problems and 608 reference-customer records. Case-level data also report relative premium bounds $`100\underline\Delta/U_R`$ and $`100\overline\Delta/L_R`$, with positive $`L_R`$. The allowance analysis required no further optimization.


## Finite extension, 13 November 2026

Supplement S7 adds 390 parameter settings and two further acoustic events with nine correlated channels per event. All 217 full-retention settings passed reconstruction. The retained final group records contain 74 MILP calls. The first attempted checking pass failed on absent reporting metadata after the original geometry checker; seven completed groups were retained and other groups rerun with the same geometry checker called directly. The failed-group progress records contain 41 additional MILP calls, so 74 is not the total development-compute count. Those failed intermediate solve outputs were not checkpointed; their code, registration, progress and failure log remain. A subsequent diagnostic group-02 call invoked no new MILP. No model, scientific setting or solver budget was changed to obtain favorable outcomes. This extension is not a runtime comparison. A single audio transfer initially failed the provider checksum; the subsequent full transfer matched it, as do all eighteen recordings. The code package provides the complete retained outputs and reconstruction commands.

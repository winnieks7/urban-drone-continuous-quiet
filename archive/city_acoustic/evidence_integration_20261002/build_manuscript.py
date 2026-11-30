"""Build the integrated manuscript from verified common-evidence tables."""
from pathlib import Path
import json, math, re

BASE=Path(__file__).resolve().parent;CITY=BASE.parent
OPS=CITY/'operations_comparison_20261002'
OLD=CITY/'closest_work_20261002/manuscript/FULL_MANUSCRIPT_SHANGHAI.md'
original=OLD.read_text()
summary=json.loads((BASE/'summary/summary.json').read_text())
assert summary['passed'] and summary['geometry_checks']==576
ag={(r['variant'],r['receivers'],r['q']):r for r in summary['aggregates']}
op=json.loads((OPS/'summary/summary.json').read_text())
routes=json.loads((OPS/'summary/route_identity_crosscheck.json').read_text())
assert len(routes['same_routes_groups'])==19 and not routes['exposure_only_groups']
out=BASE/'manuscript';out.mkdir(exist_ok=True)
def table(headers,rows):
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])
def interval(lo,hi):return f'[{math.floor(lo*100)/100:.2f}, {math.ceil(hi*100)/100:.2f}]'
def trip(label):
    a=op['aggregate'][label];return f"{a['full']} / {a['infeasible']} / {a['unresolved']}"
def resource_table():
    rows=[]
    for q in [180,360]:
        for v,name in [('nominal','2 / nominal'),('fleet3','3 / nominal'),('quiet3db','2 / −3 dB'),('combined','3 / −3 dB')]:
            a=ag[v,32,q]
            rows.append([q,name,a['full'],a['excluded'],a['unresolved'],a['certified_rescues'],f"{a['premium_positive']} / {a['premium_zero']} / {a['premium_unresolved']}"])
    return table(['Quiet (s)','UAVs / source','Full retention','Excluded','Unresolved','Proved restorations','Own premium: positive / zero / unresolved'],rows)
duration=[];allowance=[];savings=[]
for q in [60,180,360]:
    for rec in [8,32]:
        a=ag['nominal',rec,q]
        duration.append([q,rec,a['full'],a['excluded'],a['unresolved'],a['premium_positive'],a['premium_zero'],a['premium_unresolved']])
        allowance.append([q,rec]+[a['allowance5_'+k] for k in ['within','above','full_retention_excluded','cost_unresolved','retention_unresolved']])
for q in [180,360]:
    for v,name in [('fleet3','3 / nominal'),('quiet3db','2 / −3 dB'),('combined','3 / −3 dB')]:
        a=ag[v,32,q]
        savings.append([q,name,a['paired_full'],a['saving_positive'],a['saving_zero'],a['saving_unresolved'],interval(a['median_saving_lower'],a['median_saving_upper'])])
t1=table(['Quiet (s)','Receivers','Full retention','Excluded','Unresolved retention','Positive premium','Numerical zero','Unresolved premium'],duration)
t2=table(['Quiet (s)','Receivers','Within allowance','Above allowance','Full retention excluded','Cost unresolved','Retention unresolved'],allowance)
t3=table(['Reference commitments','Customer records','q = 60 s','q = 180 s','q = 360 s'],[
    ['Original acceptance',275,*[trip(f'strict_joint_q{q}') for q in [60,180,360]]],
    ['Broader-catalogue acceptance',315,*[trip(f'newA_joint_q{q}') for q in [60,180,360]]]])
t5=table(['Quiet (s)','Intervention','Paired groups','Positive savings','Numerical zero','Unresolved savings','Median savings bound (s/customer)'],savings)

title='# Planning continuous quiet in urban drone delivery through scheduling, service commitments and resource choices'
abstract='''Urban drone delivery creates a planning problem that combines residential sound conditions with commitments to accepted customers. We develop a mixed-integer framework requiring continuous quiet at residential receivers in every rolling window while limiting peak and cumulative acoustic contributions. The framework measures customer retention and minimum completion-time cost, then compares scheduling policies, admission rules and resource changes. Shanghai simulations use road and building data, delivery acceptance-time patterns and synthetic destinations, producing 36 operational groups from 18 paired task/date samples. In 19 groups, schedules with identical customers, routes and cumulative exposure crossed a quiet target through changes in departure timing. One such pair increased minimum continuous quiet from 185 to 365 s, with 16.7 s additional completion time per customer. Requiring 180 s quiet in each 900 s window preserved all original customers in 35 groups under joint scheduling, compared with 32 under eligible route-first scheduling. Adding one UAV retained all 36 sets and reduced optimal completion time in 30 of the 35 nominally retainable groups. Removing the long-quiet pre-screen before acceptance increased accepted customer records from 275 to 315, while making subsequent long-quiet commitments harder to fulfil. These results establish temporal scheduling as a practical complement to acoustic exposure control and connect recurring quiet to delivery acceptance and resource decisions.'''
intro=original.split('## 1. Introduction\n\n',1)[1].split('## 2. Related work',1)[0]
intro=intro[:intro.index('This study develops')]+'''This study connects recurring continuous quiet to the service decisions needed to provide it. The model combines overlapping acoustic contributions with receiver-level rolling quiet, peak limits and cumulative-exposure budgets. Fixed-customer comparisons then quantify the minimum service-time increment and identify commitments that require operational changes. A Shanghai application tests whether departure timing can improve quiet at unchanged routes and exposure, and compares scheduling flexibility, order acceptance and resource interventions. Supporting Salford and Bristol cases examine customer identity and quiet-duration tradeoffs.\n\n'''
related=original.split('## 2. Related work\n\n',1)[1].split('## 3. Methods',1)[0]
related=related[:related.index('We translate this interest')]+'''We translate temporal acoustic structure into a recurring service requirement at each residential receiver. The added contribution is the connection between that requirement and three operational decisions: rescheduling accepted customers, selecting future commitments and allocating fleet or source improvements. Matched comparisons separate changes in departure timing from changes in routes and total exposure. They also measure the service cost on the same customers, allowing recurring quiet to inform delivery planning alongside aggregate acoustic objectives.\n\n'''
methods=original.split('## 3. Methods\n\n',1)[1].split('### Computational workflow',1)[0]
methods=methods.replace('The space–time view in Figure 4','The space–time view in Figure 6').replace('schedules in Figure 4','schedules in Figure 6')
methods=methods.replace('The implementation minimized', 'The duration and intervention studies minimized')
methods=methods.replace('Only nonempty A already proved fully retainable entered the time study.',
    'The duration and intervention studies evaluated time costs for nonempty customer sets already proved fully retainable. The operational-policy study also attempted full-customer equality models directly.')
methods=methods.replace('This bound propagation followed completion of the paired solves.',
    'The operational-policy time models instead selected exactly one option per required customer and minimized total completion time directly. Both formulations supply bounds on the same full-customer optimum. Bound propagation followed completion of the allocated solves.')
methods=methods.replace('All configurations were compared using the same final pool of feasible schedules and bounds.',
    'All reported duration and resource configurations were reassembled from a common pool of archived schedules and bounds, including the operational-policy results.')
methods=methods.replace('its source level no higher; its capacity upper bound',
    'its source level no higher; its capacity upper bound')
methods=methods.replace('Each intervention also had its own q = 0 comparison, which measured the quiet premium for that fleet and source configuration.',
    'Each intervention also had its own q = 0 comparison, which measured the quiet premium for that fleet and source configuration. The paired depot alternatives share task/date samples; the analysis reports complete partitions and optimization bounds without independence-based significance tests.')
methods=methods.replace('For each destination, the route library combined a shortest path with paths weighted by mean modelled acoustic contributions at the first eight or all 32 receivers, using weights 5 and 20.',
    'For each destination, the route library combined a shortest path with acoustically weighted paths. Acoustic weights used mean modelled contributions at the first eight or all 32 receivers, with weights 5 and 20.')
methods=methods.replace('Moving the start of an arbitrary window back to the previous grid boundary shifts it by less than 5 s; trimming the overlap can remove less than that amount from the guaranteed run.',
    'Moving an arbitrary window start back to the previous grid boundary shifts it by less than 5 s. Trimming the overlap removes less than that amount from the guaranteed run.')
methods=methods.replace('A setting was weaker if its quiet requirement was no longer, its fleet no smaller and its source level no higher; its capacity upper bound and time lower bound then also applied to a stronger setting.',
    'A setting was weaker if its quiet requirement was no longer, its fleet no smaller and its source level no higher. Its capacity upper bound and time lower bound then also applied to a stronger setting.')
policies=r'''### Scheduling policies and acceptance rules

Operational policies were compared on the same 36 groups, original customer sets, two UAVs and 32 protected receivers. Joint scheduling selected both routes and departures to minimize completion time. Eligible route-first scheduling fixed each customer's lowest-exposure route from the common eligible catalogue, then optimized departures. Ties were broken by flight time and route index. Batch scheduling optimized over 190 periodic departure rules, selecting routes and departure assignments within the chosen rule. The rules varied period, phase and departure interval while retaining fleet, depot and corridor constraints.

Exposure-oriented scheduling minimized cumulative acoustic exposure under a common time cap, \(T_0+\epsilon|A|\), with \(\epsilon=0\) or 60 s/customer. Here \(T_0\) was a checked feasible full-customer time from the preceding nominal experiments. A second solve minimized completion time at the best available exposure plus a numerical tolerance. Each policy was evaluated at q = 0, 60, 180 and 360 s. Comparing q = 0 and quiet-constrained exposure schedules identified pairs with identical customers, routes and exposure but different temporal arrangements. Natural quiet was measured for the selected q = 0 schedules.

Each time solve had a 30 s limit; the exposure policy used two 15 s stages. When no full-customer witness was found, an additional capacity solve evaluated retained count. This capacity solve omitted the full-customer time cap. Its partial schedules therefore contributed capacity evidence separately from full-customer time comparisons. Supplement S3 gives all policy definitions, the initial and expanded baseline libraries, and the allocation of 1,614 MILP calls across 1,296 settings.

The acceptance comparison removed the original q = 360 s singleton pre-screen while retaining the common peak screen. We first evaluated the original customers in this broader catalogue, then solved a new acceptance problem over all 12 offered orders. The returned customer sets were evaluated as separate commitments. Under nonnegative acoustic contributions, any option in a joint-quiet feasible schedule must also meet that quiet requirement individually. Singleton screening at the required q is therefore exact. The strict and broader catalogues have identical q = 360 s feasible schedules for fixed customers, while their q = 0 reference times can differ. At shorter requirements, both feasible domains can expand.

### Computational workflow

Algorithm 1 connects the customer-retention, time and intervention comparisons. Shared evidence improves the bounds on each problem while preserving its customer identities, catalogue and constraints. Geometry-based checks reconstruct flight times, resource occupancy and sound contributions from the original route nodes.

**Algorithm 1. Evaluate recurring quiet on fixed service commitments.**

**Input:** customer set A; candidate catalogue O; quiet requirements Q; fleet/source configurations V; scheduling policies P; archived schedules and bounds.

**Output:** retention partitions, completion-time bounds, quiet premiums and matched intervention or policy contrasts.

```text
 1  Freeze customer identities, option coordinates and nominal exposure anchors.
 2  For each registered configuration, policy and quiet requirement:
 3      Construct the target resource, acoustic and policy constraints.
 4      Recheck available schedules against every target constraint.
 5      Execute the allocated capacity/time or exposure requests; retain raw bounds.
 6      Reconstruct returned schedules and store their feasible target settings.
 7  After all allocated requests, for every target k:
 8      l_k ← largest retained count in the checked schedule bank.
 9      u_k ← smallest valid capacity upper bound from a weaker domain.
10      Classify full retention if l_k = |A|, excluded if u_k < |A|,
11          and unresolved otherwise; retain all three categories.
12      If full retention is established:
13          U_k ← least completion time among checked full-A schedules.
14          L_k ← largest valid analytic or solver lower bound from a weaker domain.
15  Bound quiet premiums against each configuration's q = 0 problem.
16  Compare policies and resources only on paired full-A time problems.
17  Count a restoration only when nominal full retention is excluded
18      and an intervention serves every customer in A.
19  Recheck reported schedules and retain all bound sources and unresolved cases.
```

The duration and intervention requests used the feasibility-gated lexicographic formulation; the operational policies used full-customer equality constraints. Supplements S2 and S3 specify these request rules. Reassembly added no optimization calls and checked 576 configuration-specific schedules. At eight protected receivers, quiet checks used that subset while peak and aggregate exposure constraints continued to cover all 32 receivers.

'''
results=f'''## 4. Results

### Departure timing changes quiet at unchanged routes and exposure

Departure timing provided an acoustic planning choice even when customers, routes and cumulative exposure were fixed. Across the exposure-oriented comparisons, 19 distinct groups had schedule pairs whose q = 0 schedule fell below a quiet target and whose constrained schedule reached it. Each pair used the same route for every customer and preserved cumulative exposure within 10⁻⁸ Pa²s. Changes in flight overlap and event spacing therefore changed continuous quiet without reducing integrated acoustic contribution.

Figure 3 illustrates the first qualifying pair in the fixed group, allowance and duration order. Both schedules served nine customers with two UAVs and shared a 60 s/customer completion-time allowance. Changing departures increased the minimum continuous quiet across all receivers and rolling windows from 185 to 365 s. The two schedules differed by 16.7 s/customer in completion time. This is the cost of the illustrated schedule change; minimum quiet premiums are evaluated separately below.

![Same routes and exposure, different continuous quiet]({OPS/'figures/temporal_reorganization.png'})

**Figure 3. Temporal reorganization at unchanged routes and cumulative exposure.** The first qualifying pair is group 01 in the lower-record-volume tile with the eastern depot. Both schedules serve the same nine customers, use the same route per customer and share a 60 s/customer completion-time allowance. The upper panel optimizes exposure at q = 0; the lower panel additionally requires q = 360 s. The displayed receiver (23) and 900 s window are the baseline schedule's worst case. Shading marks 185 and 375 s quiet intervals within this window. Titles report the global minima, 185 and 365 s, across all 32 receivers and rolling windows. The dashed line marks the 45 dBA contribution threshold; values below 20 dBA are clipped for display. Case selection follows the fixed group order.

An exposure objective often produced useful quiet intervals without explicitly requiring them. At q = 0, the selected exposure schedules with a 60 s/customer allowance naturally reached 180 s quiet in 24 groups and 360 s in six. The completion-time schedules reached these durations in 22 and five groups, respectively. The 19 matched target-crossing pairs show the additional role of explicitly controlling temporal structure. Supplement S3 reports every group and the corresponding exposure and time changes.

### Quiet duration and scheduling flexibility determine service costs

Short quiet requirements were compatible with all original commitments. A 60 s requirement preserved all 36 customer sets at numerical-zero minimum additional time under both receiver scopes (Table 1). With 32 protected receivers, 180 s retained 35 sets and excluded one; 360 s retained 18, excluded eight and left ten unresolved. The customer set and candidate catalogue remained fixed within each group.

**Table 1. Customer retention and quiet premiums across quiet durations and receiver coverage.**

{t1}

Every retention partition contains all 36 groups. Premium classifications apply to the full-retention groups in that row. All tables use the final common evidence pool. Positive and numerical-zero classifications use a 0.001 s tolerance on total cost.

The service-time allowance separates quiet requirements that fit current commitments from those requiring more time. At 180 s and 32 receivers, a 5 s/customer allowance accommodated 25 groups, while four required a larger allowance (Table 2). Six fully retainable groups had unresolved cost and one excluded full retention. At 360 s, only seven groups were demonstrated within the allowance. Duration choices consequently affect both the time needed to fulfil commitments and their feasibility.

**Table 2. Retention under a 5 s/customer minimum quiet-premium allowance.**

{t2}

Each row includes all 36 groups. The allowance applies to optimized total release-to-completion time divided by the number of original customers. Individual customer delays can differ.

Preserving route and departure flexibility also increased demonstrated retention (Figure 4). At 180 s, joint scheduling retained all customers in 35 groups, eligible route-first scheduling in 32 and the 190-rule batch policy in 26. At 360 s, the corresponding counts were 18, 16 and 12. The route-first and batch policies already excluded full retention in three and eight groups at q = 0. These restrictions thus affect general service capacity as well as accommodation of quiet.

Among groups fully retainable under both policies, eligible route-first scheduling added little completion time. Its median cost relative to joint scheduling was bounded by 0.04–0.69 s/customer at 180 s and 0.13–0.91 s/customer at 360 s. Batch scheduling incurred larger median costs, 21.42–25.36 and 23.24–23.68 s/customer, respectively. These paired comparisons quantify the value of operational flexibility; all per-group bounds and cohort sizes appear in Supplement S3.

![Policy restrictions and customer retention]({OPS/'figures/policy_retention.png'})

**Figure 4. Customer retention under scheduling policies.** Each row contains all 36 groups with the original customers, two UAVs and 32 receivers. Colours distinguish checked full retention, exclusion and unresolved settings. Joint, eligible route-first and batch scheduling minimize completion time subject to the indicated policy restrictions. Exposure-first rows additionally impose a common completion-time cap of T₀ or T₀ + 60|A| s. Their feasibility therefore includes that additional requirement. The original route-first and 40-rule batch variants remain in Supplement S3.

### Acceptance rules determine the commitments carried into quiet planning

Broadening the catalogue affected admission more than completion time for existing customers. Removing the q = 360 s singleton pre-screen expanded the options for original customers in nine groups. It reduced their q = 0 optimum time in four groups; the other 32 changes were numerical zero. Full-retention counts for the original customers were unchanged at each tested quiet duration. At 360 s, the singleton-screening property makes the quiet-feasible schedule sets identical even when the reference time changes.

Re-solving acceptance in the broader catalogue increased the maximum accepted count in 16 groups, with all 36 capacity bounds closed. The returned sets contained 315 customer records, compared with 275 originally. They also created more demanding long-quiet commitments (Table 3). At 180 s, 29 of these sets were fully retainable, two were excluded and five remained unresolved. At 360 s, full retention was established for 12 sets and excluded for 20. Admission capacity and subsequent quiet-compatible service therefore need to be considered together.

**Table 3. Quiet fulfilment after two acceptance rules.**

{t3}

Entries give full retention / exclusion / unresolved groups, with denominator 36. The original sets use the q = 360 s singleton-qualified catalogue. Broader-catalogue acceptance removes that quiet pre-screen while retaining the peak screen. Both acceptance problems retain the common operating constraints and omit joint quiet. The two rows contain different commitments; their completion times are evaluated separately. Eighteen returned customer sets changed, including cases with alternative maximum-cardinality solutions.

### Fleet capacity and source reduction address different service constraints

Adding one UAV made the 180 s requirement feasible for every original customer set (Table 4; Figure 5). Nominal resources and source reduction alone each retained 35 sets and excluded one. Fleet expansion therefore restored the one commitment set excluded under nominal resources. At 360 s, full retention was established in 18 nominal, 20 fleet-only, 22 source-only and 24 combined configurations.

**Table 4. Retention and quiet premiums under fleet and source interventions.**

{resource_table()}

Every configuration contains all 36 groups and uses the same customers and candidate catalogue. A proved restoration requires nominal exclusion and an intervention schedule serving all customers. Each configuration's own quiet premium uses its own q = 0 reference and is conditional on its full-retention groups.

![Fleet and source interventions on fixed commitments]({BASE/'figures/mitigation_retention.png'})

**Figure 5. Retention under fleet and source interventions.** Panels a and b compare 180 and 360 s quiet in every 900 s window at all 32 receivers. Each bar contains all 36 groups; labels give counts. Blue-green indicates full retention, terracotta exclusion and grey unresolved retention. Configurations combine two or three UAVs with nominal or hypothetical uniformly reduced source levels (−3 dB). Customer identities, routes, departure options and absolute nominal-source exposure budgets are fixed.

The combined 360 s configuration restored two sets excluded under nominal resources and served four sets whose nominal retention remained unresolved. Source reduction alone served four additional sets, all from the nominally unresolved category. Even with both interventions, three groups excluded full retention and nine remained unresolved. One group at each duration established full retention with fleet expansion while source reduction alone excluded it. No reverse contrast or case requiring both interventions jointly was established.

### An extra UAV shortens service time within retainable customer sets

Fleet expansion also reduced completion time when nominal resources could already fulfil the quiet requirement. Adding one UAV reduced the optimum in 30 of 35 paired groups at 180 s and 16 of 18 at 360 s (Table 5). Median savings per customer were bounded by {interval(ag['fleet3',32,180]['median_saving_lower'],ag['fleet3',32,180]['median_saving_upper'])} s and {interval(ag['fleet3',32,360]['median_saving_lower'],ag['fleet3',32,360]['median_saving_upper'])} s. Source reduction alone produced positive savings in six and five groups, with cohort medians close to numerical zero.

**Table 5. Optimal completion-time savings relative to nominal resources.**

{t5}

All interventions use the same nominally retainable cohort at each duration: 35 groups at 180 s and 18 at 360 s. Bounds compare the same customers under the same quiet requirement. They include the general service benefit of fleet expansion. Median endpoints are rounded outward to 0.01 s and express optimization uncertainty.

Quiet premiums and resource savings answer different operational questions. At 180 s, 28 of the 36 fleet-only groups had numerical-zero quiet premiums, compared with 21 of the 35 nominally retainable groups. The extra UAV thus increased feasible scheduling choices and shortened service, while quiet could still incur additional time within the larger fleet.

The first Shanghai group illustrates a fleet-enabled restoration (Figure 6). At 360 s, its six customers cannot all be retained with two UAVs, whereas a three-UAV schedule serves all six. The displayed two-UAV reference omits joint quiet and has a minimum longest aligned-window quiet run of 230 s. The three-UAV quiet-feasible schedule raises this value to 435 s. Both schedules use the nominal source and the same six routes; departure times redistribute activity. The fixed-requirement capacity bounds establish the restoration.

![Space–time trajectories and continuous quiet]({CITY/'china_presentation_20261001/figures/spacetime_comparison.png'})

**Figure 6. Departure timing and fleet-enabled quiet along shared routes.** Panels a and b show a two-UAV reference without joint quiet and a three-UAV schedule satisfying 360 s quiet in every 900 s window. Horizontal axes give local easting and northing; the third axis gives elapsed time. Colours identify the six orders in Figure 2, and dots mark service completion. Lines include flight, hover and return; Supplement S2, Figure S3 includes turnaround. Panel c gives the minimum across 32 receivers of the longest qualifying run in each aligned window at the 45 dBA contribution threshold. Minimum values are 230 and 435 s. The horizontal line marks the 365 s padded target. Window starts cover 0–30 min. These illustrative schedules differ in fleet size and quiet requirement; Table 5 compares optimum time at fixed requirements.

### Supporting cases distinguish capacity from customer commitments

Six Salford problems had equal optimal delivery counts with and without joint quiet, yet the reference customer sets could not be retained in full. The minimum customer losses were 1/7, 1/6, 1/6, 2/6, 1/4 and 1/4. Equal capacity can therefore coexist with an inability to fulfil the same commitments. Among 180 original Salford problems, 116 nonempty sets were fully retainable, 28 excluded full retention, 28 remained unresolved and eight were empty. The retainable sets had 36 positive, 72 numerical-zero and eight unresolved time premiums.

New Salford demand draws produced 114 retainable sets, 18 exclusions and 48 unresolved sets, with 34 positive, 74 zero and six unresolved premiums. Bristol produced 53 retainable sets, four exclusions and 15 unresolved sets, with 33 positive, 17 zero and three unresolved premiums. In the Bristol duration study, all 72 sets accommodated 60 s quiet at numerical-zero cost; a 5 s/customer allowance accommodated 62 sets at 180 s and 30 at 360 s. Supplement S1 reports the distinct demand and boundary designs and their complete outcomes.

'''
discussion='''## 5. Discussion

### Temporal scheduling complements exposure control

The fixed-route comparisons establish departure timing as a usable control over recurring quiet. When flights remain inside the horizon, changing their timing preserves summed route exposure but alters overlaps and the gaps between sound events. The 19 matched pairs demonstrate this distinction within feasible delivery schedules. A planner can therefore pursue uninterrupted low-sound intervals while retaining the same routes and cumulative-exposure budget.

This operational result connects acoustic planning with earlier work on temporal noise structure. Exposure-aware routing, spatial fairness and ambient-sensitive paths address where and how much sound occurs. A receiver-level rolling requirement adds control over its recurrence and continuity. Combining these objectives allows an operator to compare a quiet duration against a service-time allowance at specified residential locations.

### Quiet should enter both acceptance and rescheduling decisions

Environmental requirements interact with the point at which a customer commitment is made. The broader catalogue accepted more customers in 16 groups, yet fewer resulting sets could subsequently meet the longer quiet requirements. A planning process can make this tradeoff explicit before acceptance, then preserve the accepted identities during rescheduling. The Salford equal-capacity cases show why an aggregate delivery count alone cannot represent that obligation.

Scheduling flexibility has a measurable but uneven service value. Choosing eligible low-exposure routes first retained most of the sets served by joint scheduling, with subsecond median time differences among paired retainable groups. Periodic batching imposed larger time costs and more feasibility restrictions. These results support treating route fixing and batching as operational choices whose consequences depend on the intended quiet requirement and service commitments.

### Resource choice depends on the service objective

Fleet capacity and source reduction act on different constraints. An additional UAV permits more overlapping missions and departure arrangements. Lower source levels reduce each flight's contribution to peak, exposure and quiet constraints. Fleet expansion restored a customer set excluded under source reduction alone at each tested duration, while source reduction supplied additional feasible schedules elsewhere. The combined configuration had the highest demonstrated retention at 360 s, although several cases remained excluded or unresolved.

Completion time supplies a second basis for resource decisions. The extra UAV shortened service substantially within nominally retainable sets, whereas source reduction had a near-zero median time benefit in those cohorts. These outcomes can inform a later economic comparison that includes procurement, operations and the flight-performance effects of acoustic redesign. The present comparison quantifies the service consequences of each intervention.

### Relevance to residential sound environments

Recurring quiet gives residents' interest in uninterrupted low-sound intervals a concrete place in operational planning. Summed acoustic constraints account for concurrent flights that might otherwise fill an intended quiet interval. The model lets operators and planners examine which receivers to protect, which durations fit service commitments and when additional resources are needed. Choosing local thresholds and durations requires background-sound measurements and evidence on residents' preferences; the reported outcomes concern schedules and modelled sound conditions.

The Shanghai application combines actual roads, buildings and delivery timing with synthetic destinations and UAV operations. It covers three tiles, 18 task/date samples, paired depots and finite catalogues with 12 offered jobs per sample. The sound model extrapolates open-field recordings to 60 m and omits urban shielding, reflections, diffraction, atmospheric attenuation and ambient sound. Local acoustic validation, airspace and obstacle checks, payload-dependent flight models, and resident-response studies would connect the planning results to deployment and welfare outcomes. Larger-demand and perturbation studies would establish how the tradeoffs change under heavier or less predictable operations.

## 6. Conclusion

Continuous quiet can be planned alongside delivery commitments by controlling the temporal arrangement of flights. Identical customers, routes and cumulative exposure produced different quiet outcomes in 19 Shanghai groups, demonstrating a scheduling lever beyond exposure reduction. Fixed-customer optimization quantified the resulting service costs and showed how route choices, batching, admission rules and resources affect fulfilment. An extra UAV accommodated 180 s quiet for all 36 original customer sets and shortened service in 30 of the 35 nominally retainable groups. At 360 s, combined fleet and source improvements retained 24 sets, including two proved restorations; three sets remained excluded and nine unresolved. These findings support linking residential quiet requirements to order acceptance, departure scheduling and resource planning.

'''
refs='## References'+original.split('## References',1)[1].split('## Supplementary material and data',1)[0]
ending=f'''## Supplementary material and data

[Supplement S1: Salford and Bristol methods and complete results]({CITY/'writing_systematic_20261002/manuscript/LEGACY_RESULTS_SUPPLEMENT.md'}).

[Supplement S2: Shanghai scenarios, computation and integrated results]({out/'SHANGHAI_SUPPLEMENT.md'}).

[Supplement S3: Scheduling policies, temporal comparisons and acceptance rules]({out/'OPERATIONS_SUPPLEMENT.md'}).

The [source-data index]({BASE/'SOURCE_DATA_INDEX.md'}) links the complete result tables, figure data and computational records. Code, processed inputs, solver records and schedules are retained in the authors' local research archive. Third-party datasets retain their providers' licences.
'''
manuscript='\n\n'.join([title,'## Abstract\n\n'+abstract,
    '**Keywords:** urban drone delivery; continuous quiet; service commitments; noise-aware scheduling; fleet capacity; mixed-integer programming',
    '## 1. Introduction\n\n'+intro.strip(),'## 2. Related work\n\n'+related.strip(),
    '## 3. Methods\n\n'+methods.strip()+'\n\n'+policies.strip(),results.strip(),discussion.strip(),refs.strip(),ending.strip()])+'\n'
(out/'FULL_MANUSCRIPT_SHANGHAI.md').write_text(manuscript)
(BASE/'summary/main_tables.json').write_text(json.dumps(dict(table1=duration,table2=allowance,table4=resource_table(),table5=savings),indent=2)+'\n')
print('Wrote integrated manuscript:',len(manuscript.split()),'whitespace-delimited words')

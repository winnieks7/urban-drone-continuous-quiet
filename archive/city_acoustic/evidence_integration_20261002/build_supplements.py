"""Connect complete integrated tables to the Shanghai and operational supplements."""
from pathlib import Path
import csv,json,math
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;OPS=CITY/'operations_comparison_20261002'
OUT=BASE/'manuscript';OLD=CITY/'writing_systematic_20261002'
def table(headers,rows):return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])
def iv(a,b):return f'[{math.floor(a*100)/100:.2f}, {math.ceil(b*100)/100:.2f}]'
def csvout(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
summary=json.loads((BASE/'summary/summary.json').read_text());ops=json.loads((OPS/'summary/summary.json').read_text())
rows=list(csv.DictReader((BASE/'summary/all_settings.csv').open()))
allow=[]
for r in rows:
    if r['variant']!='nominal' or int(r['q'])==0:continue
    for b in [0,1,2,5,10,15,30,60,120,300]:
        if r['classification']=='cannot_preserve_all':c='full_retention_excluded'
        elif r['classification']=='unresolved':c='retention_unresolved'
        else:
            eps=.001/int(r['target']);lo=float(r['premium_mean_lower']);hi=float(r['premium_mean_upper'])
            c='within' if hi<=b+eps else 'above' if lo>b+eps else 'cost_unresolved'
        allow.append(dict(group=r['group'],q=r['q'],receivers=r['receivers'],target=r['target'],allowance_seconds_per_customer=b,classification=c))
csvout(BASE/'summary/allowance_grid.csv',allow)
s2=(OLD/'manuscript/SHANGHAI_SUPPLEMENT.md').read_text()
s2=s2.replace('## S2.3. Complete results and nominal-bound updates','## S2.3. Integrated duration and intervention results')
start=s2.index('The duration-and-coverage analysis includes all 216 settings')
end=s2.index('## S2.4.',start)
replacement=f'''The integrated [configuration table]({BASE/'summary/all_settings.csv'}) contains 576 arms across the 36 groups. These include 216 protected nominal duration/coverage settings, 216 protected intervention settings and 144 q = 0 resource references. The shared nominal settings appear once. Main Tables 1, 2, 4 and 5 use this final common evidence pool, so nominal classifications agree throughout the manuscript.

The [aggregate table]({BASE/'summary/aggregate.csv'}) records retention partitions, quiet premiums, resource savings and the 5 s/customer allowance. The [complete allowance grid]({BASE/'summary/allowance_grid.csv'}) supplies ten allowance levels for every nominal duration/coverage setting. The [paired intervention contrasts]({BASE/'summary/intervention_contrasts.csv'}) distinguish a proved restoration from an intervention schedule paired with an unresolved nominal case.

Reassembly held original customer identities, the strict catalogue and absolute nominal-source exposure anchors fixed. It collected schedules from the duration, intervention and operational-policy studies, excluding options outside that common catalogue or customers outside the original set. All schedules were rechecked under their target constraints. At eight protected receivers, quiet was checked only on those receivers; peak and cumulative exposure retained their 32-receiver definitions. Bound propagation additionally respected receiver-set inclusion. Geometry reconstruction checked 576 reported schedules and all source-input hashes remained unchanged. No new MILP call was made.

The final nominal partition at q = 180 s and 32 receivers is 35 full-retention groups, one exclusion and zero unresolved groups. At q = 360 s it is 18, eight and ten. Relative to the archived intervention analysis, group 28 gains a full-customer witness at 180 s under nominal and source-reduced configurations. Group 23 gains an exclusion at 360 s under nominal resources. The [evidence changes]({BASE/'summary/evidence_changes.csv'}) record these updates and the tightening of time bounds. They are updates to the evidence for the same models.

All previously established duration and intervention witnesses remain represented or improved. The [verification record]({BASE/'VERIFICATION.json'}) reports input hashes, schedule checks and nesting checks. The new operational-policy and acceptance comparisons appear in Supplement S3.

'''
s2=s2[:start]+replacement+s2[end:]
s2=s2.replace('main Figure 4','main Figure 6').replace('main Table 4','main Table 5')
s2=s2.replace(f'{OLD}/SOURCE_DATA_INDEX.md',f'{BASE}/SOURCE_DATA_INDEX.md')
s2=s2.replace('These records supply main Tables 1 and 2.','')
(OUT/'SHANGHAI_SUPPLEMENT.md').write_text(s2)

policies=[]
for code,name in [('joint','Joint scheduling'),('route_eligible','Eligible route first'),('batch_extended','Batch scheduling, 190 rules')]:
    cells=[]
    for q in [0,60,180,360]:
        a=ops['aggregate'][f'strict_{code}_q{q}'];cells.append(f"{a['full']} / {a['infeasible']} / {a['unresolved']}")
    policies.append([name]+cells)
contrast=[]
for q in [180,360]:
    for code,name in [('route_eligible','Eligible route first'),('batch_extended','Batch scheduling, 190 rules')]:
        a=ops['policy_contrasts'][f'{code}_q{q}']
        contrast.append([name,q,a['paired_full'],f"{a['positive']} / {a['zero']} / {a['unresolved_pairs']}",iv(a['median_per_customer_lower'],a['median_per_customer_upper'])])
caps=[];initial=[]
for code,name in [('exposure0','Exposure first, +0 s/customer'),('exposure60','Exposure first, +60 s/customer'),('route_first','Original route first'),('batch','Original batch, 40 rules')]:
    cells=[]
    for q in [0,60,180,360]:
        a=ops['aggregate'][f'strict_{code}_q{q}'];cells.append(f"{a['full']} / {a['infeasible']} / {a['unresolved']}")
    (caps if 'exposure' in code else initial).append([name]+cells)
prem=[]
for cat in ['strict','broad','newA']:
    for q in [60,180,360]:
        a=ops['quiet_premiums'][f'{cat}_q{q}']
        prem.append([cat,q,a['paired_full'],a['positive'],a['zero'],a['unresolved_pairs'],iv(a['median_per_customer_lower'],a['median_per_customer_upper'])])
s3='# Supplement S3. Scheduling policies, temporal comparisons and acceptance rules\n\n## S3.1. Model definitions and experimental allocation\n\n'
s3+='\n'.join((OPS/'METHODS_EN.md').read_text().splitlines()[2:])+'\n\n'
s3+='''## S3.2. Complete policy comparisons

Table S7 gives full retention, exclusion and unresolved groups in that order. Every cell has denominator 36. These policies share the original customer set and strict catalogue within each group. Their different route and departure restrictions define nested feasible domains.

**Table S7. Retention under the expanded operational policies.**

'''+table(['Policy','q = 0','q = 60 s','q = 180 s','q = 360 s'],policies)+'\n\n'
s3+='''Time contrasts condition on both policies being able to serve the entire original customer set. Table S8 gives the restricted-policy optimum minus the joint-scheduling optimum. Median intervals are rounded outward to 0.01 s. Positive and numerical-zero classifications use unrounded total-cost bounds and a 0.001 s tolerance.

**Table S8. Completion-time cost of route or departure restrictions.**

'''+table(['Restricted policy','q (s)','Paired groups','Positive / zero / unresolved','Median cost bound (s/customer)'],contrast)+'\n\n'
s3+='''Exposure-first models include a completion-time cap. Their exclusions therefore concern the combination of service allowance and quiet, as well as the common constraints. Table S9 keeps those models separate from the unrestricted-time comparisons.

**Table S9. Full retention under exposure objectives and service-time caps.**

'''+table(['Policy','q = 0','q = 60 s','q = 180 s','q = 360 s'],caps)+'\n\n'
s3+='''The original baseline variants are retained in Table S10. The expanded route-first policy chooses only routes represented in the common catalogue. The expanded batch library includes longer periods and additional phases, allowing quiet-producing temporal concentration beyond the initial library.

**Table S10. Original baseline variants.**

'''+table(['Policy','q = 0','q = 60 s','q = 180 s','q = 360 s'],initial)+'\n\n'
s3+=f'''## S3.3. Temporal evidence and illustrative selection

The selected q = 0 exposure schedules with a 60 s/customer allowance naturally reached 180 s continuous quiet in 24 groups and 360 s in six. The completion-time schedules reached these durations in 22 and five groups. These measurements describe the selected feasible schedules. All 36 groups appear in Figure S5a.

The [complete witness-pair table]({OPS/'summary/exposure_witness_pairs.csv'}) records equal-exposure comparisons and changes in time and quiet. Twenty pairs increased continuous quiet at equal exposure; 19 pairs in 19 distinct groups additionally crossed their required quiet target. All 19 target-crossing pairs used exactly the same route for every customer. The [route-identity check]({OPS/'summary/route_identity_crosscheck.json'}) records the group and target for each pair. This distinction explains the different counts for any quiet increase and for crossing a requirement.

Main Figure 3 uses the first qualifying case in ascending group index, allowance order 0/60 and duration order 60/180/360. It is group 01, with nine customers, allowance 60 s/customer and q = 360 s. Both routes and cumulative exposure are unchanged. Its global minimum quiet rises from 185 to 365 s, with a completion-time difference of 16.6667 s/customer between the displayed schedules. The baseline's worst receiver is 23 and its worst 900 s window starts at 0 s. In that displayed window, the quiet-constrained schedule provides 375 s; its global minimum of 365 s occurs elsewhere. Selection details and schedules appear in [the figure source record]({OPS/'figures/mechanism_selection.json'}).

![Natural quiet and catalogue effects]({OPS/'figures/exposure_and_catalogue.png'})

**Figure S5. Natural quiet and the effect of catalogue broadening.** a, Minimum continuous quiet across receivers and rolling windows for the selected full-customer q = 0 schedules under completion-time and exposure objectives. The exposure policy has a 60 s/customer completion-time allowance. All 36 groups are plotted. b, Reductions in minimum q = 0 completion time after removing the q = 360 s singleton quiet screen, holding original customers fixed. Vertical segments are optimization-bound intervals. Groups follow the frozen design order, including all zero changes.

## S3.4. Catalogue, admission and quiet-premium results

Removing the q = 360 s singleton quiet screen expanded the fixed-customer catalogue in nine groups. It reduced q = 0 minimum completion time in four groups, with 32 numerical-zero differences. Joint-scheduling retention counts were unchanged for the original customers at all four durations. The [catalogue comparison]({OPS/'summary/catalogue_effects.csv'}) gives every paired domain and time interval.

Re-solving acceptance under the common operating limits closed the capacity bounds in all 36 groups. Sixteen groups accepted more customers, and the total across group records increased from 275 to 315. Eighteen returned sets had changed identities; equal-count changes can reflect alternative optima. The separately accepted sets retained all customers in 36 groups at q = 60 s, 29 at q = 180 s and 12 at q = 360 s. The corresponding exclusion/unresolved counts were 0/0, 2/5 and 20/4. Main Table 3 includes these complete partitions. The [acceptance table]({OPS/'summary/new_acceptance.csv'}) records both sets and the closed count bounds.

**Table S11. Quiet premiums under strict and broad catalogues and newly accepted commitments.**

'''+table(['Catalogue / customers','q (s)','Full retention','Positive','Numerical zero','Unresolved cost','Median premium bound (s/customer)'],prem)+f'''

Strict and broad rows use the original customers; newA uses the separately accepted sets. Cost medians condition on full retention in that row, so rows with different customer cohorts are not paired cost comparisons. Non-retainable and unresolved cases remain in the retention tables and [complete quiet-premium data]({OPS/'summary/quiet_premiums.csv'}).

## S3.5. Reproducibility and evidence integration

The primary run contained 1,008 settings and the expanded baseline run added 288, for 1,296 settings across 36 groups. They executed 1,614 MILP calls, with 969 geometry-based witness checks across both runs. Analytic returns and shared-domain aliases are recorded separately. Raw solve outputs, input hashes, witness identities and all unresolved outcomes are retained in the [operational verification record]({OPS/'VERIFICATION.json'}) and [reproduction instructions]({OPS/'REPRODUCE.md'}).

The final nominal-resource intervals were compared with the integrated duration/resource evidence. They agree to numerical tolerance, so the operational comparisons and main intervention tables refer to the same nominal costs and classifications. The integration adds no solver calls. Source data and code are linked in the [current source-data index]({BASE/'SOURCE_DATA_INDEX.md'}).
'''
(OUT/'OPERATIONS_SUPPLEMENT.md').write_text(s3)
index=f'''# Source-data index for the integrated manuscript

The authoritative main manuscript is [FULL_MANUSCRIPT_SHANGHAI.md]({OUT/'FULL_MANUSCRIPT_SHANGHAI.md'}). All 36 Shanghai groups and all unresolved/adverse outcomes are retained. Intervals express optimization bounds.

| Manuscript element | Authoritative source |
|---|---|
| Main Tables 1, 2, 4, 5 and Figure 5 | [576 integrated arms]({BASE/'summary/all_settings.csv'}), [aggregates]({BASE/'summary/aggregate.csv'}) |
| Complete service-allowance grid | [2,160 group/requirement/allowance rows]({BASE/'summary/allowance_grid.csv'}) |
| Resource restoration claims | [72 group-duration contrasts]({BASE/'summary/intervention_contrasts.csv'}), [per-group schedules]({BASE/'groups/g00/result.json'}) |
| Changes from archived resource evidence | [432-arm evidence changes]({BASE/'summary/evidence_changes.csv'}) |
| Main Figure 3 and 19 fixed-route cases | [figure schedules]({OPS/'figures/mechanism_selection.json'}), [route identity checks]({OPS/'summary/route_identity_crosscheck.json'}), [all witness pairs]({OPS/'summary/exposure_witness_pairs.csv'}) |
| Main Figure 4 and Supplement S3 policy tables | [all 1,296 settings]({OPS/'summary/all_settings.csv'}), [policy cost pairs]({OPS/'summary/policy_comparisons.csv'}), [summary]({OPS/'summary/summary.json'}) |
| Main Table 3 | [new acceptance]({OPS/'summary/new_acceptance.csv'}), [quiet premiums]({OPS/'summary/quiet_premiums.csv'}) |
| Catalogue and exposure comparisons | [catalogues]({OPS/'summary/catalogue_effects.csv'}), [exposure tradeoffs]({OPS/'summary/exposure_tradeoffs.csv'}), [natural quiet]({OPS/'summary/natural_quiet.csv'}) |
| Main Figures 1, 2, 6; map and trajectory source tables | [existing spatial/data index]({OLD/'SOURCE_DATA_INDEX.md'}) |
| Supporting Salford/Bristol results | [Supplement S1]({OLD/'manuscript/LEGACY_RESULTS_SUPPLEMENT.md'}), [legacy source index]({OLD/'SOURCE_DATA_INDEX.md'}) |
| Geographic provenance and recordings | [provenance index]({OLD/'notes/PROVENANCE_INDEX.md'}) |
| Common-evidence integration | [integrate.py]({BASE/'integrate.py'}), [checks and input hashes]({BASE/'VERIFICATION.json'}) |
| Figure regeneration | [figures.py]({BASE/'figures.py'}) |
| Manuscript regeneration | [build_manuscript.py]({BASE/'build_manuscript.py'}), [build_supplements.py]({BASE/'build_supplements.py'}) |

The earlier duration and resource CSVs in the legacy index are historical solve-stage records. Current main tables use the integrated tables linked above. No frozen raw experiment was edited. The research archive is local; no public repository has been created.
'''
(BASE/'SOURCE_DATA_INDEX.md').write_text(index)
print('Updated S2, created S3, wrote source-data index and',len(allow),'allowance rows')

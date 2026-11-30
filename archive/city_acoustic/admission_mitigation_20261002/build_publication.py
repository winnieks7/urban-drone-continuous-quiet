"""Integrate the new fixed-commitment resource study as a distinct experimental design."""
from pathlib import Path
import json,re,math
BASE=Path(__file__).resolve().parent;CITY=BASE.parent
PREV=CITY/'evidence_integration_20261002';OUT=BASE/'manuscript'
summary=json.loads((BASE/'summary/summary.json').read_text())
assert summary['passed'] and summary['nominal_new_full']==summary['nominal_new_exclusions']==0
ag={(r['variant'],r['q']):r for r in summary['aggregates']}
source=(PREV/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
newmaterial=(OUT/'RESOURCE_RESULTS_EN.md').read_text()
methods=newmaterial.split('## Resources after broader-catalogue acceptance\n\n')[1].split('## Resource choices for newly accepted commitments')[0].strip()
results=newmaterial.split('## Resource choices for newly accepted commitments\n\n')[1]
def table(headers,rows):return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])
def iv(a,b):return f'[{math.floor(a*100)/100:.2f}, {math.ceil(b*100)/100:.2f}]'
names={'nominal':'2 UAVs / nominal','fleet3':'3 UAVs / nominal','quiet3db':'2 UAVs / −3 dB','combined':'3 UAVs / −3 dB'}
retention=results.split('**Table A.',1)[1]
retention='**Table 6.'+retention.split('The combined 360 s intervention',1)[0]
body=f'''### Resource choices after broader-catalogue acceptance

The newly accepted customer sets required different resource choices in particular operating cases. At 180 s, nominal resources retained all customers in 29 groups, compared with 32 after fleet expansion or the combined intervention (Table 6). At 360 s, nominal, fleet-only, source-only and combined configurations retained 12, 13, 13 and 15 sets, respectively. The combined intervention restored three sets whose nominal full retention was excluded. Fifteen sets still excluded full retention and six remained unresolved.

{retention.strip()}

Each row contains all 36 groups with the fixed broader-catalogue commitments, comprising 315 customer records. All resource configurations share the complete physical route–departure catalogue. These commitments and catalogue differ from the original-customer design in Tables 4 and 5. Supplement S4 gives the complete time and quiet-premium comparisons.

Figure 7 shows both q = 360 s cases with proved opposite resource outcomes. At the western depot in group 00, an extra UAV retained all six customers, while source reduction alone retained at most five. The eastern-depot group 01 showed the reverse: source reduction retained all ten customers, while an extra UAV retained at most nine. Resource choice therefore depends on the constraints attached to the particular commitment set.

Group 01 also connects the resource result to the temporal comparison in Figure 3. Broader acceptance kept its original nine customers and added customer 11. None of that customer's 16 physical options qualified at q = 360 s under nominal sound. The best modelled continuous quiet among those options was 357.5 s. A 3 dB reduction made all 16 individually eligible and enabled a joint ten-customer schedule. Increasing fleet size leaves the individual sound contributions unchanged, so it cannot remove this acoustic barrier.

![Opposite fleet and source restoration cases]({BASE/'figures/paired_resource_cases.png'})

**Figure 7. Different resource choices for fixed accepted commitments.** Cells give the closed maximum retained count divided by the accepted count for all q = 360 s cases with opposite proved fleet/source outcomes. Blue-green denotes full retention and terracotta exclusion. Within each row, customer identities and the complete physical catalogue are fixed. Group 00 uses the western depot and group 01 the eastern depot in the lower-record-volume tile on 24 July 2022. The rows contain different customer sets. In group 01, source reduction makes the newly accepted customer's flight options eligible; fleet expansion alone leaves that customer unserviceable under the quiet requirement.

Across all groups, the 360 s requirement left 42 accepted customer records without an individually eligible nominal-source option. Reducing the source lowered that count to 37, reopening options for five customer records in four groups. Only one of those groups thereby gained a fully feasible source-only schedule. At 180 s, every accepted customer already had an individually eligible option. These results distinguish individual acoustic eligibility from the additional constraints of scheduling all customers together.

Fleet expansion also shortened service within the nominally retainable new customer sets. At 180 s, all 29 paired groups had positive completion-time savings, with a median per-customer bound of [94.99, 106.67] s. At 360 s, all 12 paired groups had positive savings, bounded in median by [81.55, 83.32] s. Source-only median savings were near zero at both durations. Supplement S4 reports the full paired costs and unresolved intervals.

'''
text=source.replace('### Supporting cases distinguish capacity from customer commitments',body+'### Supporting cases distinguish capacity from customer commitments')
addition='''### Resources for the broader-catalogue commitments

The second resource comparison fixed the 315 customer records returned by broader-catalogue acceptance and used the complete physical route–departure catalogue for those customers. Target-specific peak and quiet screening retained options made eligible by source reduction. We compared the same four resource configurations at q = 0, 180 and 360 s. Absolute nominal-source exposure anchors and all non-acoustic operating conditions remained fixed. The archived nominal models had equivalent effective domains and supplied their existing bounds.

Each intervention received a 30 s capacity request when no full-customer schedule was available, followed by a 30 s equality-constrained time request after feasibility was established. Existing closed time bounds were reused. The completed study used 242 MILP calls and 673 geometry-based schedule checks. Each reported comparison uses the final common evidence for this customer set and catalogue. Supplement S4 gives allocation details, individual-flight eligibility and complete outcomes.

'''
text=text.replace('### Computational workflow',addition+'### Computational workflow')
text=text.replace('All reported duration and resource configurations were reassembled from a common pool of archived schedules and bounds, including the operational-policy results.',
    'For the original customer sets, duration and resource configurations were reassembled from a common pool of archived schedules and bounds, including the operational-policy results.')
text=text.replace('All tables use the final common evidence pool.','Tables 1, 2, 4 and 5 use the common evidence pool for the original commitments.')
text=text.replace('Each row includes all 36 groups. The allowance','Each row includes all 36 groups. The allowance')
text=text.replace('Reassembly added no optimization calls and checked 576 configuration-specific schedules.',
    'Reassembly of the original-customer study added no optimization calls and checked 576 configuration-specific schedules.')
text=text.replace('In helicopter-sound experiments, event number, individual-event level and quiet proportion were varied at fixed total sound energy; road-noise experiments also examined the regularity of breaks',
    'Helicopter-sound experiments varied event number, individual-event level and quiet proportion at fixed total sound energy. Road-noise experiments also examined the regularity of breaks')
text=text.replace('Removing the long-quiet pre-screen before acceptance increased accepted customer records from 275 to 315, while making subsequent long-quiet commitments harder to fulfil.',
    'Removing the long-quiet pre-screen before acceptance increased accepted customer records from 275 to 315. Fewer resulting customer sets could subsequently meet the longer quiet requirements.')
text=text.replace('These results establish temporal scheduling as a practical complement to acoustic exposure control and connect recurring quiet to delivery acceptance and resource decisions.',
    'Paired cases required different fleet or source measures to restore quiet-compatible service. These results connect temporal acoustic planning to delivery acceptance, scheduling and resource decisions.')
text=text.replace('Fleet expansion restored a customer set excluded under source reduction alone at each tested duration, while source reduction supplied additional feasible schedules elsewhere.',
    'The broader-acceptance study established both directions at 360 s: one set required fleet expansion among the single interventions, while another required source reduction. The latter contained an accepted customer without an individually eligible nominal-source flight. Distinguishing this acoustic barrier from shared scheduling constraints gives resource selection an operational basis.')
text=text.replace('These findings support linking residential quiet requirements to order acceptance, departure scheduling and resource planning.',
    'The broader-acceptance study also identified opposite fleet and source restorations, linking the appropriate intervention to each set of commitments. These findings support connecting residential quiet requirements to order acceptance, departure scheduling and resource planning.')
marker='The [source-data index]'
idx=text.index(marker,text.index('## Supplementary material and data'))
text=text[:idx]+f'[Supplement S4: Resources for broader-catalogue commitments]({OUT/"ADMISSION_RESOURCE_SUPPLEMENT.md"}).\n\n'+text[idx:]
text=text.replace(f'The [source-data index]({PREV/"SOURCE_DATA_INDEX.md"}) links the complete result tables, figure data and computational records.',
    f'The [original-customer source index]({PREV/"SOURCE_DATA_INDEX.md"}) and [broader-acceptance source index]({BASE/"SOURCE_DATA_INDEX.md"}) link complete result tables, figure data and computational records.')
(OUT/'FULL_MANUSCRIPT_SHANGHAI.md').write_text(text)
s4='# Supplement S4. Resources for broader-catalogue service commitments\n\n## S4.1. Design and computation\n\n'+methods+'\n\n'
s4+=f'''The experiment contained 432 arms across 36 groups: 144 q = 0 references and 288 protected settings. The customer sets were frozen after the archived acceptance counts closed. Nominal-model equivalence was checked in 108 group–duration combinations. The new intervention requests made 242 MILP calls, of which 172 returned optimal status and 70 reached their limits. All 673 returned or reported schedules passed geometry, resource and acoustic reconstruction, covering 1,306 group–source route records. Forty-eight constructed configurations were also compared against exhaustive enumeration, including options made eligible by source reduction.

Capacity upper bounds and time lower bounds transferred from weaker domains to stronger domains. Reused schedules were rechecked under the target configuration. No new nominal full-retention or exclusion classifications arose from the final evidence pool. The archived and final nominal partitions therefore agree with main Table 3.

## S4.2. Complete retention and time outcomes

Main Table 6 reports all retained, excluded and unresolved groups. Figure S6 displays these partitions, including outcomes where an intervention did not establish full retention.

![Resource retention for broader-catalogue commitments]({BASE/'figures/new_commitment_retention.png'})

**Figure S6. Resources and the fulfilment of broader-catalogue commitments.** The analysis includes all 36 groups and 315 customer records. Each row fixes customer identities and the complete physical catalogue while varying fleet size and hypothetical uniform source reduction. Quiet is required at all 32 receivers in every 900 s window. Colours separate full retention, exclusion and unresolved settings. Counts use this study's common pool of checked schedules and valid bounds.

'''
s4+='**Table S12.'+results.split('**Table B.')[1].split('The original-customer intervention study')[0]
s4+='\n**Table S13. Quiet premiums within each resource configuration.**\n\n'+table(
    ['Quiet (s)','Fleet / source','Full-retention groups','Positive','Numerical zero','Unresolved','Median premium bound (s/customer)'],[
    [q,names[v],ag[v,q]['full'],ag[v,q]['premium_positive'],ag[v,q]['premium_zero'],ag[v,q]['premium_unresolved'],iv(ag[v,q]['median_premium_lower'],ag[v,q]['median_premium_upper'])]
    for q in [180,360] for v in names])+'\n\n'
s4+='''Each quiet premium uses the same configuration's q = 0 optimum. Medians condition on the fully retainable customer sets in that row. Cohorts differ across resource configurations, while the resource-saving comparisons in Table S12 use a common nominally retainable cohort. Intervals are optimization bounds, rounded outward to 0.01 s.

## S4.3. Individual-flight eligibility and paired resource contrasts

'''
s4+=table(['Quiet (s)','Nominal blocked records','Source-reduced blocked records','Newly eligible records','Fleet full / source excluded','Source full / fleet excluded','Both single excluded / combined full'],[
    [m['q'],m['nominal_blocked'],m['source_blocked'],m['customers_unblocked'],c['fleet_full_source_excluded'],c['source_full_fleet_excluded'],c['both_single_excluded_combined_full']]
    for m,c in zip(summary['singleton_mechanism'],summary['intervention_contrasts'])])+'\n\n'
s4+=f'''![Individual-flight eligibility]({BASE/'figures/singleton_eligibility.png'})

**Figure S7. Individual acoustic eligibility among accepted customer records.** Bars count accepted records with no route–departure option passing both the singleton peak and padded-quiet tests. All 315 group-specific records are assessed under nominal and uniformly reduced sources using the same physical catalogue. Fleet size does not change these singleton tests. At 180 s, all customers have an individually eligible option. At 360 s, source reduction reopens options for five records across four groups. A qualified option alone does not establish that the entire customer set can be scheduled jointly.

The complete opposite-resource cases at q = 360 s are groups 00 and 01 in main Figure 7. Group 13 supplies the additional fleet-only restoration at q = 180 s. Group 01 retains its original nine customers and adds customer 11. All 16 physical options for that added customer are recorded in [the case data]({BASE/'summary/group01_added_customer.json'}). Nominal sound yields a best modelled continuous quiet of 357.5 s across these options, while the 3 dB reduction makes all 16 pass the required padded test. These are modelled envelope results.

## S4.4. Reproduction and scope

The [source-data index]({BASE/'SOURCE_DATA_INDEX.md'}) links all 432 arms, paired contrasts, blocked-customer identities, solver outputs and validation records. The frozen input and source hashes remained unchanged. A metadata mismatch in the historical checking wrapper was repaired using the direct geometry checker after solver outputs had been saved. This repair made no additional optimization calls; the [repair record]({BASE/'CHECK_ADAPTER_REPAIR.md'}) and original logs are retained.

The original-customer resource study used 275 customer records and a strict catalogue; this study uses 315 records and the complete physical catalogue. Within each study, all resource comparisons fix customer identities and candidate options. Cross-study differences include both acceptance and catalogue effects. Source reductions are hypothetical, and neither study measures resident response or procurement costs.
'''
(OUT/'ADMISSION_RESOURCE_SUPPLEMENT.md').write_text(s4)
print('Integrated manuscript:',len(text.split()),'words; 7 main figures / 6 main tables; S4 saved')

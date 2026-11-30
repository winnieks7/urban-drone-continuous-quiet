"""Write complete, bound-aware Chinese report and English manuscript material."""
from pathlib import Path
import json,math
BASE=Path(__file__).resolve().parent;CITY=BASE.parent
s=json.loads((BASE/'summary/summary.json').read_text());assert s['passed']
ag={(a['variant'],a['q']):a for a in s['aggregates']}
names={'nominal':'名义配置','fleet3':'增加一架','quiet3db':'声源降低3 dB','combined':'两者结合'}
enames={'nominal':'2 UAVs / nominal','fleet3':'3 UAVs / nominal','quiet3db':'2 UAVs / −3 dB','combined':'3 UAVs / −3 dB'}
def table(headers,rows):return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])
def interval(lo,hi):return '—' if lo is None else f'[{math.floor(lo*100)/100:.2f}, {math.ceil(hi*100)/100:.2f}]'
ret=[];time=[];prem=[]
for q in [180,360]:
    for v in names:
        a=ag[v,q]
        ret.append([q,names[v],a['full'],a['excluded'],a['unresolved'],a['certified_rescues'],a['nominal_unresolved_to_full'],f"{a['customers_lower']}–{a['customers_upper']}"])
        prem.append([q,names[v],a['full'],a['premium_positive'],a['premium_zero'],a['premium_unresolved'],interval(a['median_premium_lower'],a['median_premium_upper'])])
        if v!='nominal':time.append([q,names[v],a['paired_full'],a['saving_positive'],a['saving_zero'],a['saving_unresolved'],interval(a['median_saving_lower'],a['median_saving_upper'])])
comp=s['completion'];nom180=ag['nominal',180];nom360=ag['nominal',360];src180=ag['quiet3db',180];src360=ag['quiet3db',360]
comb180=ag['combined',180];comb360=ag['combined',360];fl180=ag['fleet3',180];fl360=ag['fleet3',360]
report=f'''# 新接单承诺下的安静履约与资源选择

本轮已完成全部36组上海情景，固定上一轮较宽目录接单所形成的客户集合，按组共315条客户记录。比较2/3架无人机与名义/降低3 dB声源，所有配置共享完整物理路线—出发目录，再按目标配置检查单航次资格。

共432臂，其中288个设置要求连续180或360秒安静，另144个为q=0时间参照。实际新增{comp['actual_milp_calls']}次MILP，{comp['schedule_checks']}份方案经过路线节点、资源与声学重建检查。所有结果保留在逐组数据中。

## 完整履约结果

{table(['安静要求（秒）','配置','全保留','确认不能全保留','未定','证明恢复履约','名义未定到全保留','可保留客户总记录数上下界'],ret)}

每个设置分母均为36组；客户总记录数的范围来自逐组容量界之和。恢复履约要求同组名义全保留已被排除。名义问题尚未确定而干预找到全保留方案的情形单列。

![新增承诺资源对照]({BASE/'figures/new_commitment_retention.png'})

180秒要求下，名义、增加运力、降低声源、组合配置分别有{nom180['full']}、{fl180['full']}、{src180['full']}、{comb180['full']}组全保留。360秒下分别为{nom360['full']}、{fl360['full']}、{src360['full']}、{comb360['full']}组。组合配置在360秒时证明恢复{comb360['certified_rescues']}组履约；从名义未定转为干预全保留的组数为{comb360['nominal_unresolved_to_full']}。

## 两种措施作用在哪里

{table(['安静要求（秒）','增运力全保留而降噪排除','降噪全保留而增运力排除','两者单独排除、组合全保留'],[[r['q'],r['fleet_full_source_excluded'],r['source_full_fleet_excluded'],r['both_single_excluded_combined_full']] for r in s['intervention_contrasts']])}

增加无人机改变可用并行运力，不改变一个航次的声学资格。降低声源则可能使原本不合格的航次变为合格。下表检查后者在本轮客户集合中的作用；“单航次全部解阻”仅表示每位客户至少出现一个合格选项，整体联合调度仍需另外验证。

{table(['安静要求（秒）','名义下无合格航次的客户记录','降噪后仍无合格航次','得到合格选项的客户记录','原有单航次阻断且降噪后全客户可行组','原有单航次阻断且组合后全客户可行组'],[[r['q'],r['nominal_blocked'],r['source_blocked'],r['customers_unblocked'],r['source_full_after_singleton_block'],r['combined_full_after_singleton_block']] for r in s['singleton_mechanism']])}

![单航次声学资格]({BASE/'figures/singleton_eligibility.png'})

一个贯穿前后实验的具体案例是较低记录量地块的东站点（组01）。原9位客户可通过调整出发时序满足360秒要求。宽库接单在保留这9位客户的同时新增客户11，形成10位客户的集合。新增客户的16个物理航次在名义声源下均不能满足该要求，其中最佳的模型连续安静值也只有357.5秒；降低3 dB后，16个选项全部通过单航次资格检查，整体10客户调度也可行。增加一架无人机仍只能保留9位。这个案例把接单、时间重排与声源措施连接起来。

![两种相反的资源选择]({BASE/'figures/paired_resource_cases.png'})

## 同客户完成时间

{table(['安静要求（秒）','干预','配对组数','确认正节省','数值零','未定','平均每客户节省中位数界（秒）'],time)}

只比较名义与干预均能服务全部同一客户集合的组。优化界形成的区间不是统计置信区间。零差异与未确定的时间收益均保留。

## 本配置内的安静增量

{table(['安静要求（秒）','配置','全保留组','正代价','数值零','代价未定','每客户安静增量中位数界（秒）'],prem)}

各配置的q>0与自己的q=0最优时间相比，衡量安静本身的增量。不同配置的全保留样本可能不同，不能直接将这些条件中位数当作同样本配对。

## 与现有论文的衔接

本轮回答较宽目录接单之后的资源选择，所有干预在固定315条客户记录和共同物理目录内比较。原稿275条客户记录的资源实验使用固定的严格目录。因此，两轮之间同时存在客户集合与目录差异；不能将跨轮数值差直接归因于接单数量变化。各轮内部的同客户资源比较成立。

汇总共同证据后，名义模型新增全保留分类{ s['nominal_new_full'] }个、新增排除分类{ s['nominal_new_exclusions'] }个。名义分类与上一轮一致，逐组核对记录另存于nominal_evidence_changes.csv。

本轮保持所有冻结求解记录。执行器的历史检查包装器缺少一个记录字段，已用直接检查器完成全部复核，修复新增求解次数为0；细节见[接口修正记录]({BASE/'CHECK_ADAPTER_REPAIR.md'})。

本轮已合入[英文整稿]({BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'})，完整资源结果另见[补充S4]({BASE/'manuscript/ADMISSION_RESOURCE_SUPPLEMENT.md'})。完整数据、原始求解与检查入口见[SOURCE_DATA_INDEX.md]({BASE/'SOURCE_DATA_INDEX.md'})。后续研究将评价声源和位置扰动对固定调度执行及重新优化的影响。
'''
(BASE/'RESULTS_ZH.md').write_text(report)
ret_en=table(['Quiet (s)','Fleet / source','Full retention','Excluded','Unresolved','Proved restorations','Nominal unresolved to full'],[
    [q,enames[v],ag[v,q]['full'],ag[v,q]['excluded'],ag[v,q]['unresolved'],ag[v,q]['certified_rescues'],ag[v,q]['nominal_unresolved_to_full']]
    for q in [180,360] for v in names])
methods='''## Resources after broader-catalogue acceptance

We fixed the customer sets returned by broader-catalogue acceptance in all 36 Shanghai groups, comprising 315 group-specific customer records. Each acceptance count had closed bounds. A 2 × 2 design compared two or three UAVs with nominal or uniformly reduced source levels (−3 dB). Every configuration used the same complete physical route–departure catalogue for those customers. Target-specific singleton peak and quiet screening retained options made eligible by source reduction. Speed, deadlines, flight budgets, depot and edge constraints remained fixed. Absolute exposure budgets used the nominal-source shortest-route anchors for the selected customers.

We evaluated q = 0, 180 and 360 s at all 32 receivers, with quiet recurring within every 900 s window. The nominal domains were checked for equivalence with the archived broader-catalogue models. For each intervention, a 30 s capacity request was allocated when no full-customer schedule was known. A 30 s equality-constrained time request followed once full retention was established, unless existing bounds already closed the time interval numerically. All schedules and valid bounds were pooled after the allocated requests. Full retention, exclusion and unresolved cases remained separate. Time contrasts required full retention under both configurations for the same customers.

The source change scaled flying and hovering mean-square contributions by 10^(−3/10). A customer was individually blocked if none of its options passed the target peak and padded-quiet tests. We recorded whether source reduction removed these blocks and whether a joint full-customer schedule then became feasible. This distinguishes individual-flight eligibility from the additional scheduling constraints created by multiple customers.
'''
result=f'''## Resource choices for newly accepted commitments

Resource interventions changed the ability to fulfil the customer sets formed under broader-catalogue acceptance. At 180 s, full retention was established in {nom180['full']} nominal, {fl180['full']} fleet-only, {src180['full']} source-only and {comb180['full']} combined configurations. At 360 s, the corresponding counts were {nom360['full']}, {fl360['full']}, {src360['full']} and {comb360['full']} (Table A). Each configuration contains all 36 groups and the same fixed customer identities.

**Table A. Retention of broader-catalogue commitments under resource interventions.**

{ret_en}

The combined 360 s intervention restored {comb360['certified_rescues']} sets whose nominal full retention was excluded and served {comb360['nominal_unresolved_to_full']} sets whose nominal status remained unresolved. It still excluded full retention in {comb360['excluded']} groups and left {comb360['unresolved']} unresolved. These distinctions separate demonstrated restoration from improved feasibility evidence.

'''
for q in [180,360]:
    a=next(r for r in s['singleton_mechanism'] if r['q']==q);c=next(r for r in s['intervention_contrasts'] if r['q']==q)
    result+=f'''At {q} s, nominal source levels left {a['nominal_blocked']} accepted customer records without any individually eligible option. Source reduction lowered this count to {a['source_blocked']}. Of the groups with a nominal singleton block, {a['source_full_after_singleton_block']} became fully serviceable with source reduction alone and {a['combined_full_after_singleton_block']} with the combined intervention. The paired comparison established {c['source_full_fleet_excluded']} groups with source-only full retention and fleet-only exclusion, and {c['fleet_full_source_excluded']} with the reverse outcome.

'''
result+='''Group 01 connects this resource comparison to the fixed-route temporal illustration. Broader acceptance retained its original nine customers and added customer 11. None of that customer's 16 physical options qualified at q = 360 s under nominal sound. The best modelled continuous quiet among those options was 357.5 s. A 3 dB reduction made all 16 individually eligible and enabled a joint schedule for all ten customers. The three-UAV nominal configuration retained at most nine. In group 00, the reverse resource contrast held: fleet expansion retained all six customers, while source reduction alone retained at most five. Both q = 360 s cases with a proved opposite resource contrast are shown in the accompanying case figure.

'''
result+='''Fleet expansion cannot change the acoustic eligibility of an individual flight. Source reduction can reopen options excluded by acoustic thresholds, while full-set scheduling must still satisfy shared resources and summed contributions. These results connect resource selection to the constraints attached to the accepted orders.

Completion-time savings are conditional on the nominally retainable sets. Table B reports the complete paired cohorts and bounds. These intervals describe optimum-value uncertainty; customer sets with excluded or unresolved retention remain in Table A.

**Table B. Completion-time savings for the same newly accepted customers.**

'''+table(['Quiet (s)','Intervention','Paired groups','Positive','Numerical zero','Unresolved','Median savings bound (s/customer)'],[
    [q,enames[v],ag[v,q]['paired_full'],ag[v,q]['saving_positive'],ag[v,q]['saving_zero'],ag[v,q]['saving_unresolved'],interval(ag[v,q]['median_saving_lower'],ag[v,q]['median_saving_upper'])]
    for q in [180,360] for v in ['fleet3','quiet3db','combined']])+'\n\n'
result+='''The original-customer intervention study used the stricter catalogue and a different acceptance set. The two studies therefore describe different planning designs. Their within-study resource comparisons hold customers and catalogues fixed; cross-study differences include both acceptance and catalogue effects.
'''
(BASE/'manuscript/RESOURCE_RESULTS_EN.md').write_text('# Broader acceptance and resource interventions\n\n'+methods+'\n'+result)
index=f'''# Source data: resources for newly accepted commitments

| Item | Source |
|---|---|
| All 432 arms | [all_settings.csv]({BASE/'summary/all_settings.csv'}) |
| Complete partitions and paired cost summaries | [aggregate.csv]({BASE/'summary/aggregate.csv'}) |
| Strict paired resource contrasts | [intervention_contrasts.csv]({BASE/'summary/intervention_contrasts.csv'}) |
| Individually blocked and newly eligible customers | [singleton_mechanisms.csv]({BASE/'summary/singleton_mechanisms.csv'}) |
| Added-customer temporal eligibility in group 01 | [all 16 options at both sources]({BASE/'summary/group01_added_customer.json'}) |
| Updated nominal evidence | [nominal_evidence_changes.csv]({BASE/'summary/nominal_evidence_changes.csv'}) |
| Raw solves and checked schedules | [group 00]({BASE/'runs/g00/result.json'}); all groups g00–g35 under runs/ |
| Frozen design and code/input hashes | [registration.json]({BASE/'registration.json'}) |
| Original checking-adapter failure and repair | [repair record]({BASE/'CHECK_ADAPTER_REPAIR.md'}) |
| Complete verification | [VERIFICATION.json]({BASE/'VERIFICATION.json'}) |
| Figures, vector exports and captions | [captions]({BASE/'figures/CAPTIONS.md'}) |
| Current full manuscript | [manuscript]({BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'}) |
| Supplement S4 | [complete resource outcomes]({BASE/'manuscript/ADMISSION_RESOURCE_SUPPLEMENT.md'}) |
| Reproduction instructions | [REPRODUCE.md]({BASE/'REPRODUCE.md'}) |
| Prior integrated paper | [manuscript]({CITY/'evidence_integration_20261002/manuscript/FULL_MANUSCRIPT_SHANGHAI.md'}) |

All 36 groups remain in the retention denominator. The 315 customer records identify group-specific accepted orders. They are not 315 independent households. Time comparisons use fixed customer identities within a group. Source reduction is hypothetical and the results are simulations.
'''
(BASE/'SOURCE_DATA_INDEX.md').write_text(index)
print('Wrote full Chinese report, English methods/results and source-data index')

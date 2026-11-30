"""Integrate complete execution sensitivity results without changing earlier experiments."""
from pathlib import Path
import csv,json,math,statistics
BASE=Path(__file__).resolve().parent;PREV=BASE.parent/'admission_mitigation_20261002';OUT=BASE/'manuscript'
s=json.loads((BASE/'summary/summary.json').read_text());assert s['passed'] and s['nominal_new_full']==0
ag={(a['q'],a['scenario']):a for a in s['aggregates']}
names={'source02':'+0.2 dB','source1':'+1 dB','source3':'+3 dB',**{f'position{k}':f'P{k}' for k in [1,2,3]},**{f'joint{k}':f'+1 dB + P{k}' for k in [1,2,3]}}
def table(headers,rows):return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])
def interval(a,b):return 'NA' if a is None else f'[{math.floor(a*100)/100:.2f}, {math.ceil(b*100)/100:.2f}]'
fulltable=table(['Quiet (s)','Perturbation','Full retention','Excluded','Unresolved'],[
    [a['q'],names[a['scenario']],a['full'],a['excluded'],a['unresolved']] for a in s['aggregates']])
fixedtable=table(['Quiet (s)','Perturbation','Frozen schedules','Continuous quiet','Padded quiet','Peak','Exposure','All conditions','Recovered'],[
    [a['q'],names[a['scenario']],a['fixed_count'],a['fixed_quiet_continuous'],a['fixed_quiet_padded'],a['fixed_peak'],a['fixed_exposure'],a['fixed_all'],a['restored']] for a in s['aggregates']])
timetable=table(['Quiet (s)','Perturbation','Time pairs','Median time-change bound (s/customer)','Recovered','With route changes','Departures only'],[
    [a['q'],names[a['scenario']],a['time_pairs'],interval(a['median_time_change_lower'],a['median_time_change_upper']),a['restored'],a['restored_with_route_changes'],a['restored_with_only_departure_changes']] for a in s['aggregates']])
ceilings=[float(r['source_shift_ceiling_db']) for r in csv.DictReader((BASE/'summary/source_budget_ceiling.csv').open())]
assert [sum(v<d for v in ceilings) for d in [.2,1,3]]==[0,29,36]
assert [ag[180,f'position{k}']['fixed_all'] for k in [1,2,3]]==[27,28,28]
assert [ag[180,f'position{k}']['restored'] for k in [1,2,3]]==[2,1,1]
assert [ag[360,f'position{k}']['full'] for k in [1,2,3]]==[10,12,12]
assert all(ag[q,'source1']['fixed_exposure']==0 for q in [180,360])
methods=(OUT/'METHODS_EN.md').read_text().strip()
caption='''**Figure 8. Fixed execution and recovery after acoustic perturbations.** Panels a and b use all 29 and 12 archived nominal full-customer schedules at 180 and 360 s, respectively. Every row retains its panel's customer sets and frozen schedules. Colours distinguish continued feasibility, recovery through rescheduling, exclusion of full-customer recourse and unresolved recourse. P1–P3 displace residential receivers uniformly within 10 m discs using three fixed fields. Fields are shared across dates and paired depots within each tile. Combined conditions add 1 dB to the corresponding position field. Source shifts apply uniformly to flying and hovering contributions. All-condition feasibility includes the padded quiet requirement and the original absolute exposure budget. Supplement S5 reports all 36 groups and individual constraint outcomes.'''
results=f'''### Acoustic variation separates scheduling recovery from exposure constraints

Rescheduling recovered several commitments disrupted by receiver displacement (Figure 8). At 180 s, the three position fields left 27, 28 and 28 of the 29 frozen schedules feasible. Reoptimization restored all 29 customer sets in each field. Both recoveries in P1 changed departure times while keeping each customer's route. At 360 s, reoptimization retained 10, 12 and 12 of the 12 nominally feasible sets. The two sets lost under P1 excluded full retention. Position changes therefore affected both the immediate execution plan and the availability of a replacement schedule.

Source offsets affected cumulative exposure more broadly than continuous quiet. With a 1 dB increase, 27 of 29 frozen schedules still provided 180 s continuous quiet, and eight of 12 still provided 360 s. Every frozen schedule exceeded its original absolute exposure budget. Reoptimization recovered six and three sets, respectively, and each recovery changed at least one customer's route. Departure changes alone preserve integrated exposure along fixed routes, so these cases required a spatial adjustment as well as any timing changes.

The exposure budget also explained the largest source perturbation. Summing each customer's minimum available route exposure gives a necessary lower bound before joint scheduling. The corresponding source-shift ceilings ranged from 0.21 to 2.11 dB across the 36 groups. A 3 dB increase exceeded all of these ceilings and excluded full retention in every group at both quiet durations. This exclusion followed from the fixed exposure budget, independently of the quiet requirement. At 0.2 dB, reoptimization retained 28 of the 29 nominally feasible sets at 180 s and all 12 at 360 s.

![Execution and recovery under source and receiver perturbations]({BASE/'figures/execution_recourse.png'})

{caption}

Combining a 1 dB source increase with position shifts retained four to six sets at 180 s and three at 360 s. All remaining groups were excluded under those combined conditions. The separate position tests retained unresolved cases among the groups without a nominal full-customer schedule. Supplement S5 gives all outcome partitions and paired time bounds. The comparisons quantify scheduling recovery and identify commitments that require additional acoustic headroom or a revised service plan.

'''
discussion='''### Execution requires both scheduling flexibility and acoustic headroom

Acoustic variation creates different operational responses. Receiver displacement can change the spacing of above-threshold events, and some affected commitments were recovered by moving departures along unchanged routes. A source increase scales every contribution and can consume the available exposure allowance even while continuous quiet remains adequate. The recovered source-offset cases required route changes because timing alone leaves integrated route exposure unchanged. An operator can therefore use the model to separate a scheduling adjustment from a need for quieter routes, quieter aircraft or a revised service plan.

The perturbation analysis links service commitments to the acoustic margin available when they are accepted. Tight exposure allowances can leave little room for source variation. Source characterization and an explicit margin should consequently enter acceptance and resource planning alongside the desired quiet duration. The evaluated offsets and receiver fields are sensitivity scenarios; their operational frequency requires local calibration.

'''
m=(PREV/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
m=m.replace('### Computational workflow',methods+'\n\n### Computational workflow')
m=m.replace('### Supporting cases distinguish capacity from customer commitments',results+'### Supporting cases distinguish capacity from customer commitments')
m=m.replace('### Relevance to residential sound environments',discussion+'### Relevance to residential sound environments')
m=m.replace('Larger-demand and perturbation studies would establish how the tradeoffs change under heavier or less predictable operations.',
    'Larger-demand studies and locally calibrated uncertainty models would extend these comparisons to heavier traffic and site-specific operating variation.')
m=m.replace('These results connect temporal acoustic planning to delivery acceptance, scheduling and resource decisions.',
    'Perturbation tests distinguished recoverable scheduling changes from exposure-budget barriers. These results connect temporal acoustic planning to delivery acceptance, scheduling and resource decisions.')
m=m.replace('These findings support connecting residential quiet requirements to order acceptance, departure scheduling and resource planning.',
    'Perturbation tests further separated recoverable execution changes from commitments that exceeded fixed exposure allowances. These findings support connecting residential quiet requirements to order acceptance, departure scheduling and resource planning.')
marker='The [original-customer source index]'
m=m.replace(marker,f'[Supplement S5: Acoustic variation, fixed execution and rescheduling]({OUT/"UNCERTAINTY_SUPPLEMENT.md"}).\n\n'+marker)
m=m.replace('link complete result tables, figure data and computational records.',
    f'link the earlier result tables and computational records. The [perturbation source index]({BASE/"SOURCE_DATA_INDEX.md"}) provides the execution and rescheduling results.')
(OUT/'FULL_MANUSCRIPT_SHANGHAI.md').write_text(m)

si='# Supplement S5. Acoustic variation, fixed execution and rescheduling\n\n## S5.1. Design and interpretation\n\n'+methods.split('\n\n',1)[1]+'\n\n'
si+='''Receiver displacement was generated with NumPy SeedSequence using seeds 2026100201, 2026100202 and 2026100203, paired with tile indices 0, 1 and 2. Radius was 10√U m and angle was 2πV, with independent uniform U and V. The same displaced coordinates applied to every flight and date in a field. Positions were neither clipped to tile boundaries nor snapped to buildings. The acoustic interpretation concerns receiver-coordinate sensitivity at the modelled flight height of 60 m.

Field measurements motivate assessing acoustic variation separately from nominal planning. Blass and colleagues reported across-run standard deviations of 0.39–0.81 dB for level-flight metrics and 0.76–1.73 dB for hover metrics. Their multisensor study also examined tracking and microphone-configuration effects ([Blass et al., 2025](https://dael.euracoustics.org/confs/fa2025/data/articles/000923.pdf)). Those measurements support considering variation; the uniform offsets and 10 m fields used here remain analyst-selected sensitivity levels.

The design contained 648 perturbed settings and 369 fixed-execution comparisons, with 41 additional nominal execution checks. It required 209 MILP calls: 104 returned optimal status, 20 returned infeasibility and 85 reached the time limit. Analytic bounds and existing schedules handled the other settings. Independent route reconstruction covered 4,840 group–condition route records and 782 schedule evaluations. Invalid frozen executions were retained with their constraint outcomes. No new nominal full-retention classification arose from the final schedule pool.

## S5.2. Complete customer-retention results

**Table S14. Rescheduling under every perturbation, with all 36 groups in each row.**

'''+fulltable+f'''

![All-group recourse outcomes]({BASE/'figures/all_group_recourse.png'})

**Figure S8. Rescheduling all accepted customer sets under acoustic variation.** Every row contains all 36 groups, including groups without an archived nominal full-customer schedule. Colours show full retention, exclusion and unresolved retention. Customer identities, candidate paths and departures, fleet size and absolute nominal exposure budgets remain fixed. P1–P3 and the source shifts follow main Figure 8. The optimizer knows the perturbed coefficients before selecting a schedule.

## S5.3. Fixed execution and recovery

**Table S15. Constraint outcomes for the archived full-customer schedules.**

'''+fixedtable+f'''

Columns count schedules passing each condition and overlap. Continuous quiet uses the lower bound obtained from the conservative acoustic envelope. Padded quiet is the stronger grid condition used by the optimizer. All conditions includes padded quiet, peak, exposure and operating constraints. Recovered counts require a failed frozen schedule and a different feasible schedule serving the identical customer set. These counts do not represent failure probabilities in an observed population.

![Constraint-specific execution outcomes]({BASE/'figures/constraint_sensitivity.png'})

**Figure S9. Different acoustic constraints respond differently to perturbations.** Cells show passing counts among 29 frozen schedules at 180 s and 12 at 360 s. Colour intensity is normalized by the corresponding panel denominator. The exposure column uses the unchanged absolute nominal budget. All frozen schedules satisfy the peak limit, including those whose quiet or exposure requirements fail. Continuous and padded quiet retain their distinct definitions from Table S15.

**Table S16. Paired optimum completion-time changes and the schedule changes used for recovery.**

'''+timetable+r'''

Time differences subtract the nominal optimum from the perturbed optimum for the same customers and quiet duration. Intervals combine solver bounds and are rounded outward to 0.01 s per customer. Negative values are permitted for position shifts; small intervals straddling zero can reflect numerical bound padding. NA denotes no paired full-customer set. Recovery columns classify the reported feasible schedule by whether any customer's route changed. A route change may also accompany departure changes. Departures-only recovery retains every customer's route. These columns describe the returned schedules, except where exposure invariance additionally establishes the necessity of route changes.

## S5.4. Exposure headroom

Let B_A denote the fixed exposure budget for accepted set A. Let E_j^min be customer j's minimum exposure among physically available nominal-source route–departure options. Every full-customer schedule has total exposure at least Σ_j E_j^min. A uniform source offset Δ scales that bound by 10^(Δ/10), giving the necessary condition

\[
\Delta \leq 10\log_{10}\!\left(\frac{B_A}{\sum_{j\in A} E_j^{\min}}\right).
\]

This bound omits quiet and shared scheduling constraints, so values below the ceiling still require a joint feasibility test. Across the 36 groups, ceilings ranged from 0.212 to 2.107 dB, with a median of 0.553 dB. Twenty-nine were below 1 dB and all were below 3 dB. The bound explains why the 3 dB perturbation excluded full service at both quiet durations. It also shows why a favourable quiet outcome alone cannot establish execution feasibility under the fixed exposure allowances.

## S5.5. Data and reproduction

'''+f'The [source-data index]({BASE/"SOURCE_DATA_INDEX.md"}) provides all settings, frozen-schedule outcomes, source-budget ceilings, displacement fields and solver records. The [reproduction instructions]({BASE/"REPRODUCE.md"}) describe the fixed-anchor adapter and geometry reconstruction.\n'
(OUT/'UNCERTAINTY_SUPPLEMENT.md').write_text(si)

zh=f'''# 声源和住宅接收点位置扰动：完整结果

已完成36组、九种扰动、648个重新调度设置，以及369次固定执行检查。实际运行209次MILP，782份方案重建检查通过。客户身份、无人机数量、物理候选目录和绝对暴露预算均保持固定。

## 主要发现

**位置扰动引起的部分失效可以通过重新调度消化。** 180秒要求下，三个位移场使29份原方案中的27、28、28份仍满足全部条件，重新调度后每个位移场均恢复到29组。其中P1的两次恢复仅改变出发时刻，客户路线不变。360秒要求下重新调度后分别保留10、12、12组，P1有两组确认无法全部履约。

**安静达标和总暴露达标不能相互替代。** 声源增加1 dB时，原方案仍有27/29满足180秒连续安静、8/12满足360秒连续安静，但全部超过原累计暴露预算。重新优化恢复6组和3组，所有这些恢复都改变了至少一位客户的路线。只改出发时刻不能降低同一路线集合的累计暴露。

**较强声源扰动遇到的是明确的预算约束。** +3 dB时两种安静要求下全部36组都无法完整履约。按每位客户最低可用路线暴露求和，所得纯声源增加的必要上限为0.212–2.107 dB；3 dB已超过每组的上限。这个结果发生在固定的原暴露预算下，不能解释为所有无人机系统都无法承受3 dB变化。

![固定执行与恢复]({BASE/'figures/execution_recourse.png'})

## 全部客户集合的重新调度结果

每行分母36组，包含名义配置已经排除或尚未确定的客户集合。P1–P3为10米圆盘内均匀采样的住宅接收点位移场；联合条件增加1 dB。

'''+fulltable+f'''

## 固定方案的各项声学条件

下面按原来已有全客户方案的29组（180秒）和12组（360秒）配对。连续安静指保守声学包络下界；加垫网格条件是求解器采用的充分条件。各列可重叠，不能相加。Recovered表示原方案失效后，重新调度找到满足全部条件的同客户方案。

'''+fixedtable+f'''

![各约束执行情况]({BASE/'figures/constraint_sensitivity.png'})

## 时间代价及调整方式

'''+timetable+f'''

区间是优化界，不是置信区间。它们比较同一客户集合、同一安静要求下的最优完成时间；位置变化允许正负差异。Route changes说明恢复方案中至少一位客户改变路线，Departures only说明所有路线不变，仅调整时刻。原实验的名义全履约分类没有新增变化，原主表继续保留。

## 对论文的作用

本轮把“名义条件下可以规划”进一步推进到“条件变化后怎样调整”。两类恢复具有不同作用：时间调整可恢复部分安静间隔，路线调整可降低累计暴露；暴露余量不足时，继续调整时刻不能替代更低声源或接单阶段预留余量。

九种扰动是事先固定的敏感性条件，未用上海实测数据校准。三个位置场不是独立城市样本，也不代表真实失效概率。论文正文集中呈现恢复机制，所有排除、零差异和未确定结果进入完整表格。

已更新[英文整稿]({OUT/'FULL_MANUSCRIPT_SHANGHAI.md'})和[补充S5]({OUT/'UNCERTAINTY_SUPPLEMENT.md'})。完整输入、结果和代码见[源数据入口]({BASE/'SOURCE_DATA_INDEX.md'})。下一步可检验接单时预留声学余量的收益与服务代价，再补规模扩展；本轮未运行这些实验。
'''
(BASE/'RESULTS_ZH.md').write_text(zh)
index=f'''# Source data: acoustic variation and rescheduling

|Item|Source|
|---|---|
|Current full manuscript|[manuscript]({OUT/'FULL_MANUSCRIPT_SHANGHAI.md'})|
|Supplement S5|[complete outcomes]({OUT/'UNCERTAINTY_SUPPLEMENT.md'})|
|All 648 perturbed settings|[CSV]({BASE/'summary/all_settings.csv'})|
|All 369 frozen executions and recovery changes|[CSV]({BASE/'summary/fixed_execution.csv'})|
|Complete aggregates|[CSV]({BASE/'summary/aggregate.csv'})|
|Nominal evidence comparison|[CSV]({BASE/'summary/nominal_evidence.csv'})|
|Necessary source-shift ceilings|[CSV]({BASE/'summary/source_budget_ceiling.csv'})|
|Receiver displacement fields and seeds|[fields]({BASE/'inputs/position_fields.json'})|
|Frozen design and hashes|[registration]({BASE/'registration.json'})|
|Raw group records, g00 through g35|[group 00]({BASE/'runs/g00/result.json'})|
|Geometry and complete-result checks|[verification]({BASE/'VERIFICATION.json'})|
|Figures and vector exports|[captions]({BASE/'figures/CAPTIONS.md'})|
|Reproduction instructions|[instructions]({BASE/'REPRODUCE.md'})|
|Literature context and parameter interpretation|[source note]({BASE/'LITERATURE_CONTEXT.md'})|
|Earlier resource study|[source index]({PREV/'SOURCE_DATA_INDEX.md'})|

All outcomes are retained. Frozen execution uses the archived nominal schedules, while recourse knows the perturbed coefficients before rescheduling. Absolute exposure budgets, accepted identities and physical options are fixed. The scenarios are sensitivity conditions; there is no empirical error-distribution estimate.
'''
(BASE/'SOURCE_DATA_INDEX.md').write_text(index)
print('Integrated manuscript',len(m.split()),'words; supplement S5 and complete Chinese report saved')

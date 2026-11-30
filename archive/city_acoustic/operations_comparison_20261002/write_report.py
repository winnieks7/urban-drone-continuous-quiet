"""Source-derived Chinese report and English results section."""
from pathlib import Path
import csv,json

BASE=Path(__file__).resolve().parent
ZH={'joint':'联合调度','route_eligible':'先选可用低噪路线','batch_extended':'扩展批量发车（190规则）',
    'route_first':'原先选路线版本','batch':'原批量版本（40规则）','exposure0':'暴露导向，+0秒/客户额度',
    'exposure60':'暴露导向，+60秒/客户额度'}
EN={'joint':'Joint scheduling','route_eligible':'Eligible route first','batch_extended':'Batch scheduling (190 rules)',
    'route_first':'Original route-first policy','batch':'Batch scheduling (40 rules)',
    'exposure0':'Exposure first, +0 s/customer','exposure60':'Exposure first, +60 s/customer'}


def main():
    s=json.loads((BASE/'summary/summary.json').read_text());v=json.loads((BASE/'VERIFICATION.json').read_text())
    case=json.loads((BASE/'figures/mechanism_selection.json').read_text())
    ag=s['aggregate']
    def counts(label):
        r=ag[label];return f"{r['full']} / {r['infeasible']} / {r['unresolved']}"
    def table(policies,names):
        return '\n'.join('| '+names[p]+' | '+' | '.join(counts(f'strict_{p}_q{q}') for q in [0,60,180,360])+' |' for p in policies)
    nat={r['label']:r for r in s['natural_quiet']}
    e=nat['strict_exposure60_q0'];cp=s['catalogue_q0_time'];ac=s['new_acceptance']
    pairs=list(csv.DictReader((BASE/'summary/exposure_witness_pairs.csv').open()))
    equal_groups=sorted({int(r['index']) for r in pairs if r['same_exposure']=='True'
                         and float(r['original_quiet'])<float(r['q'])<=float(r['new_quiet'])})
    route_check=json.loads((BASE/'summary/route_identity_crosscheck.json').read_text())
    assert route_check['same_routes_groups']==equal_groups and not route_check['exposure_only_groups']
    summary_add=dict(same_exposure_target_crossing_distinct_groups=len(equal_groups),groups=equal_groups)
    (BASE/'summary/mechanism_counts.json').write_text(json.dumps(summary_add,indent=2)+'\n')
    case_zh=case_en=''
    if case['found']:
        b=case['baseline'];w=case['quiet'];n=case['customers'];delta=case['mean_time_change']
        case_zh=(f"图示组{case['group']:02d}保持{n}个客户、每个客户的路线及累计暴露不变，"
            f"通过改变发车时刻，将最差连续安静从{b['metrics']['minimum_quiet_lower_seconds']:g}秒提高到"
            f"{w['metrics']['minimum_quiet_lower_seconds']:g}秒；两份具体调度的平均完成时间相差{delta:.2f}秒/客户。"
            '这是一对已验证调度的比较，时间差不是未经证明的最小代价。')
        case_en=(f"In the first qualifying same-route illustration (group {case['group']:02d}), both schedules served the same {n} customers "
            f"using the same route for every customer and the same cumulative exposure. Changing departure times increased the minimum continuous quiet "
            f"from {b['metrics']['minimum_quiet_lower_seconds']:g} to {w['metrics']['minimum_quiet_lower_seconds']:g} s. "
            f"The illustrated completion-time difference was {delta:.2f} s/customer. This comparison concerns the two checked schedules; "
            'the optimum-cost comparisons are reported separately with their bounds.')
    contrasts=[]
    for q in [0,60,180,360]:
        for p in ['route_eligible','batch_extended']:
            r=s['policy_contrasts'][f'{p}_q{q}'];lo=r['median_per_customer_lower'];hi=r['median_per_customer_upper']
            med='—' if lo is None else f'{lo:.2f}–{hi:.2f}'
            contrasts.append(f"| {ZH[p]} | {q} | {r['paired_full']} | {r['positive']} | {r['zero']} | {r['unresolved_pairs']} | {med} |")
    premiums=[]
    for q in [60,180,360]:
        for c,name in [('strict','严格库、原客户'),('broad','宽库、原客户'),('newA','宽库、重选客户')]:
            r=s['quiet_premiums'][f'{c}_q{q}'];lo=r['median_per_customer_lower'];hi=r['median_per_customer_upper']
            med='—' if lo is None else f'{lo:.2f}–{hi:.2f}'
            premiums.append(f"| {name} | {q} | {r['paired_full']} | {r['positive']} | {r['zero']} | {r['unresolved_pairs']} | {med} |")
    zh=f'''# 连续安静调度：运营策略与候选库实验

本轮完成36组上海情景的运营策略比较、候选库对照和重新接单实验：共1296个模型设置，包含等价复用设置；实际新增{v['raw_milp_calls']}次MILP调用。原客户比较固定275条参考客户记录、2架无人机及32个接收点。全部原始结果、不可行情形及未确定情形保留。

## 连续安静带来的运营认识

**客户、路线与累计暴露不变，接收点获得的连续安静仍可通过时序重组改善。** 在全部组的暴露导向配对中，{len(equal_groups)}个不同分组找到了保持每个客户路线不变、但从低于目标变为达到目标的调度对。累计暴露一致性按1e-8 Pa²s容差核对；分组数已去重。

{case_zh}

![相同路线与累计暴露下的时序重组](figures/temporal_reorganization.png)

不施加安静约束时，+60秒/客户额度的暴露导向方案均保留全部客户；其中{e['continuous_q180']}/36组自然达到180秒连续安静，{e['continuous_q360']}/36组达到360秒。因而，降低累计暴露与明确安排连续安静回答的是两个运营问题。这里报告的是选定可行见证的安静情况，不把某个目标的多重最优解全部视为相同时序。

## 同客户运营策略比较

表内依次为“全部客户可保留 / 已证不可行 / 未确定”，每格分母均为36。主要对照采用可用低噪路线版本与190规则批量版本。

| 策略 | q=0 | q=60秒 | q=180秒 | q=360秒 |
|---|---:|---:|---:|---:|
{table(['joint','route_eligible','batch_extended'],ZH)}

以下时间比较只使用两策略均能保留同一批客户的分组。差值为基线最优完成时间减去联合调度最优完成时间；集合包含关系本身不构成算法创新，实际数值说明路线和出发时刻灵活性在这些情景中有多大作用。

| 基线 | q（秒） | 可配对组 | 证实正代价 | 数值零 | 差异未定 | 中位代价界（秒/客户） |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(contrasts)}

## 暴露与服务时间额度

暴露导向模型额外受到共同完成时间额度T0+ε|A|约束。T0来自已有全客户可行方案，ε为0或60秒/客户。其不可行可能来自时间额度，不能据此把暴露目标称为较差算法。

| 时间额度版本 | q=0 | q=60秒 | q=180秒 | q=360秒 |
|---|---:|---:|---:|---:|
{table(['exposure0','exposure60'],ZH)}

每个设置的暴露最优值界见 `summary/exposure_tradeoffs.csv`；具体调度的暴露、时间和安静变化见 `summary/exposure_witness_pairs.csv`。

## 候选库与接单规则

取消q360单航次预筛选后，{s['catalogue_options_changed']}/36组的原客户可用选项增加。在不施加安静约束的参考问题中，{cp['positive']}/36组证实最小完成时间下降，{cp['zero']}/36组为数值零，{cp['unresolved_pairs']}/36组的差异未确定。

固定客户时，q360完整可行域不会因这一精确预筛选改变；参考时间却可能改变。对60、180秒，两个可行域均可能扩展，需要分别比较。证明与运营解释见 `SCREENING_AND_COMMITMENT_NOTE_ZH.md`。

| 客户与候选库 | q（秒） | 全客户配对组 | 正安静增量 | 数值零 | 增量未定 | 中位增量界（秒/客户） |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(premiums)}

宽库重新接单的容量界在{ac['closed']}/36组闭合，{ac['greater_count']}组的最大接单数增加。返回客户集在{36-ac['same_A']}组不同；客户身份变化也可能来自同一最大接单数下的其他最优解，不能全部归因于筛选。原客户记录总数为{ac['old_customer_records']}，宽库所选客户记录为{ac['new_customer_records']}。重新选择客户的时间没有与原客户时间混算。

这使接单环节成为一项实际运营选择：提前按长安静要求进行资格筛选，或先按一般运营条件接受更多订单、再承担后续安静调度的履约压力。研究因此可以同时讨论“怎样安排已接受订单”和“环境承诺应在何时进入接单决策”。

## 原版基线与完整数据

原版先选路线策略从全部原物理路线中选择，可能选到共同严格库不再提供出发选项的路线；补强版改为直接从共同可用路线中选择。批量库从40个扩展到190个规则。原版结果如下，两版均完整保留。

| 原版策略 | q=0 | q=60秒 | q=180秒 | q=360秒 |
|---|---:|---:|---:|---:|
{table(['route_first','batch'],ZH)}

## 验证与文件

{v['geometry_checks']}份见证完成原节点坐标重建和资源/声学核算；1296条设置记录通过客户身份、数值界和完整性检查。时间段表示优化上下界，未当作统计置信区间。18个日期任务样本各有两个仓位，未将36组视为独立居民样本做显著性检验。

- `METHODS_EN.md`、`RESULTS_EN.md`：英文方法与结果段。
- `summary/all_settings.csv`：全部1296个设置；其他CSV提供逐组对比与边界。
- `figures/`：PDF、SVG与PNG图，以及图注和图示案例来源。
- `registration.json`、`baseline_extension/registration.json`：主设计与追加设计的冻结记录。
- `VERIFICATION.json`：最终检查计数。
- `REPRODUCE.md`：运行与后处理入口。

本轮增加的是同客户运营比较与候选库敏感性证据，没有把求解器找到更好见证说成飞行算法获得物理性能提升。声源误差、城市传播校验与资源前沿仍属于后续实验块。当前整稿的旧资源表需要在吸收本轮新见证后统一更新，本轮英文结果段独立保存，避免混用不同证据预算。
'''
    (BASE/'RESULTS_ZH.md').write_text(zh)
    timed=[]
    for q in (180,360):
        for p in ('route_eligible','batch_extended'):
            r=s['policy_contrasts'][f'{p}_q{q}']
            if r['paired_full']:
                timed.append(f"| {EN[p]} | {q} | {r['paired_full']} | {r['positive']} / {r['zero']} / {r['unresolved_pairs']} | "
                    f"{r['median_per_customer_lower']:.2f}–{r['median_per_customer_upper']:.2f} |")
    en=f'''# Operational policies and the temporal structure of quiet

The matched comparison covered all 36 Shanghai scenario groups, retaining the original customer identities, two UAVs and 32 receivers. Table A reports full-customer feasibility for joint scheduling, a route-first policy using eligible low-exposure routes, and batch scheduling with 190 optimized periodic rules. The comparison includes q=0 and continuous-quiet requirements of 60, 180 and 360 s in every rolling 900 s window. Entries report full retention, proved infeasibility and unresolved settings, respectively.

| Policy | q=0 | q=60 s | q=180 s | q=360 s |
|---|---:|---:|---:|---:|
{table(['joint','route_eligible','batch_extended'],EN)}

Route-first and batch policies restrict different scheduling choices. Their completion-time costs were compared with joint scheduling only where both policies could serve the same full customer set. The table below reports the resulting paired cohorts and bounds on their median cost. Positive differences quantify the service value of preserving route and departure flexibility.

| Restricted policy | q (s) | Paired groups | Positive / zero / unresolved differences | Median cost bound (s/customer) |
|---|---:|---:|---:|---:|
{chr(10).join(timed)}

Exposure-oriented scheduling under a common additional allowance of 60 s/customer retained all reference customers at q=0. Its selected schedules naturally provided at least 180 s continuous quiet in {e['continuous_q180']} groups and at least 360 s in {e['continuous_q360']} groups. Explicit quiet requirements changed the temporal arrangements available under the same service and exposure budgets. Across the exposure-oriented comparisons, {len(equal_groups)} distinct groups admitted a pair of schedules with the same route for every customer and unchanged cumulative exposure (within 1e-8 Pa²s), for which the q=0 witness fell below the target and the quiet-constrained witness reached it.

{case_en}

The exposure-oriented models impose a completion-time cap of T0+ε|A| in addition to the shared operating constraints. Their full-retention counts are shown separately below; infeasibility may reflect the cap as well as the quiet requirement. T0 is the common feasible reference time. Partial-customer schedules are excluded from the completion-time comparisons.

| Exposure-oriented policy | q=0 | q=60 s | q=180 s | q=360 s |
|---|---:|---:|---:|---:|
{table(['exposure0','exposure60'],EN)}

The cumulative exposure objective and the continuous-quiet requirement therefore have complementary operational roles. Exposure controls the integrated acoustic contribution. The rolling quiet requirement determines whether that contribution can be arranged to provide an uninterrupted low-sound interval at every protected location. For a fixed collection of routes whose flights finish within the horizon, shifting departures leaves summed route exposure unchanged while changing overlap and the spacing of sound events. The observed schedule pairs show how this distinction can be used in the delivery plan.

# Candidate pre-screening and service commitments

Removing the q360 singleton pre-screen increased the option set for the original customers in {s['catalogue_options_changed']} of the 36 groups. At q=0, the broader catalogue reduced minimum completion time in {cp['positive']} groups, with {cp['zero']} numerical-zero differences and {cp['unresolved_pairs']} unresolved differences. The customer set was held fixed in these comparisons.

At q=360, singleton screening is an exact reduction because all acoustic contributions are nonnegative: a flight that violates the requirement alone cannot occur in a feasible multi-flight schedule. Thus, broader reference planning can change the measured quiet premium through the q=0 reference time even when the q360 feasible schedules are identical. At shorter quiet durations, both the reference and quiet-constrained feasible domains can expand; their paired cost intervals are reported in the complete source table.

Re-solving acceptance in the broader catalogue closed the capacity bound in {ac['closed']} groups and increased the maximum accepted count in {ac['greater_count']} groups. The returned sets comprised {ac['new_customer_records']} customer records compared with {ac['old_customer_records']} in the original reference sets. Different returned identities can also arise among alternative maximum-cardinality solutions. Accordingly, the reselected sets are evaluated as separate commitments, and their completion times are not pooled with the original-customer comparisons.

These comparisons distinguish two operating decisions: qualifying orders for a long quiet requirement before acceptance, and accepting orders under the common operating limits before introducing quiet. The timing of that environmental commitment affects both admission capacity and the subsequent ability to fulfil every accepted order. Continuous-quiet planning therefore informs the acceptance rule as well as the departure schedule.

The original route-first and 40-rule batch variants, objective bounds and complete schedule metrics are provided with the source tables.
'''
    (BASE/'RESULTS_EN.md').write_text(en)
    (BASE/'README_ZH.md').write_text('# 本轮实验入口\n\n已完成36组上海情景的同客户运营比较与候选库敏感性。主设计1008个设置，补强基线288个设置，共1296条完整记录。\n\n[中文结果与完整表](RESULTS_ZH.md) · [英文方法](METHODS_EN.md) · [英文结果](RESULTS_EN.md) · [数值验证](VERIFICATION.json) · [复现入口](REPRODUCE.md)\n\n'+case_zh+'\n\n本轮主要证据是连续安静与累计暴露之间可观测的时序差异，以及同客户条件下路线、批次与联合调度的服务代价。全部失败、零差异与未确定情形保留。当前整稿仍在上一版目录；本轮结果段独立保存，后续整合需同步更新旧资源比较的共享证据。\n')
    print('Wrote source-derived Chinese report and English results; mechanism groups',len(equal_groups))


if __name__=='__main__':main()

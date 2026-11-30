"""Descriptive report only; source numerical evidence remains separate."""
from pathlib import Path
from datetime import datetime
import csv,json,shutil

BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent
LABELS=dict(empty='空客户集',already_compliant='原方案已合格',repaired='调整后完整保留',
            cannot_preserve_all='不能完整保留',unresolved='未决')
VIEWS=dict(pre_solve='仅求解前旧证据',standalone='新单次端点/未调用者原方案',cumulative='累计证据')

def main():
    s=json.loads((BASE/'summary/summary.json').read_text())
    rows=list(csv.DictReader((BASE/'summary/paired_results.csv').open()))
    raw=list(map(json.loads,(BASE/'runs/raw_results.jsonl').read_text().splitlines()))
    cum=s['views']['cumulative'];cs=s['costs_repaired']
    text='''# I3：固定已接客户集合的连续安静修复

## 问题与结论范围

固定I1全部180个原R最优排程的客户集合A，只允许A内客户改变候选路线和出发时刻，禁止替换客户。原模型、同城路线库、资源与累计预算不变。连续安静情景为45 dBA无人机贡献阈值、任意900秒窗口内360秒连续安静；计算采用5秒保守声能格与365秒填充块。结果属于该固定模型和这些既有接单承诺；不是所有R最优排程的结论，也不是现实居民福利实证。

## 全部结果

|证据视图|空集|原方案已合格|调整后完整保留|不能完整保留|未决|
|---|---:|---:|---:|---:|---:|
'''
    for view,label in VIEWS.items():
        v=s['views'][view];text+=f"|{label}|"+'|'.join(str(v[k]) for k in LABELS)+'|\n'
    text+=f'''
180个原方案中，{s['nonempty']['problems']}个客户集非空；{s['original_violations']['problems']}个原方案不满足填充安静约束，全部各调用一次10秒名义预算C3。非空合格原方案直接保留，空集单列，不包装为配送收益。其中{s['padded_only_violations']}个填充不合格原方案的连续下界已达360秒，仍按登记的保守模型判读，不能全部称为实际连续安静失败。

累计分类中，{cum['repaired']}个原违规承诺有完整保留同一客户集的合格替代排程；{cum['cannot_preserve_all']}个由合法上界证明不能完整保留；{cum['unresolved']}个保持未决。累计固定客户容量闭合{cum['certified']}/180。1200条承诺身份中，累计见证保留{cum['retained_lower_sum']}条；各配置最少取消数量区间的描述性和为[{cum['cancellation_lower_sum']},{cum['cancellation_upper_sum']}]，不是城市每日取消量或独立样本效应。

新单次端点、求解前旧证据、累计证据分别保存。旧F见证与A取交集后有{s['old_intersections_rejected']}个候选未通过重新验证，已保留失败记录但不作为下界。新单次下界弱于既有见证的有{s['new_lower_worse_than_prior']}个，上界松于既有上界的有{s['new_upper_looser_than_prior']}个；这些原始端点均保留。累计结果不是一个solver的输出。

## 容量数量与客户身份

|I2容量分类|I3客户承诺分类|问题数|
|---|---|---:|
'''
    names=dict(positive='容量有损失',zero='容量数量相同',unresolved='容量未决')
    for r in s['I2_cross']:text+=f"|{names[r['I2']]}|{LABELS[r['I3']]}|{r['problems']}|\n"
    conflict=[r for r in rows if r['I2_classification']=='zero' and r['cumulative_classification']=='cannot_preserve_all']
    if conflict:
        first=conflict[0]
        text+=f"\n其中{len(conflict)}个I2容量数量相同的问题，固定原客户后却不能完整保留，表明无条件接单数量兼容不保证既有服务承诺兼容。按登记顺序首例为index {first['index']}，{first['environment']}/{first['seed']}/{first['regime']}/{first['condition']}，原承诺{first['target']}单，固定客户容量区间[{first['cumulative_lower']},{first['cumulative_upper']}]。只描述这个固定基线，不断言所有基线客户集合都存在损失。\n"
    else:text+='\n本批没有认证“I2容量数量相同但该固定客户集不能全保留”的案例；如有未决不能据此证明普遍可修复。\n'
    text+='''
## 同客户运营代价

仅比较完整保留同一非空A的排程。下表仅为原违规且修复成功子集；原来合格的方案保留不变，其次指标变化为零，另存于完整表。这里的完成时长是从订单释放到服务完成，并非超期违约；所有可行排程仍满足原时间窗。原R与修复见证均未全局最小化次指标，故以下不是最低必要代价，也不是算法性能优势。

|修复成功子集指标|最小|中位数|最大|负/零/正|
|---|---:|---:|---:|---|
'''
    metrics=[('mean_latency_delta','每单平均完成时长变化/秒'),('total_latency_delta','总完成时长变化/秒'),
             ('max_customer_latency_increase','单客户最大完成时长增加/秒'),('total_wait_delta','总出发等待变化/秒'),
             ('flight_seconds_delta','总飞行时间变化/秒'),('distance_m_delta','航程变化/米'),
             ('exposure_delta','保守声能变化/Pa²·s'),('route_changes','改线订单数'),('departure_changes','改时订单数')]
    for k,label in metrics:
        v=cs[k]
        if v:text+=f"|{label}|{v['min']:.6g}|{v['median']:.6g}|{v['max']:.6g}|{v['negative']}/{v['zero']}/{v['positive']}|\n"
    text+=f"\n修复成本统计覆盖{cs['problems']}个排程、{cs['customers']}条配对订单。航程按固定速度乘飞行时间换算；声能是当前保守传播模型的代理，飞行时间不是电能。客户逐单及问题级完整差值分别见customer_costs.csv与problem_costs.csv。不能从某些负差值推断修复方法优于一个已优化次目标的基线。\n"
    text+='\n## 分层结果（累计证据）\n\n|维度|取值|空集|原已合格|修复|不能全保留|未决|\n|---|---|---:|---:|---:|---:|---:|\n'
    for r in s['strata']:
        if r['view']=='cumulative' and r['dimension']!='all':
            text+=f"|{r['dimension']}|{r['value']}|"+'|'.join(str(r[k]) for k in LABELS)+'|\n'
    text+='\n## 新求解贡献\n\n|旧证据判断|累计判断|问题数|\n|---|---|---:|\n'
    for t in s['transitions']:text+=f"|{LABELS[t['before']]}|{LABELS[t['after']]}|{t['problems']}|\n"
    text+=f'''
新120次调用单独闭合{s['standalone_closed']}个固定客户容量，solver状态分布为{s['new_solver_statuses']}。原I2全部容量分类仍保持22/135/23，不用本轮限制客户后的容量值回写完整F容量。

## 可复核性与限制

{s['checks']}份排程检查通过；2160条原订单身份完整，其中1200条属于已承诺集合。保留所有新返回、raw MILP、构造、候选旧交集及累计见证的来源和检查。检查覆盖原ID、几何重构、资源约束、声能和连续安静下界，不独立重建HiGHS对偶证书。来源一致性与完整覆盖见local_evidence_check.json；正式experiment-audit未运行，通用evidence_check未解析，评议仍为same-family provisional。

六个种子和同城五个配置已见且相关，不能当独立总体样本。固定路线库和离散保守模型中的不可修复，不等于真实城市空域必然不可修复。背景声、传播反射/遮挡、起降、载荷、真实需求及居民感受未验证。最近邻2026模型全文比较仍不足，不能提出首次创新、普遍有效或投稿成功保证。

本阶段120次名义预算执行完即停止。延误/航程的次目标最优修复与灵活性消融、未见/异城扩展仍需独立登记；当前数字只支撑具体实例上的可行性和容量界判断。

## 产物

- [三视图及同客户成本图](../city_acoustic/fixed_customers/summary/fixed_customers.png)
- [逐问题三视图](../city_acoustic/fixed_customers/summary/paired_results.csv)
- [全部订单身份](../city_acoustic/fixed_customers/summary/all_offered_jobs.csv)
- [同客户逐单成本](../city_acoustic/fixed_customers/summary/customer_costs.csv)
- [问题级成本](../city_acoustic/fixed_customers/summary/problem_costs.csv)
- [登记方案](CITY_SOUND_FIXED_CUSTOMERS_PLAN.md)
- [复现说明](../city_acoustic/fixed_customers/README.md)
'''
    v=datetime.now().strftime('%Y%m%d_%H%M%S')
    p=ROOT/f'refine-logs/CITY_SOUND_FIXED_CUSTOMERS_RESULTS_{v}.md';p.write_text(text)
    shutil.copyfile(p,ROOT/'refine-logs/CITY_SOUND_FIXED_CUSTOMERS_RESULTS.md')
    (BASE/'report_version.json').write_text(json.dumps(dict(version=v,report=str(p.relative_to(ROOT))),indent=2)+'\n')
    print(str(p))

if __name__=='__main__':main()

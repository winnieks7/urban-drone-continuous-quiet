"""Evidence-bounded I4 report, retaining every selected and background problem."""
from datetime import datetime
from pathlib import Path
import csv,json,shutil
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());v=s['views']['cumulative']
    rows=list(csv.DictReader((BASE/'summary/paired_time.csv').open()))
    labels=dict(positive='已确认正时间代价',numerical_zero='数值精度内零代价',unresolved='未决')
    text=f'''# I4：保持同一客户承诺的连续安静时间成本

## 对照与结论范围

本轮固定I3已证明能完整保留的全部116个非空客户集合（52个原合格、64个原违规后修复），两边使用相同的原客户ID、q360单航次资格候选池、路线时刻和全部非安静约束。R_A无联合安静约束，F_A要求原连续安静；两边均以服务全部A时的总完成时长最小为目标。完成时长从订单释放算到服务完成，原硬时间窗保持，不表示超期违约。

这是已知可行集合上的条件性成本研究。原180问题的28个不能全保留、28个未决和8个空集完整列于background_180.csv，不因成本好坏筛选，也不纳入可行时间对照。A来自原R的一份存档最优排程，不能推及其他所有最优客户选择。

## 配对时间代价

|证据视图|正代价|数值零|未决|R时间闭合|F时间闭合|两边均闭合|
|---|---:|---:|---:|---:|---:|---:|
'''
    for name,label in [('pre_solve','旧见证/分析下界'),('standalone','各臂本次证据+固定旧后备'),('cumulative','包含关系累计证据')]:
        d=s['views'][name]
        text+=f"|{label}|{d['positive']}|{d['numerical_zero']}|{d['unresolved']}|{d['R_closed']}|{d['F_closed']}|{d['both_closed']}|\n"
    text+=f'''
累计结果为{v['positive']}个确认最低总完成时长增加、{v['numerical_zero']}个数值精度内零代价、{v['unresolved']}个未决。在{v['positive']}个正代价问题中，{s['positive_both_closed']}个两臂时间区间均闭合；其他正代价只能报告有界增加，不能给出精确最优差值。

每个问题的最优差值Δ=T_F*−T_R*满足Δ≥0；由两臂合法界计算Δ∈[max(0,L_F−U_R),U_F−L_R]。登记分类阈值为每个问题**总完成时长0.001秒**：下界超过阈值为positive，上界不超过阈值为numerical_zero，其他未决。这里的“零”不是精确代数相等，也不表示其他运营成本免费。时间下界预扣0.0001秒浮点保护量，界均来自当前模型与求解器，不是独立精确对偶证明。

116个问题各自“每单平均最优增加”的中位数处于[{v['mean_delta_lower_median']:.6g}, {v['mean_delta_upper_median']:.6g}]秒（逐问题界的中位数，不按客户数加权）。总差值区间的描述性和为[{v['delta_lower_sum']:.6g}, {v['delta_upper_sum']:.6g}]秒，不是城市日损失或独立样本效应量。完整逐问题区间见paired_time.csv。

## 求解与证据来源

每臂各执行一次10秒名义预算，共232次调用；无旧解/旧界/MIP start注入。复用原lexicographic目标−M×接收数+总完成时长，M=Lmax+1。因为已验证存在全A方案，且全部时长非负且≤Lmax，最优解必服务全部A并最小化时长。限时返回若不完整，仍原样保存，但不给全A时间提供上界；旧完整见证作为外部可行后备。

|臂|solver状态分布|完整incumbent|无完整incumbent|新完整方案劣于旧时间上界|缺失对偶界|
|---|---|---:|---:|---:|---:|
'''
    for arm in ['R','F']:
        d=s['arm_diagnostics'][arm]
        text+=f"|{arm}|{d['statuses']}|{d['full_incumbents']}|{d['no_full_incumbents']}|{d['full_new_worse_than_prior']}|{d['dual_missing']}|\n"
    text+=f'''
F的可行见证另收紧R上界{s['R_upper_tightened_by_F']}例，R下界另收紧F下界{s['F_lower_tightened_by_R']}例，均只在两臂求解结束后进行。单次与累计端点、旧后备和来源分别保存，不能把累计区间当某一solver的独立输出。常规checker的“最优”字段属于旧接收数量语义，所有本批检查均另标time_optimality_checked=false；时间闭合只由本轮区间判据给出。

## 各类首个登记实例

按原问题索引选取每种最终分类的首例，仅帮助理解，不替代全批结果。

|分类|索引|环境/种子/时序/保护条件|客户数|每单平均增加区间/秒|
|---|---:|---|---:|---|
'''
    for category,label in labels.items():
        found=next((r for r in rows if r['cumulative_delta_classification']==category),None)
        if found:
            r=found;description='/'.join(r[z] for z in ['environment','seed','regime','condition'])
            text+=f"|{label}|{r['index']}|{description}|{r['target']}|[{float(r['cumulative_delta_mean_lower']):.6g}, {float(r['cumulative_delta_mean_upper']):.6g}]|\n"
    text+='\n## 分层结果（累计证据）\n\n|维度|取值|问题数|正代价|数值零|未决|每单代价中位数下/上界（秒）|\n|---|---|---:|---:|---:|---:|---|\n'
    for r in s['strata']:
        if r['view']=='cumulative' and r['dimension']!='all':
            text+=f"|{r['dimension']}|{r['value']}|{r['problems']}|{r['positive']}|{r['numerical_zero']}|{r['unresolved']}|[{r['mean_delta_lower_median']:.6g}, {r['mean_delta_upper_median']:.6g}]|\n"
    text+='\n## 成本解释与局限\n\n'
    text+='''I3中某些修复见证相较原任意容量最优排程更快，不能据此称安静降低最低时间成本。本轮对相同客户、相同单航次资格池的两臂均优化时间，且F_A⊆R_A；真正最优时间差必非负。选中见证的时间差仍未必是最优差值，因此主要结论使用区间而不使用两个incumbent直接相减。

同客户逐单成本另保存，含各客户完成时长、等待、飞行时间、路线和时刻变化。最小总完成时长不等于最小最差客户等待、最小航程、最小声能或电能；同一时间最优解也可能有其他次指标不同的并列排程。航程按固定速度换算，声能来自保守模型；没有居民烦扰/睡眠/健康数据。

这些配置来自同一城市几何、既有路线库与已见六个种子，并非独立总体样本。45 dBA无人机贡献阈值、900秒窗口内360秒安静由5秒保守格和365秒填充表示；声学传播、背景声、反射遮挡、起降、载荷及真实需求未验证。不能推出跨城市发生率、真实福利改善、一般算法优势或首次性。

## 核验与产物

116个唯一配对、232个原始调用、696份几何/资源/指标检查、1392条原订单身份及766条同客户配对完整。汇总重新构建全部共享池和M/分析下界，逐条核对对偶换算、上下界、分类、客户身份和成本差值。浮点MILP下界仍依赖求解器；通用evidence_check未解析，当前正式experiment-audit未运行，same-family provisional。

232次登记调用后停止追加性能预算，不对未决问题临时加时。所有正、数值零、限时、较差incumbent和未决保留。

- [全部180问题背景](../city_acoustic/time_cost/summary/background_180.csv)
- [116个时间配对区间](../city_acoustic/time_cost/summary/paired_time.csv)
- [232个原始臂端点](../city_acoustic/time_cost/summary/arm_endpoints.csv)
- [同客户见证成本](../city_acoustic/time_cost/summary/customer_witness_costs.csv)
- [三视图与全部区间图](../city_acoustic/time_cost/summary/time_cost.png)
- [预登记](CITY_SOUND_TIME_COST_PLAN.md)
- [复现说明](../city_acoustic/time_cost/README.md)
'''
    version=datetime.now().strftime('%Y%m%d_%H%M%S')
    p=ROOT/f'refine-logs/CITY_SOUND_TIME_COST_RESULTS_{version}.md';p.write_text(text)
    shutil.copyfile(p,ROOT/'refine-logs/CITY_SOUND_TIME_COST_RESULTS.md')
    (BASE/'report_version.json').write_text(json.dumps(dict(version=version,report=str(p.relative_to(ROOT))),indent=2)+'\n')
    print(str(p))

if __name__=='__main__':main()

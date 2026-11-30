"""Complete tables for standalone methods and separately pooled scientific capacities."""
from pathlib import Path
from datetime import datetime,timezone
import json,csv
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent
ENV={'road_west':'原道路／西枢纽','road_east':'原道路／东枢纽','road_shortcuts_west':'增加直连／西枢纽','road_shortcuts_east':'增加直连／东枢纽','road_west_fleet4':'原道路／西枢纽／4架'}
REG={'finite_burst':'有限期集中','periodic_burst':'周期集中','periodic_flow':'周期分散'}
COND={'q0':'无安静约束','q6_r8':'6分钟／8点','q6_r32':'6分钟／32点'}
def interval(a,b):return str(a) if a==b else f'[{a}, {b}]'
def main():
    s=json.loads((BASE/'summary/summary.json').read_text());stamp=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S');ms=s['method_summary'];pair=s['paired']
    lines=['# 连续安静约束的精确预处理与可行下界实验','',f'2026-09-27，版本{stamp} UTC。[执行前登记](CITY_SOUND_PRESOLVE_PLAN.md)。全部固定输入来自coverage阶段，属于已见六种子上的探索性计算改进。','',
    '## 1. 完整两臂比较','',
    '两个方法各270个条件，共540次方法调用。plain为原模型；reduced_bound为精确单航次声学筛除、重建声能上界、确定性可行构造和容量下界割。两臂各自不能读取旧结果或对方方案。解析空容量证书不冒充HiGHS求解最优，合并科学证据另列。','',
    '| 方法 | 条件 | 问题数 | 容量认证 | HiGHS最优 | HiGHS限时 | 解析全删除 | 预处理预算用尽 | 剩余容量间隙和 |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in ms:
        lines.append('| '+' | '.join([r['algorithm'],'全部' if r['condition']=='all' else COND[r['condition']]]+[str(r[k]) for k in ['records','capacity_certified','solver_optimal','solver_timeouts','analytic_empty','preprocessing_budget_exhausted','remaining_gap_sum']])+' |')
    lines+=['','同一问题的两臂逐项比较：',f"- 可行下界提高{pair['lower_better']}项、相同{pair['lower_equal']}项、下降{pair['lower_worse']}项。",f"- 容量间隙缩小{pair['gap_smaller']}项、相同{pair['gap_equal']}项、扩大{pair['gap_larger']}项。",'这些是重复条件，独立需求种子仍为6；未附加虚假的独立样本显著性检验。','',
    '## 2. 预算与实际调用用时','',
    'plain给HiGHS10秒；增强方法从10秒扣除筛除、可行构造和送入求解前的旧valid核验，给HiGHS剩余时间。构造上限2秒，最多四个固定顺序。矩阵构建、solver返回后的核查和记录成本在双方的实际pipeline_seconds中计入，但不强行中断；因此名义预算不是精确端到端墙钟。共有的prepare、输入读取、原始路线独立重构在性能调用外，逐案例另记。两方法调用按种子/模式/条件交替，两个本地进程；没有挑条件延时重跑。','',
    '| 方法 | 条件 | 调用时间合计(s) | 中位(s) | P90(s) |','|---|---|---:|---:|---:|']
    for r in ms:lines.append(f"| {r['algorithm']} | {'全部' if r['condition']=='all' else COND[r['condition']]} | {r['pipeline_seconds_sum']:.3f} | {r['pipeline_seconds_median']:.3f} | {r['pipeline_seconds_p90']:.3f} |")
    lines+=['','上述合计不是并行队列墙钟时间；任何比值只描述本机、固定输入、该预算规则下的调用时间，不能外推为普遍复杂度或真实运营速度。构造未实施原生MIP start，下界割与外部可行回退是不同机制。','',
    '## 3. 为什么没有偷偷改变原容量问题','',
    '原声能E_k(c,t)非负。若航次k单独已超过峰值，或在任一受保护点的原始对齐滑窗中无法形成要求的连续低声能块，则任何包含k的更大集合声能只增不减，也不能恢复可行。只据这两个条件删除选项；原先的累计剂量与飞行预算、路线、需求、居民点、阈值及资源保持。缩减数据重新计算per-job/top-fleet声能上界，保留原始选项编号以便核验。','',
    '累计暴露的预算基于所有接单最短路线的总和，存在跨订单补偿，因此不因单航次超预算删除。固定贪心若拒绝一次插入，仅影响其下界，不从MILP删除选项。可行计划服务L单，足以证明原最优值≥L，下界割sum(x)≥L保留容量最优值，但不是保留全部低服务数可行解。','',
    '24组小例穷举保留1146个原可行组合，缩减前后容量相同；1200组向量滑窗与独立标量检查一致；还核验了预算互补、全删除解析认证、无incumbent回退、非求解器状态标记。fresh复核曾发现检查器shim的证书标记缺陷，已在所有真实求解之前修正并补回归。首个road_west/701的18次调用、36个独立计划核验通过，才启动其余29案例。代码复核为同家族fresh provisional，不冒充正式跨家族外部审计。','',
    '## 4. 更新后的科学容量表：统一合并所有有效证据','',
    f"下表另合并旧coverage原始/派生记录与本轮两方法的原始MILP、构造及最终计划，仅在相同环境/种子/时间模式内通过目标条件完整核验后复用方案；上界仅取目标条件的超集。共270问题中{s['pooled_capacity_certified']}容量认证、{s['pooled_unresolved']}未决；全部270合并方案独立重构，保存全部{s['offered_rows']}需求身份行。它不是增强方法单独的成绩。每行分母为六个配对种子共72单。",'',
    '| 配置 | 时间模式 | 无安静约束 | 6分钟／8点 | 6分钟／32点 |','|---|---|---:|---:|---:|']
    for env in ENV:
        for regime in REG:
            rr=[next(r for r in s['pooled_groups'] if r['environment']==env and r['regime']==regime and r['condition']==c) for c in COND]
            lines.append('| '+' | '.join([ENV[env],REG[regime]]+[interval(r['capacity_lower'],r['capacity_upper']) for r in rr])+' |')
    lines+=['','## 5. 西枢纽2→4架容量增益区间','',
    '| 时间模式 | 无安静约束 | 6分钟／8点 | 6分钟／32点 |','|---|---:|---:|---:|']
    for regime in REG:
        rr=[next(r for r in s['pooled_differences'] if r['kind']=='fleet_gain' and r['regime']==regime and r['condition']==c) for c in COND]
        lines.append('| '+' | '.join([REG[regime]]+[interval(r['lower'],r['upper']) for r in rr])+' |')
    lines+=['','完整边界效应、到达模式效应、保护范围代价与安静成本见逐种子及汇总CSV；均用下界−上界/上界−下界形成差值区间，不把未决中点当作估计。','',
    '## 6. 不变的研究边界','',
    '本轮改变的是求解过程，不是物理运营模型或声源条件，也没有证明优于外部文献的原创算法。只有同一六种已见需求；需要组件消融和未见实例验证后，才能判断各组件作用及泛化。上一轮所有限时、不利和零收益结果保留。原道路或增加直连的不同配置全部报告。','',
    '噪声严格指无人机贡献，900秒窗口内360秒连续低于模型45dBA阈值；5秒保守箱加5秒余量检验所有起点，含周期边界。32个住宅位置不是所有居民，未建模真实背景声、烦恼或健康。60m城市应用仍来自10m开阔场录音外推；无新增反射、绕射、起降、载荷或真实订单验证。道路空中走廊及新增链接并非已获许可或完整碰撞/净空验证。被拒订单替代运输的福利成本未计算。','',
    '近邻时变噪声选址/航路工作已有宽泛重叠，完整数学模型仍未取得；计算改善不自动闭合模型查新或保证投稿成功。','',
    '## 7. 证据文件','',
    '- [方法比较图](../city_acoustic/presolve/summary/method_comparison.png)、[270配对间隙图](../city_acoustic/presolve/summary/paired_gaps.png)、[合并容量图](../city_acoustic/presolve/summary/pooled_capacity.png)。',
    '- [完整方法表](../city_acoustic/presolve/summary/method_summary.csv)、[全部配对比较](../city_acoustic/presolve/summary/paired_comparison.csv)、[科学容量汇总](../city_acoustic/presolve/summary/summary.json)。',
    '- [540方法原始记录](../city_acoustic/presolve/runs/raw_results.jsonl)、[合并方案](../city_acoustic/presolve/summary/pooled_results.jsonl)、[合并核验](../city_acoustic/presolve/summary/pooled_independent_checks.json)、[全部需求](../city_acoustic/presolve/summary/all_offered_jobs.csv)。',
    '- [代码复核](CITY_SOUND_PRESOLVE_CODE_REVIEW.md)、[实现修复记录](../city_acoustic/presolve/IMPLEMENTATION_LOG.md)、[复现及证明依据](../city_acoustic/presolve/README.md)、[前一阶段完整结果](CITY_SOUND_COVERAGE_RESULTS.md)。','']
    interpretation=BASE/'INTERPRETATION.md'
    if interpretation.exists():lines[4:4]=interpretation.read_text().splitlines()+['']
    target=ROOT/f'refine-logs/CITY_SOUND_PRESOLVE_RESULTS_{stamp}.md';target.write_text('\n'.join(lines));(ROOT/'refine-logs/CITY_SOUND_PRESOLVE_RESULTS.md').write_text(target.read_text());(BASE/'report_version.json').write_text(json.dumps(dict(version=stamp,path=str(target)),indent=2)+'\n');print(target)

if __name__=='__main__':main()

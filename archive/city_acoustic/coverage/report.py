"""Render complete registered result tables; interpretation appended after reading them."""
from pathlib import Path
from datetime import datetime,timezone
import json
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent
ENV={'road_west':'原道路／西枢纽','road_east':'原道路／东枢纽','road_shortcuts_west':'增加直连／西枢纽','road_shortcuts_east':'增加直连／东枢纽','road_west_fleet4':'原道路／西枢纽／4架'}
REG={'finite_burst':'有限期集中','periodic_burst':'周期集中','periodic_flow':'周期分散'}
COND={'q0':'无安静约束','q6_r8':'6分钟／8点','q6_r32':'6分钟／32点'}
def interval(lo,hi):return str(lo) if lo==hi else f'{lo}–{hi}'
def signed(lo,hi):return str(lo) if lo==hi else f'[{lo}, {hi}]'

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());groups=s['groups'];diff=s['differences'];stamp=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    lines=['# 住宅点覆盖与持续运营压力检验','',f'2026-09-27；版本{stamp} UTC。对应执行前登记：[计划](CITY_SOUND_COVERAGE_PLAN.md)。探索性模型实验，全部结果保留。','',
    '## 1. 执行与认证','',
    f"完成{s['raw_records']}个预定容量MILP，30个环境×需求案例；只有{s['independent_demand_seeds']}个独立需求种子，每种子12单。原始{s['raw_optimal']}个status=0、{s['raw_timeouts']}个限时。统一10秒求解上限，两个本地CPU进程；未按结果延时重跑或筛选种子。",'',
    f"相同环境／种子／时间模式内，{s['witness_improvements']}个保存方案改善下界，{s['upper_bound_tightenings']}个有效超集上界收紧；最终{s['capacity_certified']}个容量认证、{s['unresolved']}个未决。270原始和270汇总方案都通过独立轨迹／资源／声能重构；保存全部{s['offered_job_rows']}个需求身份行。原始solve()调用合计{s['seconds']:.2f}秒（含MILP构建、求解及内部可行性检查，不含输入prepare与独立重构），非墙钟时间或算法速度优势。",'',
    '24组独立显式重复时间线穷举、几何跨界测试、旧9组词典序及45组容量／资源回归通过；代码复核另外核验真实实例135个跨周期选项。first-real西枢纽种子701的9组先完成独立检查，5最优／4限时，之后才运行余下261组。复核为fresh same-family provisional，不称正式跨家族外部审计。','',
    '## 2. 对照定义','',
    '三个条件共享全部32点的峰值与累计声能预算、同一候选航路；安静保护才在原8点／全部32点间改变。q0只求一次。新增24点按住宅位置的最远点遍历选择，不根据航路或结果挑选。每目的地至多5条固定路线，来自最短路与8／32点各两组噪声权重；cfg.route_weights字段继承旧权重值，实际路线族以build_inputs.py和本登记为准。与上一轮路线库及累计声能定义有变化，跨轮数字不可解释为单因素效应。','',
    '有限期集中：1800秒内前270秒释放。周期集中：相同订单每1800秒重复，检查跨界窗口。周期分散：相同12目的地，每150秒时间层一个释放并重复。期限均为释放后600秒。周期模型允许跨期航次、返航及周转，在稳态重复时间线上计算所有资源和多机声能；它不是随机在线调度，也不假定初始机队空闲。','',
    '## 3. 完整容量表','',
    '每行分母均为六种子合计72个订单。区间为可行下界至有效上界；0–U不表示真实容量为零。数字是给定候选与保守声学模型的容量，不是物理城市精确最优。','',
    '| 空间与机队 | 时间模式 | 无安静约束 | 6分钟／8点 | 6分钟／32点 |','|---|---|---:|---:|---:|']
    for env in ENV:
        for regime in REG:
            rr=[next(r for r in groups if r['environment']==env and r['regime']==regime and r['condition']==c) for c in COND]
            lines.append('| '+ ' | '.join([ENV[env],REG[regime]]+[interval(r['capacity_lower'],r['capacity_upper']) for r in rr])+' |')
    lines+=['','## 4. 边界、到达模式与保护范围','',
    '下面三个差值分别为：有限集中−周期集中（正值代表有限边界乐观）；周期分散−周期集中（正值代表改变到达时序提高容量）；8点安静容量−32点安静容量（保护扩展代价）。它们都是配对六种子差值的区间。前两个差值不借用跨模式的求解界。','',
    '| 配置 | 安静条件 | 有限集中−周期集中 | 周期分散−周期集中 |','|---|---|---:|---:|']
    for env in ENV:
        for condition in COND:
            rr=[next(r for r in diff if r['environment']==env and r['condition']==condition and r['kind']==kind) for kind in ['finite_minus_periodic_burst','flow_minus_burst']]
            lines.append('| '+' | '.join([ENV[env],COND[condition]]+[signed(r['lower'],r['upper']) for r in rr])+' |')
    lines+=['','| 配置 | 时间模式 | 8→32点安静容量代价 |','|---|---|---:|']
    for env in ENV:
        for regime in REG:
            r=next(r for r in diff if r['environment']==env and r['regime']==regime and r['kind']=='coverage_cost')
            lines.append(f"| {ENV[env]} | {REG[regime]} | {signed(r['lower'],r['upper'])} |")
    lines+=['','## 5. 西枢纽原道路增配2架的容量收益','',
    '| 时间模式 | 无安静约束 | 6分钟／8点 | 6分钟／32点 |','|---|---:|---:|---:|']
    for regime in REG:
        rr=[next(r for r in diff if r['kind']=='fleet_gain' and r['regime']==regime and r['condition']==c) for c in COND]
        lines.append('| '+' | '.join([REG[regime]]+[signed(r['lower'],r['upper']) for r in rr])+' |')
    lines+=['','## 6. 模型与解释边界','',
    '连续安静指无人机贡献的模型A计权声级≤45dBA，要求每个900秒窗口中有360秒连续低声能。5秒箱内解析上界加5秒余量覆盖任意起点；周期检查含跨界窗口。所有32点共同峰值60dBA和累计声能预算仍是情景设定，不是社区健康阈值。32个住宅代表点不是人口覆盖，也不等于所有居民获得保护。','',
    '真实输入仅Salford OSM几何及Edzell开阔场声源录音；声源10m数据外推到60m，仍缺城市反射／绕射／背景声、起降、载荷和居民烦恼／健康验证。新增链接只做水平建筑缓冲相交筛除；道路空中走廊、净空、空域权限及完整碰撞未验证。三种时间模式是确定性情景，只有六个独立需求样本。','',
    '本轮仅估计Joint可行域容量，没有新增对强策略的算法优势证据。上一轮对固定最低噪声路线的48个核心安静增量比较仍是0确定正向、45非正、3未决，不以本轮替代或隐藏该阴性结果。保护范围增加后容量下降是约束嵌套的预期，不能单独包装成创新。被拒订单保留在分母中，但未建模它们改由其他运输方式完成后的成本、噪声与延迟，因此不是全运输系统的居民福利比较。','',
    '最近邻已有时变区域噪声下选址、航路、高度和起飞时间联合优化，并讨论机队与设施配置。[Li等期刊预览](https://www.sciencedirect.com/science/article/pii/S1366554526004515)。本次另定位到两作者2025版[SSRN预印本记录](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5528646)，但直接全文请求403，且不能认定其与四作者期刊版相同。完整数学模型差异仍待闭合；不能由摘要没写就断言其没有连续安静约束。本次不是全面查新。','',
    '## 7. 文件','',
    '- [全部容量图](../city_acoustic/coverage/summary/coverage_capacity.png)；[32点分布图](../city_acoustic/coverage/summary/receiver_coverage.png)。',
    '- [结构化汇总](../city_acoustic/coverage/summary/summary.json)、[逐种子差值](../city_acoustic/coverage/summary/differences_by_seed.csv)、[全部需求](../city_acoustic/coverage/summary/all_offered_jobs.csv)。',
    '- [270原始结果](../city_acoustic/coverage/runs/raw_results.jsonl)、[270汇总结果](../city_acoustic/coverage/summary/results.jsonl)、[独立核查](../city_acoustic/coverage/summary/independent_checks.json)。',
    '- [复现与定义](../city_acoustic/coverage/README.md)、[代码复核](CITY_SOUND_COVERAGE_CODE_REVIEW.md)、[实现及修复记录](../city_acoustic/coverage/IMPLEMENTATION_LOG.md)。','']
    interpretation=BASE/'INTERPRETATION.md'
    if interpretation.exists():lines[4:4]=interpretation.read_text().splitlines()+['']
    path=ROOT/f'refine-logs/CITY_SOUND_COVERAGE_RESULTS_{stamp}.md';path.write_text('\n'.join(lines));(ROOT/'refine-logs/CITY_SOUND_COVERAGE_RESULTS.md').write_text(path.read_text())
    (BASE/'report_version.json').write_text(json.dumps(dict(version=stamp,path=str(path)),indent=2)+'\n');print(path)

if __name__=='__main__':main()

"""Generate descriptive figures and Chinese evidence report from complete raw summaries."""
from pathlib import Path
from datetime import datetime, timezone
import json, csv, shutil
BASE=Path(__file__).resolve().parent; ROOT=BASE.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text()); stats=s['method_summary']; cs=s['contrast_summary']
    names=['C0_plain','C1_screen','C2_no_cut','C3_full']; labels=['C0: baseline','C1: screening','C2: + construction','C3: + cutoff']
    conditions=['q0','q6_r8','q6_r32']; clabels=['No quiet constraint','8 protected receivers','32 protected receivers']
    index={(r['algorithm'],r['condition']):r for r in stats}; colors=['#556477','#008888','#DD9B26','#AB4869']
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,axes=plt.subplots(1,2,figsize=(11,4.2));x=np.arange(3);width=.19
    for i,(arm,label,color) in enumerate(zip(names,labels,colors)):
        axes[0].bar(x+(i-1.5)*width,[index[arm,c]['capacity_certified'] for c in conditions],width,label=label,color=color)
        axes[1].bar(x+(i-1.5)*width,[index[arm,c]['gap_sum'] for c in conditions],width,label=label,color=color)
    axes[0].set_ylabel('Certified capacities (out of 90)');axes[0].set_ylim(0,100)
    axes[1].set_ylabel('Sum of capacity interval widths')
    for ax in axes:ax.set_xticks(x,clabels,rotation=12);ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    fig.legend(labels,loc='upper center',ncol=4,frameon=False);fig.tight_layout(rect=[0,0,1,.9])
    figdir=BASE/'figures';figdir.mkdir(exist_ok=True)
    for ext in ['png','pdf']:fig.savefig(figdir/f'four_arm_comparison.{ext}',dpi=220,bbox_inches='tight')
    plt.close(fig)
    def table(header,rr):return '\n'.join(['|'+'|'.join(header)+'|','|'+'|'.join(['---']*len(header))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rr])
    rows=[[r['algorithm'],r['capacity_certified'],r['solver_optimal'],r['timeouts'],r['capacity_lower_sum'],r['capacity_upper_sum'],r['gap_sum'],f"{r['pipeline_seconds_sum']:.1f}"] for r in stats if r['condition']=='all']
    contrasts=[[r['contrast'],f"{r['lower_better']}/{r['lower_equal']}/{r['lower_worse']}",f"{r['gap_smaller']}/{r['gap_equal']}/{r['gap_larger']}",f"{r['certificates_gained']}/{r['certificates_lost']}",r['slower']] for r in cs if r['condition']=='all']
    condition_rows=[[r['condition'],r['algorithm'],r['capacity_certified'],r['gap_sum'],f"{r['pipeline_seconds_sum']:.1f}"] for r in stats if r['condition']!='all']
    cfrows=[[r['dataset'],r['condition'],r['fallback_helped'],r['fallback_gain_sum'],r['active_upper_helped'],r['active_upper_gain_sum'],r['greedy_certified'],r['best_over_policy0_cases']] for r in s['counterfactual_summary']]
    a,b=index[names[0],'all'],index[names[3],'all']
    version=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    text=f'''# 连续安静约束：四臂组件消融结果

生成时间（UTC）：{version}。执行前范围见[CITY_SOUND_ABLATION_EXECUTION_PLAN.md](CITY_SOUND_ABLATION_EXECUTION_PLAN.md)。全部1080次方法调用完成；同一270问题，四臂各270次，30环境—种子案例，六个已见需求种子。没有追加种子、延长时限或选择性重跑。

## 主要数据

原模型C0认证{a['capacity_certified']}/270，完整方法C3认证{b['capacity_certified']}/270；容量区间宽度总和{a['gap_sum']}→{b['gap_sum']}。这属于固定已见基准上的计算证据，组件判断应同时看中间两臂和退化记录。容量下界表示已验证可行服务数，上界来自合法MILP界或安全筛除后的作业数；相等才认证容量最优。

{table(['方法','容量认证','求解器status=0','限时status=1','下界总和','上界总和','间隙总和','pipeline秒总和'],rows)}

总和跨不同需求/约束问题，只用于描述求解表现，不表示同一天的配送能力。`capacity_certified`可能因合法整数界与可行解相等而在限时状态下成立；它与求解器status=0单列。

## 组件与同期配对

- C0：原模型，求解器自身presolve开启。
- C1：安全单航次声学筛除、必要索引重映射、重建声能包络、active_jobs上界。它是一个组件包，本轮不能把这四项各自单独归因。
- C2：C1加四个固定顺序的可行方案构造及外部回退；不把构造方案作为MIP start，也没有容量下界约束。
- C3：C2再加入“服务数至少为已验证构造服务数”的约束。它不改变已知最优容量，但会改变求解轨迹。

{table(['同期对比','下界改善/相等/退化','间隙缩小/相等/扩大','认证新增/失去','后者更慢的例数'],contrasts)}

四个比较均为预登记比较。C1→C2同时改变构造开销与回退能力；C2→C3评估此配置下容量下界约束的净影响。不能从单个比较推断普遍相加或协同机制。完整差值见[paired_comparison.csv](../city_acoustic/ablation/summary/paired_comparison.csv)；全部质量退化见[quality_regressions.csv](../city_acoustic/ablation/summary/quality_regressions.csv)。计时退化包含在完整配对表，不只列有利结果。

## 按安静保护条件

{table(['条件','方法','认证/90','间隙总和','pipeline秒总和'],condition_rows)}

![Four-arm comparison](../city_acoustic/ablation/figures/four_arm_comparison.png)

q0仍对32接收位置执行峰值/总声能约束；q6_r8和q6_r32分别增加8/32位置的连续安静要求。因此q0不是无噪声约束问题。

## 已保存记录的零求解分解

{table(['来源','条件','回退帮助例数','回退下界增量','作业数上界帮助例数','上界收紧量','仅构造+作业数界认证数','四策略优于首策略例数'],cfrows)}

这里把历史完整270记录与本轮C3的270记录分开。去外部回退使用各自保存的原始MILP返回计划；去active_jobs收紧使用保存的原始MILP容量上界；greedy-only使用已保存且独立核验的构造计划及安全作业数上界。这些只是固定记录的描述性分解，不是重新运行缺少组件的算法，也不能给出重求解后的耗时。各policy只保存服务数，不能冒充四份独立审计的完整方案。详见[counterfactual_records.csv](../city_acoustic/ablation/summary/counterfactual_records.csv)。

## 正确性、预算与可复核范围

- 小例24×4容量比较通过；1146个穷举可行组合在筛除后保留；另有预算互补、原生线程、实际开关路径及无incumbent回退检查。
- 本批{len(s['order_counts'])}方法，共{s['checks']}份方案独立几何重构检查通过：{s['checks_by_target']}。checker检查可行性与指标，不独立证明MILP对偶界。
- 全部{s['offered_rows']}条接单/拒单身份已保存，不用仅接单数据替代需求分母。设计与顺序、输入和代码散列及源快照均保存。
- 两个本地worker，每个原生HiGHS明确threads=1、presolve=on；使用实际SciPy对象的配置读取作小例见证。原模型也启用HiGHS自带预处理，没有故意削弱基线。
- 名义10秒求解预算；C1–C3扣除各自前处理/构造/求解前验证。矩阵组装和终检计入pipeline但非硬中断；共享prepare和独立核验另记。表中耗时是不同方法调用的墙钟耗时总和，不是整个队列用时或实测CPU时间。
- 历史批次原生线程为auto，本轮为1；历史成绩只用于单独记录分解，不作为本轮组件计时端点。Williams顺序固定轮换，每臂每位置67或68次。
- 六个种子在多环境与多条件复用，不能声称270独立样本或据此计算独立实例显著性。六组描述性统计见[by_seed.csv](../city_acoustic/ablation/summary/by_seed.csv)。

## 研究边界与下一步

本轮没有合并其他方法/旧结果以改善任一臂成绩，也没有新增池化科学容量表。模型仍是固定候选路线、确定性需求和有限/周期资源约束下的调度问题。声学参数来自开放场地录音的简化外推，缺少城市反射/遮挡、背景噪声和居民响应；连续安静是运营设计指标，不能据此宣称健康或福祉改善。

组件属于已有优化思想的应用组合；本实验不证明组件原创性、一般性能支配或论文录用。最近邻文献完整模型核查与城市声学有效性仍有缺口。下一步范围已在既有消融计划登记：冻结方法后执行未见801–806，不依据本轮成绩选择性扩大实验。本轮未执行该后续阶段。

结论应以完成后的[CITY_SOUND_ABLATION_CLAIMS.md](CITY_SOUND_ABLATION_CLAIMS.md)为准。复现入口：[README](../city_acoustic/ablation/README.md)。
'''
    path=ROOT/f'refine-logs/CITY_SOUND_ABLATION_RESULTS_{version}.md';path.write_text(text);shutil.copyfile(path,ROOT/'refine-logs/CITY_SOUND_ABLATION_RESULTS.md')
    (BASE/'report_version.json').write_text(json.dumps(dict(version=version),indent=2)+'\n')
    print(path)

if __name__=='__main__':main()

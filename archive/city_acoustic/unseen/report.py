"""Descriptive report for the complete prespecified unseen-demand test."""
from pathlib import Path
from datetime import datetime, timezone
import json, csv, shutil
BASE=Path(__file__).resolve().parent; ROOT=BASE.parent.parent

def table(headers,rows):
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])

def main():
    s=json.loads((BASE/'summary/summary.json').read_text()); assert s['records']==540
    ix={(r['algorithm'],r['condition']):r for r in s['method_summary']}
    names=['C0_plain','C3_full']; conditions=['q0','q6_r8','q6_r32']
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,axs=plt.subplots(1,2,figsize=(10.5,4.1)); x=np.arange(3)
    for i,(a,color,label) in enumerate(zip(names,['#556477','#008888'],['Original MILP','Screening + construction + cutoff'])):
        for ax,key in zip(axs,['capacity_certified','gap_sum']):ax.bar(x+(i-.5)*.36,[ix[a,c][key] for c in conditions],.36,color=color,label=label)
    axs[0].set_ylabel('Certified capacities (out of 90)');axs[0].set_ylim(0,100)
    axs[1].set_ylabel('Sum of capacity interval widths')
    for ax in axs:
        ax.set_xticks(x,['No quiet constraint','8 protected receivers','32 protected receivers'],rotation=10)
        ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    axs[0].legend(loc='upper center',bbox_to_anchor=(1.15,1.22),ncol=2,frameon=False)
    fig.tight_layout(rect=[0,0,1,.93]);(BASE/'figures').mkdir(exist_ok=True)
    for ext in ['png','pdf']:fig.savefig(BASE/f'figures/unseen_comparison.{ext}',dpi=220,bbox_inches='tight')
    plt.close(fig)
    a,b=[ix[n,'all'] for n in names];p=s['contrast_summary'][0]
    rows=[[r['algorithm'],r['capacity_certified'],r['solver_optimal'],r['timeouts'],r['capacity_lower_sum'],r['capacity_upper_sum'],r['gap_sum'],f"{r['pipeline_seconds_sum']:.1f}"] for r in s['method_summary'] if r['condition']=='all']
    strata=[[r['dimension'],r['value'],r['problems'],r['certificate_change'],r['gap_change'],r['label']] for r in s['replication_strata']]
    cond=[[r['condition'],r['algorithm'],r['capacity_certified'],r['gap_sum'],f"{r['pipeline_seconds_sum']:.1f}"] for r in s['method_summary'] if r['condition']!='all']
    seedrows=[[r['seed'],r['algorithm'],r['certified'],r['gap_sum'],f"{r['pipeline_seconds_sum']:.1f}"] for r in s['by_seed']]
    regressions=[]
    if (BASE/'summary/quality_regressions.csv').exists():regressions=list(csv.DictReader((BASE/'summary/quality_regressions.csv').open()))
    regrows=[[r['environment'],r['seed'],r['regime'],r['condition'],f"[{r['a_lower']},{r['a_upper']}]",f"[{r['b_lower']},{r['b_upper']}]",r['gap_change']] for r in regressions]
    classification={'consistent_same_city':'分层方向一致的同城复现','partial_replication':'部分复现','joint_advantage_not_fully_replicated':'预期的联合优势未完全复现'}[s['replication_classification']]
    version=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    text=f'''# 连续安静约束：同城未见需求验证

UTC版本：{version}。按[预登记计划](CITY_SOUND_UNSEEN_PLAN.md)完成540次调用：270问题×原模型C0和完整方法C3，五环境、六个新需求种子801–806、三需求模式、三安静条件。没有择优选用C2，也没有调参、延时重试、选择性重跑或合并历史方案。种子801–806自本轮起已使用。

## 结果与预登记判定

**{classification}。** 容量认证数{a['capacity_certified']}→{b['capacity_certified']}（每种方法270问题）；容量区间宽度总和{a['gap_sum']}→{b['gap_sum']}，变化{100*(b['gap_sum']-a['gap_sum'])/a['gap_sum']:.1f}%。方法改善的是限时求解所得的可行服务数及最优容量界，不是改变同一模型的最优容量。

{table(['方法','认证/270','solver=0','限时solver=1','下界总和','上界总和','间隙总和','pipeline秒总和'],rows)}

容量下界是已核验可行服务数，上界来自MILP合法界或安全筛除后作业数，相等才认证容量。认证与求解器status=0不同。跨问题求和只是描述求解表现，不代表同一天的总配送能力。C0自身HiGHS预处理开启；C3沿用安全单航次筛除、重建、可行构造与回退、目标下界约束。

配对下界改善/相等/退化：{p['lower_better']}/{p['lower_equal']}/{p['lower_worse']}；间隙缩小/相等/扩大：{p['gap_smaller']}/{p['gap_equal']}/{p['gap_larger']}；认证新增/失去：{p['certificates_gained']}/{p['certificates_lost']}；C3更快/更慢：{p['faster']}/{p['slower']}。pipeline总和变化{100*(b['pipeline_seconds_sum']/a['pipeline_seconds_sum']-1):.1f}%，不能概括为每例都更快或严格10秒端到端性能。

## 按条件与需求种子

{table(['条件','方法','认证/90','间隙总和','pipeline秒总和'],cond)}

![Unseen demand comparison](../city_acoustic/unseen/figures/unseen_comparison.png)

q0仍保留32个位置的峰值和累计声能约束；另外两条件分别对8/32位置增加每900秒滚动窗口至少360秒连续安静要求。有限时域与周期稳态需求分开求解。

{table(['种子','方法','认证/45','间隙总和','pipeline秒总和'],seedrows)}

下表使用执行前冻结的标准：总体认证严格增加且间隙严格下降为总体改善；任何种子组或条件组出现认证下降或间隙上升则只能称部分复现。单项改善另一项持平与双项改善分列。

{table(['分层','值','问题数','认证变化','间隙变化','判定'],strata)}

这是同一城市的六组新需求，重复使用相同城市、声源、接收点及候选路线生成规则；不能称270个独立样本、跨城市泛化或给出独立实例显著性检验。新68个唯一目的地与旧72个中有8个自然重合，生成时未人为排除。

## 所有质量退化或混合记录

共{s['quality_regression_rows']}个配对至少出现下界下降、上界上升或间隙扩大之一；包括服务数提高但上界更松的混合结果。全部保留如下，时间上的退化也完整保存在配对CSV中。

{table(['环境','种子','需求','条件','C0区间','C3区间','间隙变化'],regrows) if regrows else '本批无上述质量退化记录。'}

[完整配对表](../city_acoustic/unseen/summary/paired_comparison.csv)、[全部接拒需求](../city_acoustic/unseen/summary/all_offered_jobs.csv)、[汇总JSON](../city_acoustic/unseen/summary/summary.json)。

## 核验与计时范围

24个小例×两方法穷举核验通过，1146个可行组合保留；原生HiGHS开关实测threads=1、presolve=on。旧种子需求和四种空间环境全部旧路线均按原规则精确重建，再生成新输入；同城空间数据、声学配置及性能方法没有变化。

全部{s['checks']}份返回/原始MILP/构造方案通过独立几何重构核验，分类为{s['checks_by_target']}；checker验证可行性及指标，不独立证明求解器对偶界。全部{s['offered_rows']}条接拒需求身份已保存。两臂每种先后位置各135次；两个本地worker，线程环境变量均为1。

名义10秒solver预算，C3扣除前处理/构造/求解前校验，矩阵组装和终检计入pipeline但不硬中断。共享prepare单独记录，独立检查有完整结果但不分别计时；每案例另存初始读取/几何缓存准备耗时及包括独立检查的总墙钟时间。方法调用时间总和不是整个队列墙钟或实测CPU时间。输入、代码、顺序及快照冻结，结果没有跨方法池化。

## 能写进论文的范围

本批只检验同城新需求上C3相对C0的计算表现。前一轮组件消融中cutoff作用混合的结论仍保留，不能用本轮两臂结果重新宣称该组件稳定贡献。固定路线库、简化开放场地声源外推、5秒离散包络及有限接收点仍限制解释；城市反射、遮挡、背景噪声、载荷、起降和居民实际响应未验证。连续安静指标是运营设计目标，不是已经验证的居民健康或福祉效应。

论文创新性还须与最近文献完整模型核对，本轮性能复现不等于原创性或录用保证。近期查新见[CITY_SOUND_UNSEEN_NOVELTY.md](CITY_SOUND_UNSEEN_NOVELTY.md)，最终主张以[CITY_SOUND_UNSEEN_CLAIMS.md](CITY_SOUND_UNSEEN_CLAIMS.md)为准。复现入口：[README](../city_acoustic/unseen/README.md)。
'''
    p=ROOT/f'refine-logs/CITY_SOUND_UNSEEN_RESULTS_{version}.md';p.write_text(text);shutil.copyfile(p,ROOT/'refine-logs/CITY_SOUND_UNSEEN_RESULTS.md')
    (BASE/'report_version.json').write_text(json.dumps(dict(version=version),indent=2)+'\n');print(p)

if __name__=='__main__':main()

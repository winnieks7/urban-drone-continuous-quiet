"""Descriptive model comparison figures and Chinese report; no performance solves."""
from pathlib import Path
from datetime import datetime,timezone
import csv,json,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());a=s['all']
    pairs=list(csv.DictReader((BASE/'summary/paired_capacity.csv').open()))
    v=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,axes=plt.subplots(1,2,figsize=(11.6,4.2),gridspec_kw={'width_ratios':[1,1.35]})
    groups=sorted([r for r in s['strata'] if r['dimension']=='condition'],key=lambda r:int(r['value'].split('_r')[1]));y=np.arange(len(groups));left=np.zeros(len(groups))
    colors={'positive':'#C65D24','zero':'#297A87','unresolved':'#A7ADB4'}
    for label in colors:
        vals=np.array([g[label] for g in groups]);axes[0].barh(y,vals,left=left,color=colors[label],label=label.capitalize())
        for j,n in enumerate(vals):
            if n:axes[0].text(left[j]+n/2,j,str(n),ha='center',va='center',color='white' if label!='unresolved' else '#20262C',fontsize=11)
        left+=vals
    axes[0].set_yticks(y,[r['value'].split('_r')[1]+' protected points' for r in groups]);axes[0].invert_yaxis();axes[0].set_xlim(0,90);axes[0].set_xlabel('Matched model problems (90 per condition)');axes[0].set_title('(a) Certified extra capacity cost',loc='left',pad=12)
    axes[0].legend(loc='upper center',bbox_to_anchor=(.48,-.21),ncol=3,frameon=False,fontsize=9)
    for j,p in enumerate(pairs):
        lo=int(p['delta_lower']);hi=int(p['delta_upper']);color=colors[p['classification']]
        axes[1].plot([j,j],[lo,hi],color=color,lw=1.5,alpha=.8);axes[1].scatter(j,lo,color=color,s=9)
    axes[1].set_title('(b) Bounds on R* - F*',loc='left',pad=12);axes[1].set_xlabel('Problem index (fixed environment / seed / regime order)');axes[1].set_ylabel('Additional orders possible after relaxation');axes[1].set_ylim(-.2,max(int(p['delta_upper']) for p in pairs)+.5);axes[1].grid(axis='y',alpha=.18)
    fig.subplots_adjust(left=.15,right=.985,bottom=.25,top=.85,wspace=.44)
    fig.savefig(BASE/'summary/interaction_capacity.png',dpi=200);fig.savefig(BASE/'summary/interaction_capacity.pdf');plt.close(fig)
    def table(rows):
        return '\n'.join(f"|{r['value']}|{r['problems']}|{r['positive']}|{r['zero']}|{r['unresolved']}|{r['delta_lower_sum']}–{r['delta_upper_sum']}|" for r in rows)
    first=json.loads((BASE/'summary/illustrative_cases.json').read_text())
    examples=[]
    for label,record in first.items():
        if record is None:continue
        p=record['pair'];r=record['relaxed'];examples.append(f"- {label}首个登记索引例：{p['environment']}/s{p['seed']}/{p['regime']}/{p['condition']}，F=[{p['full_lower']},{p['full_upper']}]，R=[{p['relaxed_lower']},{p['relaxed_upper']}]；R方案受保护点最小连续安静下界{r['metrics']['minimum_quiet_lower_seconds']:.1f}秒。该例按登记索引选取，全部配对仍保留。")
    verdict='本批建立了至少一个存在额外组合安静容量代价的城市模型算例。' if a['positive'] else '本批没有认证出额外组合安静容量代价，不能据此建立该存在性主张。'
    body=f'''# I1：组合连续安静约束是否额外损失配送容量

2026-09-28；版本{v}。已见实例的探索性机制对照；结果主张评议状态见同目录CITY_SOUND_INTERACTION_CLAIMS.md。

{verdict} 全部180问题中，正代价{a['positive']}、零代价{a['zero']}、未决{a['unresolved']}。这里比较的是模型约束的作用，不是可执行算法改善：放松模型可能违反原安静要求。

## 对照能回答什么

F沿用U1完整模型C3_full已保存的合法容量界。R和F具有相同的单航次峰值/安静合格候选选项，仅R移除组合滚动连续安静。任务、路线、时窗、机队、边、枢纽、峰值、累计声能和航程预算保留不变。R不是普通q0；本轮没有重新求解F，也没有从C0/历史结果中择优。F方案未注入R求解。

对最优接单容量差D=R*−F*，注册界为[max(0,LR−UF), UR−LF]。LR>UF才能判正代价；两边各自闭合且相等判零；其余未决。R违规排程本身不是正容量代价证据。

## 完整结果

|保护条件|问题数|认证正代价|认证零代价|未决|容量差区间总和|
|---|---:|---:|---:|---:|---:|
{table(groups)}
|全部|180|{a['positive']}|{a['zero']}|{a['unresolved']}|{a['delta_lower_sum']}–{a['delta_upper_sum']}|

区间总和只是重复情景的描述性汇总，不是一个城市每日多送的订单数。F合计容量界[{a['full_lower_sum']},{a['full_upper_sum']}]，R[{a['relaxed_lower_sum']},{a['relaxed_upper_sum']}]；各自闭合{a['full_certified']}/180与{a['relaxed_certified']}/180。R端点下界低于旧F下界有{s['relaxed_lower_below_full_lower']}例，均保留，不用F方案替换它。

![Matched model comparison](../city_acoustic/interaction/summary/interaction_capacity.png)

|需求时序|问题数|认证正代价|认证零代价|未决|容量差区间总和|
|---|---:|---:|---:|---:|---:|
{table([r for r in s['strata'] if r['dimension']=='regime'])}

|环境|问题数|认证正代价|认证零代价|未决|容量差区间总和|
|---|---:|---:|---:|---:|---:|
{table([r for r in s['strata'] if r['dimension']=='environment'])}

|需求种子|问题数|认证正代价|认证零代价|未决|容量差区间总和|
|---|---:|---:|---:|---:|---:|
{table([r for r in s['strata'] if r['dimension']=='seed'])}

## 排程诊断与容量影响分开

R返回方案中，{a['relaxed_model_violations']}例违反原365秒填充块要求；{a['relaxed_continuous_violations']}例在连续保守声能包络下不能保障360秒；另有{s['padded_only_violations']}例仅违反填充要求。两者都只针对建模的无人机声贡献，并非实测总环境声。

全部违规接收点、失败窗口起点和每点首失败窗口各航次贡献保存在原始结果。合计越阈与时间片段分割诊断仅用于解释，不被冒充居民反应证据。即使某个R排程违规，zero仍可能成立：存在另一个同容量的合格F排程。zero也不意味着延误、路线或其他目标完全不受影响。

{chr(10).join(examples)}

## 执行与证据

- 5环境×6已见需求种子×3需求时序×2保护条件，180个R调用、180个复用F端点、30案例；16小型穷举设置及独立构造正例先通过。
- 本轮独立方案重构核验{s['checks']}份（返回R、复用F、R构造及非空raw MILP），全部通过；2160条R接拒记录，其中接收{s['accepted']}、拒绝{s['rejected']}。
- R solver状态分布：{json.dumps(s['solver_statuses'])}；{s['analytic_empty']}个空集由安全筛除直接给出零容量，未伪装求解器最优状态。全部限时、零效应与未决保留。
- 两本地worker、HiGHS线程1、原生presolve开；10秒名义预算包含外层筛除扣减。矩阵构建/末端核验可能使实际时间超出名义预算，共享prepare和几何核验另计。本轮不比较跨批运行速度。
- 本地确定性核验验证了冻结文件、结果完整性、配对分类、核验目标和订单身份。它不是正式experiment-audit；独立方案检查未独立重建对偶证书。result-to-claim同家族评议只能暂定。

## 对论文的意义与边界

本轮检验的是“逐航次合格是否足够”这一可解释的运营问题。正代价可以支持在该算例中需要联合安静规划；零代价支持在对应参数下容量目标不受额外组合约束影响；未决不能作为零效应。具体文字应遵守最终主张评议，不把模型代价包装为普适新算法。

801–806已经用于U1，本轮不能再次称未见验证。180配置复用六个需求样本和同一城市，不能当180个独立样本做显著性检验。结果依赖固定路线库、5秒保守包络与360/900运营参数；不是城市全部可飞路线的最优容量，不是人因阈值或居民福祉实证。

最近邻Li等TRE2026和Kyi/Feng2026完整模型核对仍未闭合，不能写“首次”。原声音来源、城市背景/传播、起降和载荷、人群暴露与回应边界沿用U1报告。本批不新增路线、城市或参数扫描，不把未执行工作写成完成。

[预登记](CITY_SOUND_INTERACTION_PLAN.md)；[逐问题CSV](../city_acoustic/interaction/summary/paired_capacity.csv)；[全部订单](../city_acoustic/interaction/summary/all_offered_jobs.csv)；[本地核验](../city_acoustic/interaction/local_evidence_check.json)；[执行说明](../city_acoustic/interaction/README.md)。
'''
    p=ROOT/f'refine-logs/CITY_SOUND_INTERACTION_RESULTS_{v}.md';p.write_text(body);shutil.copyfile(p,ROOT/'refine-logs/CITY_SOUND_INTERACTION_RESULTS.md')
    (BASE/'report_version.json').write_text(json.dumps(dict(version=v,report=str(p)),indent=2)+'\n')
    print(str(p))
if __name__=='__main__':main()

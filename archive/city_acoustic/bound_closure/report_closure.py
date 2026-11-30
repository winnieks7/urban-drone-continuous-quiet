"""Descriptive I2 report and plot, with four separate evidence views."""
from pathlib import Path
from datetime import datetime,timezone
import csv,json,shutil
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());views=s['views'];final=views['I2_cumulative'];v=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    labels={'I1_original':'I1 original','I1_logic_only':'Old bounds + model nesting','F60_single_run':'F60 endpoint / original closed F','I2_cumulative':'I2 accumulated evidence'}
    order=list(labels);colors={'positive':'#C65D24','zero':'#297A87','unresolved':'#A7ADB4'}
    fig,ax=plt.subplots(figsize=(10,4.5));left=np.zeros(4)
    for label,color in colors.items():
        vals=np.array([views[k][label] for k in order]);ax.barh(np.arange(4),vals,left=left,color=color,label=label.capitalize())
        for j,n in enumerate(vals):
            if n:ax.text(left[j]+n/2,j,str(n),ha='center',va='center',color='white' if label!='unresolved' else '#20262C')
        left+=vals
    ax.set_yticks(np.arange(4),[labels[k] for k in order]);ax.invert_yaxis();ax.set_xlim(0,180);ax.set_xlabel('All 180 matched model problems');ax.set_title('Supplemental capacity-bound evidence',loc='left',pad=12)
    ax.spines[['top','right']].set_visible(False);ax.legend(ncol=3,frameon=False,loc='upper center',bbox_to_anchor=(.5,-.16))
    fig.subplots_adjust(left=.31,right=.98,bottom=.24,top=.85);fig.savefig(BASE/'summary/bound_closure.png',dpi=200);fig.savefig(BASE/'summary/bound_closure.pdf');plt.close(fig)
    def row(k,a):return f"|{k}|{a['positive']}|{a['zero']}|{a['unresolved']}|{a['full_certified']}|{a['full_gap_sum']}|{a['delta_lower_sum']}–{a['delta_upper_sum']}|"
    table='\n'.join(row(k,views[k]) for k in order)
    trans='\n'.join(f"|{r['original']}|{r['cumulative']}|{r['problems']}|" for r in s['transitions'])
    def strata(dimension):return '\n'.join(row(str(r['value']),r) for r in s['strata'] if r['view']=='I2_cumulative' and r['dimension']==dimension)
    body=f'''# I2：补充求解后的安静容量代价

2026-09-28；版本{v}。这是一轮已见问题的补充证据，不是新的未见验证或算法创新实验。

50个原F未闭合问题全部各追加一次60秒名义预算。I1原始11正/120零/49未决完整保留。累计知识区间得到 **{final['positive']}正代价、{final['zero']}零代价、{final['unresolved']}未决**。原50个F未闭合者中，累计闭合{s['newly_closed_cumulative']}个；其中{s['newly_closed_logic_only']}个仅靠原模型可行域包含关系就能闭合，不能把它们全部归功于新增计算。

## 为什么列四种结果

所有模型、候选路线及原C3源码保持不变，新求解不读取旧排程或R界作为求解输入。R已有180个认证容量，不新增调用。由于完整可行域F属于仅移除联合安静约束的R，R最优值也是F的合法上界。

I1原始视图只用旧端点；逻辑视图把旧F上界与R容量取最小；F60单次视图在选中的50问题使用新单次端点，其余130沿用旧端点；累计视图取F下界最大值、F上下两批上界及R容量的最小值。累计结果是证据合取，不能被冒充为一个算法单次运行的输出。

|视图（全部180问题）|正代价|零代价|未决|F容量闭合|F间隙总和|容量差区间和|
|---|---:|---:|---:|---:|---:|---:|
{table}

![Supplemental evidence](../city_acoustic/bound_closure/summary/bound_closure.png)

差值区间和仍是依赖情景的描述性汇总，不是一个城市的每日订单损失。正代价需要R下界大于F上界，零代价需要两模型区间各自闭合且相等；未决不当零。边界合取若矛盾会失败，未发生自动裁剪。

## 原分类到补充分类

|I1分类|I2累计分类|问题数|
|---|---|---:|
{trans}

新F60单次在50个问题中闭合{s['new_standalone_certified']}个，solver状态分布为{json.dumps(s['new_solver_statuses'])}。新单次下界低于旧下界{s['raw_new_lower_worse']}例，上界更松{s['raw_new_upper_worse']}例，均保留在原始结果及四视图CSV。累计180个下界排程引用旧F {s['cumulative_old_witness_count']}个、新F60 {s['cumulative_new_witness_count']}个；相同下界优先保留旧见证，各上界来源逐条列明。

## 分层结果（累计知识区间）

|需求时序|正代价|零代价|未决|F容量闭合|F间隙总和|容量差区间和|
|---|---:|---:|---:|---:|---:|---:|
{strata('regime')}

|环境|正代价|零代价|未决|F容量闭合|F间隙总和|容量差区间和|
|---|---:|---:|---:|---:|---:|---:|
{strata('environment')}

|保护条件|正代价|零代价|未决|F容量闭合|F间隙总和|容量差区间和|
|---|---:|---:|---:|---:|---:|---:|
{strata('condition')}

|种子|正代价|零代价|未决|F容量闭合|F间隙总和|容量差区间和|
|---|---:|---:|---:|---:|---:|---:|
{strata('seed')}

## 完整性与范围

- 50个新调用、{s['cases']}环境—种子案例、{s['checks']}份本批方案独立几何核验通过，包括返回、原始MILP、构造及对应旧F；I1对R的核验只读引用，没有算成本批重做。
- 600条新接拒订单（接收{s['new_accepted']}、拒绝{600-s['new_accepted']}）；全部180个累计下界方案2160条订单（接收{s['cumulative_accepted']}、拒绝{2160-s['cumulative_accepted']}）及来源保存。数量相同不代表同一客户集合或其他成本相同。
- 1400个小型区间算术案例、2个矛盾拒绝测试和2个微型MILP预算路径验证通过。原solver/筛除/构造代码未改；单机两worker、HiGHS线程1和presolve开。
- 名义60秒并非严格端到端限时；没有跨批速度或增加预算即可普遍改进的主张。50问题按原未闭合状态选择，是难例补充子集，不代表独立总体样本。
- 本地确定性证据检查不是正式experiment-audit，也未独立重建HiGHS对偶证书；语义评议同家族暂定，见[主张评议](CITY_SOUND_BOUND_CLOSURE_CLAIMS.md)。

## 论文解释与下一步边界

本轮只收紧固定保守模型的证据。若一个问题为零，说明存在同接单数量的合格方案；“已接订单完全不取消”仍需要固定客户集合检验。实际延误、航程和声能的变化不能由容量相同推出。本批没有执行固定客户、更多路线、跨城市或声学/居民实验。

安静仍是无人机声贡献在45dBA情景阈值下的保守包络，360/900秒为运营参数；填充约束及固定路线库可能影响容量。不是实测城市安静、烦扰或健康验证。最近邻2026完整模型比较尚未闭合，不能写首次。所有原零效应、限时和I1未决均保留，不事后回写原批次。

[预登记](CITY_SOUND_BOUND_CLOSURE_PLAN.md) · [全180逐问题四视图](../city_acoustic/bound_closure/summary/paired_all_views.csv) · [新单次订单](../city_acoustic/bound_closure/summary/new_offered_jobs.csv) · [累计见证订单](../city_acoustic/bound_closure/summary/cumulative_offered_jobs.csv) · [本地检查](../city_acoustic/bound_closure/local_evidence_check.json)。
'''
    p=ROOT/f'refine-logs/CITY_SOUND_BOUND_CLOSURE_RESULTS_{v}.md';p.write_text(body);shutil.copyfile(p,ROOT/'refine-logs/CITY_SOUND_BOUND_CLOSURE_RESULTS.md')
    (BASE/'report_version.json').write_text(json.dumps(dict(version=v,report=str(p)),indent=2)+'\n');print(str(p))
if __name__=='__main__':main()

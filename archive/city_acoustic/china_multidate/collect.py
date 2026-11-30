"""Summarize all registered groups, including losses, empty and unresolved cases."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import csv,hashlib,json,statistics
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]


def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def write_csv(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def classify_budget(r,allowance):
    if r['classification'] in {'reference_unresolved','empty'}:return r['classification']
    if r['classification']=='cannot_preserve_all':return 'retention_loss'
    if r['classification']=='unresolved':return 'retention_unresolved'
    assert r['mean_delta_lower_s'] is not None
    tolerance=.001/r['target']
    if r['mean_delta_upper_s']<=allowance+tolerance:return 'within_allowance'
    if r['mean_delta_lower_s']>allowance+tolerance:return 'above_allowance'
    return 'time_unresolved'


def main():
    done=json.loads((BASE/'runs/completion.json').read_text());assert done['passed'] and done['groups']==36
    design=json.loads((BASE/'design.json').read_text());registration=json.loads((BASE/'registration.json').read_text())
    for p,h in registration['files'].items():assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    out=BASE/'summary';out.mkdir(exist_ok=False)
    rows=[];offered=[];checks=0;raw_status=Counter();hashes={};groups=[]
    for task in design['cases']:
        folder=BASE/'runs'/f"g{task['index']:02d}";r=json.loads((folder/'result.json').read_text())
        completed=json.loads((folder/'completion.json').read_text());assert completed['all_checks_passed']
        cc=[json.loads(x) for x in (folder/'checks.jsonl').read_text().splitlines()];assert all(x['passed'] for x in cc);checks+=len(cc)
        for p in [folder/'result.json',folder/'checks.jsonl',folder/'completion.json']:hashes[str(p.relative_to(BASE))]=hashlib.sha256(p.read_bytes()).hexdigest()
        m=json.loads((BASE/'inputs'/task['environment']/'options.json').read_text());inst=next(x for x in m['instances'] if x['seed']==task['seed'])
        A=set(r['allowed_job_ids']);assert len(A)==r['target'] and len(r['settings'])==6
        raw_records=([r['R_capacity']['raw_milp']] if r['R_capacity']['raw_milp'] is not None else [])
        if r['R_time'] is not None:raw_records.append(r['R_time'])
        for e in r['settings']:
            if e.get('capacity') is not None and e['capacity']['raw_milp'] is not None:raw_records.append(e['capacity']['raw_milp'])
            if e.get('time_raw') is not None:raw_records.append(e['time_raw'])
            iv=e['retention'];t=e['time'];pair=None if t is None else t['cumulative'];delta=None if pair is None else pair['delta']
            rows.append(dict(group=task['index'],region=task['region'],day=task['day'],side=task['side'],seed=task['seed'],
                q=e['q'],receivers=e['receivers'],offered=12,target=r['target'],reference_capacity_closed=r['reference_capacity_closed'],
                classification=e['classification'],retained_lower=None if iv is None else iv['lower'],retained_upper=None if iv is None else iv['upper'],
                time_classification=None if delta is None else delta['classification'],
                delta_lower_s=None if delta is None else delta['lower'],delta_upper_s=None if delta is None else delta['upper'],
                mean_delta_lower_s=None if delta is None else delta['mean_lower'],mean_delta_upper_s=None if delta is None else delta['mean_upper'],
                R_time_lower_s=None if pair is None else pair['R']['lower'],R_time_upper_s=None if pair is None else pair['R']['upper'],
                F_time_lower_s=None if pair is None else pair['F']['lower'],F_time_upper_s=None if pair is None else pair['F']['upper'],
                F_time_status=None if e.get('time_raw') is None else e['time_raw']['status']))
            if iv is not None:assert 0<=iv['lower']<=iv['upper']<=r['target']
            if delta is not None:assert 0<=delta['lower']<=delta['upper'] and abs(delta['mean_upper']*r['target']-delta['upper'])<1e-6
        assert len(raw_records)==r['actual_milp_calls'];raw_status.update(str(x['status']) for x in raw_records)
        for job in inst['jobs']:offered.append(dict(group=task['index'],region=task['region'],side=task['side'],seed=task['seed'],day=task['day'],job=job['id'],destination=job['destination_node'],release=job['release'],due=job['due'],reference_accepted=job['id'] in A))
        groups.append(dict(**task,target=r['target'],reference_capacity_closed=r['reference_capacity_closed'],requests=r['requests'],actual_milp_calls=r['actual_milp_calls']))
    assert len(rows)==216 and len({(r['group'],r['q'],r['receivers']) for r in rows})==216
    assert checks==done['schedules_checked']
    write_csv(out/'all_settings.csv',rows);write_csv(out/'all_offered_jobs.csv',offered)
    aggregates=[];budgets=[];strata=[]
    for q in [60,180,360]:
        for receivers in [8,32]:
            selection=[r for r in rows if r['q']==q and r['receivers']==receivers];assert len(selection)==36
            cc=Counter(r['classification'] for r in selection);tc=Counter(r['time_classification'] for r in selection if r['time_classification'] is not None)
            full=[r for r in selection if r['mean_delta_lower_s'] is not None]
            a=dict(q=q,receivers=receivers,groups=36,already_compliant=cc['already_compliant'],repaired=cc['repaired'],
                retention_loss=cc['cannot_preserve_all'],retention_unresolved=cc['unresolved'],reference_unresolved=cc['reference_unresolved'],empty=cc['empty'],
                time_positive=tc['positive'],time_zero=tc['numerical_zero'],time_unresolved=tc['unresolved'],
                median_mean_delta_lower_s=None if not full else statistics.median(r['mean_delta_lower_s'] for r in full),
                median_mean_delta_upper_s=None if not full else statistics.median(r['mean_delta_upper_s'] for r in full))
            assert sum(a[k] for k in ['already_compliant','repaired','retention_loss','retention_unresolved','reference_unresolved','empty'])==36
            assert sum(a[k] for k in ['time_positive','time_zero','time_unresolved'])==a['already_compliant']+a['repaired']
            aggregates.append(a)
            for allowance in [0,1,5,10,30,60]:
                c=Counter(classify_budget(r,allowance) for r in selection)
                row=dict(q=q,receivers=receivers,allowance_mean_s=allowance,groups=36,
                    **{k:c[k] for k in ['within_allowance','above_allowance','retention_loss','retention_unresolved','time_unresolved','reference_unresolved','empty']})
                assert sum(row[k] for k in c)==36;budgets.append(row)
            for dimension,values in [('region',['lower_demand','middle_demand','higher_demand']),('side',['west','east'])]:
                for value in values:
                    ss=[r for r in selection if r[dimension]==value];c=Counter(classify_budget(r,5) for r in ss)
                    strata.append(dict(q=q,receivers=receivers,dimension=dimension,value=value,groups=len(ss),
                        **{k:c[k] for k in ['within_allowance','above_allowance','retention_loss','retention_unresolved','time_unresolved','reference_unresolved','empty']}))
    write_csv(out/'aggregate.csv',aggregates);write_csv(out/'allowance_grid.csv',budgets);write_csv(out/'stratified_5s.csv',strata)
    summary=dict(completed_groups=36,settings=216,region_date_samples=18,offered_group_order_records=len(offered),reference_customer_records=sum(g['target'] for g in groups),
        actual_milp_calls=done['actual_milp_calls'],requests=done['requests'],raw_milp_status_counts=dict(raw_status),
        independently_checked_routes=done['routes_checked'],independently_checked_schedules=checks,
        aggregates=aggregates,groups=groups,allowance_grid=budgets,
        evaluation_type='simulation_only',source='Real maps; LaDe-timed synthetic destinations; common q360/r32 singleton-eligible pool',
        group_frequencies_are_not_population_estimates=True)
    save(out/'summary.json',summary);save(out/'evidence_hashes.json',hashes)
    figure(aggregates,out)
    report(summary,aggregates,budgets,out)
    print(json.dumps({k:v for k,v in summary.items() if k not in {'groups','allowance_grid'}},ensure_ascii=False,indent=2))


def figure(agg,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors=['#43866b','#bc643f','#d9b96b','#8a486a','#aaaeb2','#dedede','#f4f4f4']
    keys=['time_zero','time_positive','time_unresolved','retention_loss','retention_unresolved','reference_unresolved','empty']
    labels=['Retained: zero time premium','Retained: positive time premium','Retained: time unresolved','Cannot retain all original customers','Retention unresolved','Reference unresolved','Empty reference']
    fig,axs=plt.subplots(1,2,figsize=(10.5,5.8),sharey=True)
    for ax,r in zip(axs,[8,32]):
        ss=[a for a in agg if a['receivers']==r];bottom=[0]*3
        for key,color in zip(keys,colors):
            values=[a[key] for a in ss];ax.bar(range(3),values,bottom=bottom,color=color,width=.64,edgecolor='white',linewidth=.7)
            for i,v in enumerate(values):
                if v>=2:ax.text(i,bottom[i]+v/2,str(v),ha='center',va='center',color='white' if key in ['time_zero','time_positive','retention_loss'] else '#222',fontsize=11)
            bottom=[a+b for a,b in zip(bottom,values)]
        ax.set(xticks=range(3),xticklabels=['60 s','180 s','360 s'],ylim=(0,36),title=f'{r} protected receiver points',xlabel='Continuous quiet requirement per 900 s window')
        ax.spines[['top','right']].set_visible(False)
    axs[0].set_ylabel('Registered groups (36 per setting)')
    from matplotlib.patches import Patch
    present=[i for i,k in enumerate(keys) if any(a[k]>0 for a in agg)]
    fig.legend([Patch(facecolor=colors[i]) for i in present],[labels[i] for i in present],loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,.045))
    fig.suptitle('Shanghai: service commitments under continuous quiet requirements',fontsize=14)
    fig.text(.5,.015,'3 urban tiles × 6 date samples × 2 depot layouts; identical committed customers across all 6 requirements.',ha='center',fontsize=9)
    fig.subplots_adjust(top=.86,bottom=.29,left=.075,right=.98,wspace=.15)
    for ext in ['png','pdf']:fig.savefig(out/('service_tradeoff.'+ext),dpi=200)
    plt.close(fig)


def report(summary,agg,budgets,out):
    table=['|安静时长|保护点|原方案已满足|重排后全保留|确认不能全保留|保留未确定|参考未确定|空参考|',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for a in agg:table.append('|'+ '|'.join(str(a[k]) for k in ['q','receivers','already_compliant','repaired','retention_loss','retention_unresolved','reference_unresolved','empty'])+'|')
    time_table=['|安静时长|保护点|全保留且零代价|全保留且正代价|全保留但代价未确定|','|---|---:|---:|---:|---:|']
    for a in agg:time_table.append('|'+ '|'.join(str(a[k]) for k in ['q','receivers','time_zero','time_positive','time_unresolved'])+'|')
    budget_table=['|安静时长|保护点|平均额外时间 ≤5 秒已确认|>5 秒已确认|不能全保留|时间未确定|保留未确定|','|---|---:|---:|---:|---:|---:|---:|']
    for a in budgets:
        if a['allowance_mean_s']==5:budget_table.append('|'+ '|'.join(str(a[k]) for k in ['q','receivers','within_allowance','above_allowance','retention_loss','time_unresolved','retention_unresolved'])+'|')
    text=f'''# 上海多日期实验：完整结果记录

日期：2026-09-30。本报告记录全部预设实验，研究主张解释另见审阅记录。

已经完成 3 个片区 × 6 个新日期样本 × 2 种站点布局，共 36 组；每组对 3 种安静时长和 2 种保护范围做配对，合计 216 个设置。每组提出 12 单，共 {summary['offered_group_order_records']} 条组内订单记录；参考方案总共接受 {summary['reference_customer_records']} 条组内客户记录，同一个客户集合用于该组全部六种保护设置。两个站点布局共享提出的任务，但各自产生参考客户集合。

所有实验均执行完毕：实际 {summary['actual_milp_calls']} 次 MILP 求解，{summary['independently_checked_routes']} 条按组计的路线重建、{summary['independently_checked_schedules']} 份调度独立复核通过。按组路线数可能重复计算不同日期复用的同一路线；输入文件含 465 条环境内候选路线。

## 客户履约

每一行的分母均为 36 组。相对于相同的参考客户，分类如下。

{chr(10).join(table)}

“不能全保留”表示在当前候选池、运力与保守离散约束模型内，已证明无法同时服务全部原客户，不能解释为所有提出订单均不可服务。“未确定”表示当前预算下上下界尚未闭合，不能并入成功或失败。

## 同客户时间代价

时间是任务释放到服务完成的总时长。只在原客户可以全保留时，比较两个最小总时长之差的上下界，并除以该组原客户数得到平均时间代价区间。

{chr(10).join(time_table)}

“原方案已满足”只描述参考接单方案的调度，不等价于最小时间增量为零。数值零依据总时间区间上界不超过 0.001 秒；正代价依据下界超过此容差，代价未确定表示区间仍跨越零。超时可行解提供上界，对偶或解析界提供下界，未将可行解代价当作精确最优值。

## 示例运营额度：每个原客户平均多等不超过 5 秒

{chr(10).join(budget_table)}

完整 0/1/5/10/30/60 秒额度表在 `allowance_grid.csv`，按片区和站点拆分的 5 秒额度表在 `stratified_5s.csv`。参考未确定或空集合如有出现，应一并查看上面的完整分类，不能从分母剔除。

![全部设置的履约与时间分类]({out/'service_tradeoff.png'})

## 如何用于论文

本轮提供上海公开数据支持的城市运营仿真：真实住宅与道路、公开地面快递接单节奏、合成住宅目的地和站点。日期抽样排除了各片区首轮试跑日，并按日期排序均匀取样；这些是高活跃半小时窗口的条件样本，不代表所有日期或上海全量快递。

各设置共用 32 点、360 秒单航次资格筛选的候选池。这使原客户和候选航次保持一致，刻画联合安静要求的增量代价。参考 R 本身含单航次资格、峰值及其他运营约束，不能称为完全不考虑噪声的方案。建筑反射、背景交通噪声与真实无人机执行尚未加入，因此“安静”是模型中的无人机声贡献阈值。

跨时长和保护点的比较使用同一批 A；站点、片区和日期的分组表可解释运营条件差异，不能单独识别建筑形态或需求密度的因果作用。未来可在此基础上增加机队、订单量和声源参数实验，检验管理结论。

## 复现文件

- `all_settings.csv`：216 个设置，保留每条上下界与求解状态。
- `all_offered_jobs.csv`：全部提出订单及原客户接受标记。
- `aggregate.csv`、`allowance_grid.csv`、`stratified_5s.csv`：完整汇总。
- `summary.json`、`evidence_hashes.json`：计数、定义和逐文件哈希。
- 上一级 `registration.json`、`design.json`、`refine-logs/EXPERIMENT_PLAN.md`：求解之前冻结的规则与输入。
- 上一级 `runs/g00` 至 `runs/g35`：全部求解记录和独立复核。

实验类型：`simulation_only`。旧中国试跑和 Bristol/Salford 结果均作为独立归档保留，没有被本轮数据覆盖。
'''
    (out/'RESULTS_ZH.md').write_text(text)


if __name__=='__main__':main()

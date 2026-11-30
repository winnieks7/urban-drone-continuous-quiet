"""Complete paired mitigation results; historical and pooled nominal evidence are separate."""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import csv
import hashlib
import json
import statistics

BASE = Path(__file__).resolve().parent
PREVIOUS = BASE.parent / 'china_multidate'
NAMES = dict(nominal='名义配置', fleet3='增加一架', quiet3db='声源降低3dB', combined='两者组合')


def read(p): return json.loads(p.read_text())
def save(p, x): p.write_text(json.dumps(x, ensure_ascii=False, indent=2)+'\n')
def csv_write(p, rows):
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def med(rows, field):
    values = [r[field] for r in rows if r[field] is not None]
    return None if not values else statistics.median(values)


def main():
    done = read(BASE/'runs/completion.json'); assert done['passed'] and done['groups'] == 36
    out = BASE/'summary'; out.mkdir(exist_ok=False)
    rows, history, contrasts, evidence = [], [], [], {}
    status = Counter(); checks = calls = 0
    for task in read(BASE/'design.json')['cases']:
        folder = BASE/'runs'/f"g{task['index']:02d}"
        r = read(folder/'result.json')
        old = read(PREVIOUS/'runs'/folder.name/'result.json')
        assert r['allowed_job_ids'] == old['allowed_job_ids'] and r['pool_original_indices'] == old['pool_original_indices']
        assert len(r['settings']) == 8 and len(r['arms']) == 12
        records = []
        for arm in r['arms']:
            if arm['time_raw'] is not None: records.append(arm['time_raw'])
            if arm['capacity'] is not None and arm['capacity']['raw_milp'] is not None: records.append(arm['capacity']['raw_milp'])
        assert len(records) == r['actual_milp_calls']; calls += len(records)
        status.update(str(x['status']) for x in records)
        checked = [json.loads(line) for line in (folder/'checks.jsonl').read_text().splitlines()]
        assert all(x['passed'] for x in checked); checks += len(checked)
        for p in [folder/'result.json', folder/'checks.jsonl', folder/'completion.json']:
            evidence[str(p.relative_to(BASE))] = hashlib.sha256(p.read_bytes()).hexdigest()
        for e in r['settings']:
            iv, ti, qp, ts = e['retention'], e['time_interval'], e['quiet_premium'], e['time_saving_vs_nominal']
            archived = next(x for x in old['settings'] if x['q'] == e['q'] and x['receivers'] == 32)
            nominal = next(x for x in r['settings'] if x['variant'] == 'nominal' and x['q'] == e['q'])
            rt = next(x for x in r['arms'] if x['variant'] == e['variant'] and x['q'] == 0)['time_interval']
            row = dict(group=task['index'], region=task['region'], day=task['day'], side=task['side'], seed=task['seed'],
                q=e['q'], variant=e['variant'], fleet=e['fleet'], source_shift_db=e['db'], target=r['target'],
                retained_lower=iv['lower'], retained_upper=iv['upper'], classification=iv['classification'],
                archived_nominal_classification=archived['classification'],
                archived_nominal_lower=archived['retention']['lower'], archived_nominal_upper=archived['retention']['upper'],
                pooled_nominal_classification=nominal['retention']['classification'],
                certified_rescue=e['certified_rescue'],
                certified_rescue_vs_archived=archived['retention']['upper'] < r['target'] and iv['lower'] == r['target'],
                nominal_unresolved_to_full=e['nominal_unresolved_to_full'],
                total_time_lower_s=None if ti is None else ti['lower'], total_time_upper_s=None if ti is None else ti['upper'],
                mean_time_lower_s=None if ti is None else ti['lower']/r['target'], mean_time_upper_s=None if ti is None else ti['upper']/r['target'],
                R_total_time_lower_s=rt['lower'], R_total_time_upper_s=rt['upper'],
                premium_classification=None if qp is None else qp['classification'],
                mean_premium_lower_s=None if qp is None else qp['mean_lower'], mean_premium_upper_s=None if qp is None else qp['mean_upper'],
                saving_classification=None if ts is None else ts['classification'],
                mean_saving_lower_s=None if ts is None else ts['mean_lower'], mean_saving_upper_s=None if ts is None else ts['mean_upper'],
                origin=e['origin'])
            rows.append(row)
            if e['variant'] == 'nominal':
                historical_full = archived['retention']['lower'] == r['target']
                history.append(dict(group=task['index'], q=e['q'], target=r['target'],
                    archived_lower=archived['retention']['lower'], archived_upper=archived['retention']['upper'],
                    pooled_lower=iv['lower'], pooled_upper=iv['upper'],
                    archived_classification='full_retention' if historical_full else archived['classification'],
                    pooled_classification=iv['classification'],
                    additional_full_certificate=not historical_full and iv['lower'] == r['target'],
                    additional_loss_certificate=archived['retention']['upper'] == r['target'] and iv['upper'] < r['target']))
        for q in [180, 360]:
            d = {e['variant']: e['retention'] for e in r['settings'] if e['q'] == q}
            full = lambda v: d[v]['lower'] == r['target']
            loss = lambda v: d[v]['upper'] < r['target']
            if full('nominal'): assert all(full(v) for v in d)
            contrasts.append(dict(group=task['index'], q=q,
                fleet_full_source_excluded=full('fleet3') and loss('quiet3db'),
                source_full_fleet_excluded=full('quiet3db') and loss('fleet3'),
                both_single_excluded_combined_full=loss('fleet3') and loss('quiet3db') and full('combined')))
    assert len(rows) == 288 and len({(r['group'],r['variant'],r['q']) for r in rows}) == 288
    assert calls == done['actual_milp_calls'] and checks == done['schedules_checked']
    aggregate = []
    for q in [180, 360]:
        for variant in NAMES:
            rr = [r for r in rows if r['q'] == q and r['variant'] == variant]
            cc = Counter(r['classification'] for r in rr)
            pc = Counter(r['premium_classification'] for r in rr if r['premium_classification'] is not None)
            tc = Counter(r['saving_classification'] for r in rr if r['saving_classification'] is not None)
            a = dict(q=q, variant=variant, groups=len(rr), full_retention=cc['full_retention'],
                retention_loss=cc['cannot_preserve_all'], retention_unresolved=cc['unresolved'],
                certified_rescue=sum(r['certified_rescue'] for r in rr),
                certified_rescue_vs_archived=sum(r['certified_rescue_vs_archived'] for r in rr),
                nominal_unresolved_to_full=sum(r['nominal_unresolved_to_full'] for r in rr),
                premium_positive=pc['positive'], premium_zero=pc['numerical_zero'], premium_unresolved=pc['unresolved'],
                paired_full_sets=sum(tc.values()), saving_positive=tc['positive'], saving_zero=tc['numerical_zero'], saving_unresolved=tc['unresolved'],
                median_mean_saving_lower_s=med(rr,'mean_saving_lower_s'), median_mean_saving_upper_s=med(rr,'mean_saving_upper_s'))
            assert a['groups'] == sum(cc.values()) == 36 and sum(pc.values()) == a['full_retention']
            aggregate.append(a)
    csv_write(out/'all_settings.csv', rows); csv_write(out/'aggregate.csv', aggregate)
    csv_write(out/'baseline_evidence_changes.csv', history); csv_write(out/'intervention_contrasts.csv', contrasts)
    comparison = [dict(q=q, **{k:sum(r[k] for r in contrasts if r['q'] == q)
                  for k in ['fleet_full_source_excluded','source_full_fleet_excluded','both_single_excluded_combined_full']}) for q in [180,360]]
    summary = dict(completed_groups=36, protected_settings=288, newly_evaluated_protected_settings=216,
        archived_nominal_settings=72, reference_customer_records=sum(read(BASE/'runs'/f"g{j:02d}"/'result.json')['target'] for j in range(36)),
        actual_milp_calls=calls, raw_milp_status_counts=dict(status), independently_checked_schedules=checks,
        independently_reconstructed_group_source_routes=done['routes_checked'], aggregates=aggregate,
        certified_intervention_contrasts=comparison,
        baseline_additional_full_certificates=sum(r['additional_full_certificate'] for r in history),
        baseline_additional_loss_certificates=sum(r['additional_loss_certificate'] for r in history),
        evaluation_type='simulation_only', common_pool_and_customer_ids=True, fixed_absolute_exposure_budgets=True,
        source_shift_is_hypothetical=True, evidence_pooling_does_not_add_nominal_solves=True,
        created_utc=datetime.now(timezone.utc).isoformat())
    save(out/'summary.json', summary); save(out/'evidence_hashes.json', evidence)
    figure(aggregate, out)
    report(summary, aggregate, out)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


def figure(aggregate, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42})
    fig, axes = plt.subplots(1,2,figsize=(11,4.8),sharey=True)
    labels=['2 UAVs\nNominal','3 UAVs\nNominal','2 UAVs\n−3 dB','3 UAVs\n−3 dB']
    for ax,q in zip(axes,[180,360]):
        rows=[r for r in aggregate if r['q']==q]; bottom=np.zeros(4)
        for name,label,color in [('full_retention','Full retention','#347ba7'),('retention_loss','Full retention excluded','#ca654f'),('retention_unresolved','Unresolved','#c6c9cc')]:
            vals=np.array([r[name] for r in rows]);ax.bar(range(4),vals,bottom=bottom,color=color,label=label,width=.67)
            for i,v in enumerate(vals):
                if v:ax.text(i,bottom[i]+v/2,str(v),ha='center',va='center',color='white' if name=='full_retention' else '#222222',fontweight='bold',fontsize=6 if v<2 else 10)
            bottom+=vals
        ax.set_xticks(range(4),labels);ax.set_title(f'{q} s continuous quiet / 900 s window')
        ax.set_ylim(0,38);ax.set_yticks(range(0,37,6));ax.spines[['top','right']].set_visible(False)
        ax.set_axisbelow(True);ax.grid(axis='y',alpha=.18)
    axes[0].set_ylabel('Groups (36 per configuration)')
    h,l=axes[0].get_legend_handles_labels();fig.legend(h,l,loc='lower center',ncol=3,bbox_to_anchor=(.5,.04),frameon=False)
    fig.suptitle('Fixed Shanghai commitments: fleet and source-level interventions',fontsize=13,y=.98)
    fig.text(.5,.01,'32 receivers; same customers and option catalogue; common-evidence certificates; simulated interventions',ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.14,1,.94))
    fig.savefig(out/'mitigation_retention.png',dpi=200);fig.savefig(out/'mitigation_retention.pdf');plt.close(fig)


def report(summary, aggregate, out):
    lines=['# 上海运力与声源干预：完整结果','',
        '本轮保留 M3 全部 36 个运营组（18 个任务/日期样本配对两站点），原客户与候选航次目录不变。比较 2/3 架无人机和名义/降低 3 dB 声源；保护 32 个点，安静要求为每个 900 秒滑动窗内连续 180 或 360 秒。', '',
        f"共 288 个保护设置，其中 72 个名义设置沿用原始证据、216 个新增评估。实际执行 {summary['actual_milp_calls']} 次新 MILP，{summary['independently_checked_schedules']} 份调度复核全部通过。原客户按组共计 {summary['reference_customer_records']} 条；四种配置不重新选客户。",'',
        '## 客户履约','', '|安静时长|配置|全保留|确认不能全保留|未确定|已证明恢复履约|其中相对原归档已证明恢复|','|---|---|---:|---:|---:|---:|---:|']
    for r in aggregate:
        lines.append(f"|{r['q']} 秒|{NAMES[r['variant']]}|{r['full_retention']}|{r['retention_loss']}|{r['retention_unresolved']}|{r['certified_rescue']}|{r['certified_rescue_vs_archived']}|")
    lines += ['', '每行分母均为 36。“已证明恢复履约”要求同组名义配置已由上界排除全保留，而干预配置存在经过复核的全保留调度。名义配置仍未确定的组不计入这一列。确认不能全保留指当前候选目录和保守离散模型内的结论。', '',
        '## 同客户最优完成时间节约','',
        '下表仅比较名义与干预配置都能保留全部原客户的组；由于各干预只放宽约束，同一时长下三个干预使用相同配对组。节约区间由两配置各自的最优时间上下界构成，不是两个任意可行解之差。中位数端点不是置信区间。','',
        '|安静时长|干预|配对组数|确认正节约|数值零节约|节约未确定|平均每客户节约中位数区间（秒）|','|---|---|---:|---:|---:|---:|---|']
    for r in aggregate:
        if r['variant']=='nominal':continue
        lo,hi=r['median_mean_saving_lower_s'],r['median_mean_saving_upper_s']
        value='不适用' if lo is None else f'[{lo:.3f}, {hi:.3f}]'
        lines.append(f"|{r['q']} 秒|{NAMES[r['variant']]}|{r['paired_full_sets']}|{r['saving_positive']}|{r['saving_zero']}|{r['saving_unresolved']}|{value}|")
    lines += ['', '## 干预之间的严格对比','', '|安静时长|增运力全保留、减噪被排除|减噪全保留、增运力被排除|单独两者均被排除、组合全保留|','|---|---:|---:|---:|']
    for r in summary['certified_intervention_contrasts']:
        lines.append(f"|{r['q']} 秒|{r['fleet_full_source_excluded']}|{r['source_full_fleet_excluded']}|{r['both_single_excluded_combined_full']}|")
    lines += ['', '此表要求失败侧有严格容量上界，仅凭超时未找到全保留方案不能形成干预优劣结论。', '',
        f"![固定客户干预结果]({out/'mitigation_retention.png'})", '', '## 名义证据与解释范围','',
        f"本轮没有重新求解名义配置。所有配置共同使用最终证据库；新增干预调度若也满足名义约束，可改善名义可行证书。与 M3 原始记录相比，名义设置新增 {summary['baseline_additional_full_certificates']} 个全保留证书、{summary['baseline_additional_loss_certificates']} 个无法全保留证书。这属于证据收紧，不是干预物理收益。逐组变化保存在 baseline_evidence_changes.csv。", '',
        '声源降低 3 dB 是飞行和悬停声能统一缩放的假设，飞行速度和电耗未变化；绝对暴露预算固定在名义源强锚。额外无人机允许闲置，未加入机型采购或运维成本，因此不能据此判断经济最优投资。目录外路线与新接订单收益未计入。', '',
        '真实住宅与道路、公开地面快递时间节奏及合成住宅目的地共同组成 simulation_only 城市运营实验。全部不利和未确定结果保留；没有新增真实噪声、居民健康或实飞结论。', '',
        '## 复现文件','', '- all_settings.csv：全部 288 个设置、原始和均值区间、名义与干预分类。',
        '- aggregate.csv：八个配置—时长汇总。','- intervention_contrasts.csv：72 组时长配对的严格干预对比。',
        '- baseline_evidence_changes.csv：原归档与共同证据名义结果。','- summary.json、evidence_hashes.json：完整计数与原始证据哈希。']
    (out/'RESULTS_ZH.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':main()

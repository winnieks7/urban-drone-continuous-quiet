"""Post-run illustration of the first registered positive case; no new solves."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

BASE = Path(__file__).resolve().parent


def main():
    rows = sorted(map(json.loads, (BASE/'runs/raw_results.jsonl').read_text().splitlines()), key=lambda r: r['index'])
    r = next(r for r in rows if r['cumulative']['delta']['classification'] == 'positive')
    assert r['cumulative']['R']['closed'] and r['cumulative']['F']['closed']
    rw, fw = (r['cumulative_witnesses'][a] for a in ['R', 'F'])
    rb, fb = ({o['job']: o for o in w['schedule']} for w in [rw, fw])
    assert set(rb) == set(fb) == set(r['allowed_job_ids'])
    jobs = sorted(rb)
    example = {k: r[k] for k in ['index', 'environment', 'seed', 'regime', 'condition', 'target', 'cumulative', 'paired_witness_costs']}
    example['selection_rule'] = 'First registered positive case, not largest effect; descriptive witness details only.'
    example['customers'] = [dict(job=j, R_route=rb[j]['route'], F_route=fb[j]['route'],
        R_departure=rb[j]['departure'], F_departure=fb[j]['departure'],
        R_latency=rb[j]['latency'], F_latency=fb[j]['latency']) for j in jobs]
    (BASE/'summary/first_positive_example.json').write_text(json.dumps(example, indent=2)+'\n')
    fig, ax = plt.subplots(1, 2, figsize=(9.2, 3.6), gridspec_kw={'width_ratios': [1.55, 1]})
    x = np.arange(len(jobs))
    ax[0].bar(x-.18, [rb[j]['latency'] for j in jobs], .36, color='#aab3bd', label='R: no joint quiet constraint')
    ax[0].bar(x+.18, [fb[j]['latency'] for j in jobs], .36, color='#397bb5', label='F: joint quiet constraint')
    ax[0].set_xticks(x, [f'Customer {j}' for j in jobs])
    ax[0].set_ylabel('Release-to-completion time (s)')
    ax[0].set_ylim(0, 740)
    ax[0].set_title('(a) Same four customers and selected routes', loc='left', fontsize=10)
    ax[0].legend(loc='upper left', fontsize=8, frameon=False)
    quiet = [w['metrics']['minimum_quiet_lower_seconds'] for w in [rw, fw]]
    ax[1].bar(['R', 'F'], quiet, color=['#aab3bd', '#397bb5'], width=.55)
    for i, v in enumerate(quiet):
        ax[1].text(i, v+8, f'{v:g} s', ha='center', fontsize=10)
    ax[1].axhline(360, color='#b25450', linestyle='--', linewidth=1)
    ax[1].text(.02, 366, 'Required: 360 s', transform=ax[1].get_yaxis_transform(), ha='left', va='bottom', fontsize=8, color='#a24b48')
    ax[1].set_ylim(0, 465)
    ax[1].set_ylabel('Worst protected quiet lower bound (s)')
    ax[1].set_title('(b) Continuous quiet, protected 8 receivers', loc='left', fontsize=10)
    for a in ax:
        a.spines[['top', 'right']].set_visible(False)
        a.tick_params(labelsize=8)
    fig.text(.5, .02, 'Index 2; both time optima closed within 1 ms. Selected schedules are illustrative, not unique.', ha='center', fontsize=8)
    fig.subplots_adjust(left=.08, right=.985, top=.86, bottom=.19, wspace=.4)
    for ext in ['png', 'pdf']:
        fig.savefig(BASE/f'summary/first_positive_example.{ext}', dpi=240, bbox_inches='tight')
    plt.close(fig)
    lines = [
        '# I4首个登记正代价实例', '',
        '本图取全部结果中按原索引排列的首个正代价问题，不按效应大小筛选。它是机制说明，不替代116问题全表。', '',
        f"索引{r['index']}，{r['environment']}/{r['seed']}/{r['regime']}/{r['condition']}；相同{r['target']}位客户，保护点为原32点中的前8点。", '',
        f"R最优总完成时长区间为[{r['cumulative']['R']['lower']:.6f}, {r['cumulative']['R']['upper']:.6f}]秒，F为[{r['cumulative']['F']['lower']:.6f}, {r['cumulative']['F']['upper']:.6f}]秒；每单平均最优增加区间为[{r['cumulative']['delta']['mean_lower']:.6f}, {r['cumulative']['delta']['mean_upper']:.6f}]秒。", '',
        '|原客户ID|R出发时刻/秒|F出发时刻/秒|R完成时长/秒|F完成时长/秒|',
        '|---|---:|---:|---:|---:|',
    ]
    lines += [f"|{j}|{rb[j]['departure']}|{fb[j]['departure']}|{rb[j]['latency']:.3f}|{fb[j]['latency']:.3f}|" for j in jobs]
    lines += ['', '这两份见证均选原路线0，客户6和10的出发时刻各后移300秒，其余两位不变。总飞行时长相同，累计声能仅有浮点量级差异；最不利受保护接收点的连续安静下界由285秒提高至385秒。这个例子说明噪声时序与累计声能是不同维度。它不证明其他最优排程必须由这两位客户承担等待，也不证明电能、烦扰或健康效果。', '',
        '图中的完成时长从释放到服务完成，仍满足原硬时间窗，不表示逾期。安静指标覆盖任意900秒窗口；周期边界按原稳态模型核验。两边全局最优指固定候选池和保守离散模型内、登记数值容差下的求解界。', '',
        '脚本为求解后展示工具；不改变任何冻结源、输入、调用或分类。', '',
        '![首个正代价实例](summary/first_positive_example.png)', '']
    (BASE/'FIRST_POSITIVE_EXAMPLE.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    main()

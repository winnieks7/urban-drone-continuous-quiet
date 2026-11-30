"""Update current research pointers after completed results and reviews only."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent.parent
PROJECT = ROOT.parent.parent


def main():
    summary = json.loads((BASE / 'summary/summary.json').read_text())
    version = json.loads((BASE / 'report_version.json').read_text())['version']
    claim = json.loads((BASE / 'claim_verdict.json').read_text())
    assert claim['claim_supported'] in ['yes', 'partial', 'no']
    assert (ROOT / 'refine-logs/CITY_SOUND_PRESOLVE_FINAL_REVIEW.md').exists()
    assert json.loads((BASE / 'source_consistency.json').read_text())['all_passed']
    now = datetime.now(timezone.utc).isoformat()
    methods = {r['algorithm']: r for r in summary['method_summary'] if r['condition'] == 'all'}
    a, b = methods['plain'], methods['reduced_bound']
    report = f'refine-logs/CITY_SOUND_PRESOLVE_RESULTS_{version}.md'
    lead = (
        f"固定270问题两臂共540次调用全部完成。原模型容量认证{a['capacity_certified']}/270，"
        f"增强方法{b['capacity_certified']}/270；容量间隙总和{a['remaining_gap_sum']}→{b['remaining_gap_sum']}。"
        f"另行合并全部历史有效证据后，{summary['pooled_capacity_certified']}容量认证、{summary['pooled_unresolved']}未决。"
        f"结论复核为{claim['claim_supported']}（same-family provisional）；"
        "仅支持固定已见场景中的计算改善，组件贡献、未见实例泛化和新颖性仍待检验。"
    )
    changed = []

    def backup(p):
        if p.exists():
            q = p.with_name(p.stem + f'_before_presolve_{version}' + p.suffix)
            assert not q.exists()
            shutil.copyfile(p, q)
            changed.append(q)

    def write(p, content):
        p.write_text(content)
        changed.append(p)

    p = ROOT / 'refine-logs/EXPERIMENT_TRACKER.md'
    old = p.read_text()
    backup(p)
    text = f'''# 当前实验执行状态

2026-09-27：连续安静约束的精确预处理与可行下界阶段完成。

{lead}

| 项目 | 状态 | 证据 |
|---|---|---|
| 固定两臂实验 | 完成 | 270问题×2方法；原始、构造和最终方案独立重构核验 |
| 正确性门禁 | 通过 | 24穷举设置、1146可行组合、1200滑窗检查及专门回归 |
| 方法成绩与科学合并 | 分开报告 | 方法不借对方/历史结果；科学容量统一复用有效证据 |
| 计算改善 | {claim['claim_supported']} | 同一六种已见需求，保留全部退化、持平和限时结果 |
| 组件归因/未见实例 | 待执行 | 见后续消融计划；本阶段没有追加性能求解 |
| 居民福祉与城市传播 | 未验证 | 无人机贡献声能模型，不作健康、烦恼或实际城市声学结论 |
| 查新与投稿就绪 | 尚未闭合 | 最近邻完整数学模型待核查，计算改善不等同原创性或录用承诺 |

[完整结果](CITY_SOUND_PRESOLVE_RESULTS.md)、[结论评议](CITY_SOUND_PRESOLVE_CLAIMS.md)、[后续消融计划](CITY_SOUND_PRESOLVE_ABLATION_PLAN.md)。

## 此前阶段记录（保留）

''' + old
    write(p, text)
    write(ROOT / f'refine-logs/EXPERIMENT_TRACKER_{version}.md', text)
    p = ROOT / 'refine-logs/EXPERIMENT_RESULTS.md'
    backup(p)
    write(p, f'''# 当前实验结果入口

最新阶段：[连续安静约束的精确预处理与可行下界](CITY_SOUND_PRESOLVE_RESULTS.md)。

{lead}

历史：[覆盖与周期运营](CITY_SOUND_COVERAGE_RESULTS.md)、[配对空间稳健性](CITY_SOUND_ROBUSTNESS_RESULTS.md)、[城区声学先导](CITY_SOUND_PILOT_RESULTS.md)。全部不利、退化、未决及原始结果保留。

[执行状态](EXPERIMENT_TRACKER.md)。
''')
    for p in [ROOT / 'idea-stage/IDEA_REPORT.md', ROOT.parent / 'publication_selection/idea-stage/IDEA_REPORT.md']:
        old = p.read_text().replace('> 当前进展', '> 历史进展', 1)
        backup(p)
        link = os.path.relpath(ROOT / 'refine-logs/CITY_SOUND_PRESOLVE_RESULTS.md', p.parent)
        write(p, f'> 当前进展（2026-09-27精确预处理）：{lead} 见[完整报告]({link})。\n\n历史阶段记录如下。\n\n' + old)
    for p, content in [
        (ROOT / 'idea-stage/docs/research_contract.md', f'\n2026-09-27精确预处理：CITY_SOUND_PRESOLVE_PLAN.md全部执行。{lead} 方法配对结果与跨方法/历史证据合并的容量表严格分开，保持全部先前阴性结果。\n'),
        (ROOT / 'EXPERIMENT_LOG.md', f'\n## city_sound_exact_presolve — {now}\n\n{lead}\n\n- 完整报告：{report}\n- 复现：city_acoustic/presolve/README.md\n- 方案、全部需求、配对退化及限时全部保留。方法预算扣除预处理/贪心，实际端到端调用用时另报；非精确同墙钟实验。\n- 本阶段没有追加种子、延时求解或选择性重跑；组件消融和未见实例是下一阶段。\n'),
        (ROOT / 'refine-logs/EXPERIMENT_PLAN.md', '\n\n## 后续登记：精确预处理的组件消融与未见实例\n\n540次两臂实验完成后，按CITY_SOUND_PRESOLVE_ABLATION_PLAN.md准备后续阶段。该文件仅是后续计划，本阶段没有运行任何附加性能实验；执行前须完成具体配置冻结、代码复核和小例正确性门禁。\n'),
    ]:
        with p.open('a') as f:
            f.write(content)
        changed.append(p)
    status = dict(
        timestamp=now, version=version, phase='city_sound_exact_presolve', state='complete',
        method_calls=540, paired_problems=270, cases=30, independent_demand_seeds=6,
        plain_capacity_certified=a['capacity_certified'], enhanced_capacity_certified=b['capacity_certified'],
        pooled_capacity_certified=summary['pooled_capacity_certified'], pooled_unresolved=summary['pooled_unresolved'],
        all_returned_and_pooled_checked=True, claim_supported=claim['claim_supported'],
        review_independence='same-family', acceptance_status='provisional', submission_ready=False,
        general_algorithm_advantage_supported=False, report=report,
    )
    for p in [BASE / 'STAGE_STATUS.json', ROOT / 'city_acoustic/STAGE_STATUS.json']:
        write(p, json.dumps(status, indent=2) + '\n')
    p = ROOT / 'city_acoustic/stage_events.jsonl'
    with p.open('a') as f:
        f.write(json.dumps(status) + '\n')
    changed.append(p)
    with (BASE / 'IMPLEMENTATION_LOG.md').open('a') as f:
        f.write(f'\nFinalized {now}: {lead}\n')
    for name in ['CODE_REVIEW', 'FINAL_REVIEW', 'CLAIMS', 'ABLATION_PLAN']:
        p = ROOT / f'refine-logs/CITY_SOUND_PRESOLVE_{name}.md'
        if p.exists():
            q = p.with_name(f'CITY_SOUND_PRESOLVE_{name}_{version}.md')
            shutil.copyfile(p, q)
            changed.extend([p, q])
    files = {p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('ARTIFACT_INVENTORY')}
    files.update(changed)
    files.update(ROOT / 'city_acoustic' / n for n in ['solve_city.py', 'check_city.py', 'prepare_options.py'])
    files.update((ROOT / 'refine-logs').glob('CITY_SOUND_PRESOLVE*.md'))
    files.update((ROOT / '.aris/traces/result-to-claim').rglob('*'))
    files.update((ROOT / '.aris/traces/ablation-planner').rglob('*'))
    files.update((ROOT / '.aris/traces/experiment-bridge/2026-09-27_presolve_final').rglob('*'))
    for p in [ROOT / 'findings.md', ROOT / '.aris/meta/events.jsonl']:
        if p.exists():
            files.add(p)
    files = {p for p in files if p.is_file()}
    entries = [dict(path=os.path.relpath(p, ROOT), bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)]
    inv = BASE / f'ARTIFACT_INVENTORY_{version}.json'
    inv.write_text(json.dumps(dict(timestamp=now, files=len(entries), total_bytes=sum(e['bytes'] for e in entries), artifacts=entries), indent=2) + '\n')
    for manifest, relative_root in [(ROOT / 'MANIFEST.md', ROOT), (ROOT.parent / 'MANIFEST.md', ROOT.parent), (PROJECT / 'MANIFEST.md', PROJECT)]:
        with manifest.open('a') as f:
            for p in sorted(files | {inv}):
                f.write(f'| {now} | experiment-bridge | {os.path.relpath(p, relative_root)} | city-exact-presolve | 540次两臂完整比较；全部场景保留；当前散列见inventory |\n')
    print(json.dumps(dict(version=version, files=len(entries), inventory=str(inv)), ensure_ascii=False))


if __name__ == '__main__':
    main()

"""Post-freeze administrative publication, separate from frozen experiment code."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, os, shutil

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent.parent


def main():
    s = json.loads((BASE/'summary/summary.json').read_text())
    c = s['views']['cumulative']
    claim = json.loads((BASE/'claim_verdict.json').read_text())
    assert s['problems'] == 116 and s['calls'] == 232 and s['checks'] == 696
    assert json.loads((BASE/'queue_state.json').read_text())['status'] == 'complete'
    assert json.loads((BASE/'local_evidence_check.json').read_text())['passed']
    assert (BASE/'FINAL_REVIEW.md').exists()
    assert claim['claim_supported'] in ['yes', 'partial', 'no']
    frozen = json.loads((BASE/'frozen_hashes.json').read_text())
    for p, h in frozen.items():
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest() == h, p
    (BASE/'source_consistency.json').write_text(json.dumps(dict(
        all_passed=True, files=len(frozen), checked=list(frozen)), indent=2)+'\n')
    v = json.loads((BASE/'report_version.json').read_text())['version']
    now = datetime.now(timezone.utc).isoformat()
    lead = (
        f"I4对全部116个已证实可完整保留的非空客户集合完成232次配对时间优化。"
        f"相同客户、候选池及非安静约束下，累计证据为{c['positive']}个正时间代价、"
        f"{c['numerical_zero']}个数值零（每问题总时长≤1毫秒）、{c['unresolved']}个未决；"
        f"{c['both_closed']}个问题两臂时间区间闭合。696份可行性/指标检查通过，"
        f"1392条原订单及766条同客户身份完整。其余64个原问题保留在180问题背景表。"
        f"主张评议{claim['claim_supported']}、same-family provisional；不代表真实居民效应或一般算法优势。")
    changed = []

    def publish(p, body):
        if p.exists():
            backup = p.with_name(p.stem+f'_before_time_cost_{v}'+p.suffix)
            assert not backup.exists()
            shutil.copyfile(p, backup)
            changed.append(backup)
        versioned = p.with_name(p.stem+f'_{v}'+p.suffix)
        assert not versioned.exists()
        versioned.write_text(body)
        shutil.copyfile(versioned, p)
        changed.extend([versioned, p])

    p = ROOT/'refine-logs/EXPERIMENT_TRACKER.md'
    old = p.read_text()
    publish(p, f'''# 当前实验状态：I4同客户最低时间成本完成

{lead}

|阶段|状态|说明|
|---|---|---|
|预登记/小例/代码复核|通过|冻结30项源/输入/参照；首组检查后再启动全批|
|完整队列|完成|每臂一次10秒名义预算、最多2 worker，无事后加时|
|数据核验|通过|共享池重建、界换算、三视图、身份及见证成本复算|
|主张评议|{claim['claim_supported']}|模型内条件结论；正式完整性审计仍缺|
|外部有效性|未完成|城市传播、真实需求与居民效应尚未验证|
|投稿准备|尚未就绪|后续优先近邻完整模型与外部验证设计|

[结果](CITY_SOUND_TIME_COST_RESULTS.md)、[主张评议](CITY_SOUND_TIME_COST_CLAIMS.md)、[登记](CITY_SOUND_TIME_COST_PLAN.md)。

## 历史记录（保留）

'''+old)
    publish(ROOT/'refine-logs/EXPERIMENT_RESULTS.md', f'''# 当前结果入口

最新：[I4同客户最低时间成本](CITY_SOUND_TIME_COST_RESULTS.md)。

{lead}

[主张评议](CITY_SOUND_TIME_COST_CLAIMS.md)、[最终核验](CITY_SOUND_TIME_COST_FINAL_REVIEW.md)。

历史：[I3固定客户](CITY_SOUND_FIXED_CUSTOMERS_RESULTS.md)、[I2容量界](CITY_SOUND_BOUND_CLOSURE_RESULTS.md)、[I1联合约束](CITY_SOUND_INTERACTION_RESULTS.md)。I2历史表不回写；I3 index81的完整客户可行见证另外确定完整F容量为7。
''')
    for p in [ROOT/'idea-stage/IDEA_REPORT.md', ROOT.parent/'publication_selection/idea-stage/IDEA_REPORT.md']:
        old = p.read_text().replace('> 当前进展', '> 历史进展', 1)
        link = os.path.relpath(ROOT/'refine-logs/CITY_SOUND_TIME_COST_RESULTS.md', p.parent)
        publish(p, f'> 当前进展（I4同客户时间成本）：{lead} 见[报告]({link})。\n\n'+old)
    for p, body in [
        (ROOT/'EXPERIMENT_LOG.md', f'\n## city_sound_time_cost — {now}\n\n{lead}\n\n复现见city_acoustic/time_cost/README.md；全部正、数值零、未决、较差及不完整incumbent保留。\n'),
        (ROOT/'idea-stage/docs/research_contract.md', f'\n\nI4完成：{lead} 时间差由合法上下界给出，不以两个可行见证直接相减代替最优差值；只针对I3已可行的指定客户集合。\n'),
        (ROOT/'refine-logs/EXPERIMENT_PLAN.md', f'\n\n## I4执行状态\n\nCITY_SOUND_TIME_COST_PLAN.md全部116配对、232次调用完成。{lead} 没有对未决追加预算、改阈值或删除结果。\n'),
    ]:
        with p.open('a') as f:
            f.write(body)
        changed.append(p)
    status = dict(timestamp=now, version=v, phase='city_sound_time_cost', state='complete',
        reference_pairs=180, conditional_pairs=116, new_calls=232,
        positive=c['positive'], numerical_zero=c['numerical_zero'], unresolved=c['unresolved'],
        both_time_closed=c['both_closed'], checks=696, offered_rows=1392, committed_rows=766,
        claim_supported=claim['claim_supported'], review_independence='same-family',
        acceptance_status='provisional', integrity_status='unavailable', submission_ready=False,
        external_city_validation_run=False, secondary_cost_optimization_run=True,
        report='refine-logs/CITY_SOUND_TIME_COST_RESULTS.md')
    for p in [BASE/'STAGE_STATUS.json', ROOT/'city_acoustic/STAGE_STATUS.json']:
        p.write_text(json.dumps(status, indent=2)+'\n')
        changed.append(p)
    for p in [ROOT/'city_acoustic/stage_events.jsonl', ROOT/'.aris/meta/events.jsonl']:
        with p.open('a') as f:
            f.write(json.dumps(status)+'\n')
        changed.append(p)
    with (BASE/'IMPLEMENTATION_LOG.md').open('a') as f:
        f.write(f'\nFinalized {now}: {lead}\nFrozen consistency: {len(frozen)} matches. Finalizer is post-freeze administrative output.\n')
    for name in ['CODE_REVIEW', 'FINAL_REVIEW', 'CLAIMS']:
        p = ROOT/f'refine-logs/CITY_SOUND_TIME_COST_{name}.md'
        q = p.with_name(f'CITY_SOUND_TIME_COST_{name}_{v}.md')
        shutil.copyfile(BASE/f'{name}.md', q)
        shutil.copyfile(q, p)
        changed.extend([p, q])
    p = ROOT/'refine-logs/CITY_SOUND_TIME_COST_PLAN.md'
    q = p.with_name(f'CITY_SOUND_TIME_COST_PLAN_{v}.md')
    shutil.copyfile(p, q)
    changed.append(q)
    files = {p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts
             and not p.name.startswith('ARTIFACT_INVENTORY')}
    files.update(changed)
    files.update((ROOT/'refine-logs').glob('CITY_SOUND_TIME_COST*.md'))
    files.add(ROOT/'findings.md')
    for group in ['experiment-bridge', 'result-to-claim']:
        files.update(p for p in (ROOT/f'.aris/traces/{group}/20260928_time_cost').rglob('*') if p.is_file())
    entries = [dict(path=os.path.relpath(p, ROOT), bytes=p.stat().st_size,
        sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)]
    inv = BASE/f'ARTIFACT_INVENTORY_{v}.json'
    inv.write_text(json.dumps(dict(timestamp=now, files=len(entries),
        total_bytes=sum(e['bytes'] for e in entries), artifacts=entries), indent=2)+'\n')
    for manifest, relative in [(ROOT/'MANIFEST.md', ROOT), (ROOT.parent/'MANIFEST.md', ROOT.parent),
                               (ROOT.parent.parent/'MANIFEST.md', ROOT.parent.parent)]:
        with manifest.open('a') as f:
            for p in sorted(files | {inv}):
                f.write(f'| {now} | experiment-bridge/result-to-claim | {os.path.relpath(p, relative)} | city-time-cost | 116同客户配对；232固定预算，三视图完整保留 |\n')
    print(json.dumps(dict(version=v, files=len(entries), inventory=str(inv)), ensure_ascii=False))


if __name__ == '__main__':
    main()

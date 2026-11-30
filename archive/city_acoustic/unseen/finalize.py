"""Update current pointers after complete U1 data and fresh semantic review."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,os,shutil
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent;PROJECT=ROOT.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());claim=json.loads((BASE/'claim_verdict.json').read_text())
    v=json.loads((BASE/'report_version.json').read_text())['version'];now=datetime.now(timezone.utc).isoformat()
    assert s['records']==540 and claim['claim_supported'] in ['yes','partial','no']
    assert json.loads((BASE/'source_consistency.json').read_text())['all_passed']
    assert json.loads((BASE/'local_evidence_check.json').read_text())['passed']
    assert (BASE/'FINAL_REVIEW.md').exists() and (BASE/'NOVELTY_REVIEW.md').exists()
    methods={r['algorithm']:r for r in s['method_summary'] if r['condition']=='all'};a,b=methods['C0_plain'],methods['C3_full']
    lead=f"同城新需求801–806的540次调用全部完成：C0/C3各270问题，认证{a['capacity_certified']}→{b['capacity_certified']}，容量间隙总和{a['gap_sum']}→{b['gap_sum']}，预登记判定{s['replication_classification']}。{s['checks']}份方案独立重构核验通过，保留{s['offered_rows']}条接拒需求及全部阴性/退化/持平/限时结果。主张判决{claim['claim_supported']}，同模型家族复核、暂定。该六种子现已用于验证；不代表跨城市泛化或居民福祉验证。"
    changed=[]
    def write(p,t):p.write_text(t);changed.append(p)
    def backup(p):
        if p.exists():
            q=p.with_name(p.stem+f'_before_unseen_{v}'+p.suffix);assert not q.exists();shutil.copyfile(p,q);changed.append(q)
    p=ROOT/'refine-logs/EXPERIMENT_TRACKER.md';old=p.read_text();backup(p)
    write(p,f'''# 当前实验状态：U1同城新需求验证完成

{lead}

|阶段|状态|说明|
|---|---|---|
|输入重建/24小例/代码审查|通过|旧需求/路线精确重建；48小例求解；性能代码不变|
|同城新需求验证|完成|270问题×两方法，30案例，2本地worker|
|结果主张评议|{claim['claim_supported']}|见评议文件；原始、持平和退化记录完整|
|801–806种子|已使用|不得用于新的未见验证声明|
|近期查新|有界核查完成|结论与全文取得范围见查新报告；不等于穷尽查新|
|投稿准备|证据尚未闭合|城市传播、居民有效性、外部泛化与最近邻完整模型仍按报告界定|

[实验结果](CITY_SOUND_UNSEEN_RESULTS.md)、[主张评议](CITY_SOUND_UNSEEN_CLAIMS.md)、[查新](CITY_SOUND_UNSEEN_NOVELTY.md)、[预登记](CITY_SOUND_UNSEEN_PLAN.md)。

## 历史阶段记录（保留）

'''+old)
    write(ROOT/f'refine-logs/EXPERIMENT_TRACKER_{v}.md',p.read_text())
    p=ROOT/'refine-logs/EXPERIMENT_RESULTS.md';backup(p)
    write(p,f'''# 当前实验结果入口

最新：[同城新需求验证](CITY_SOUND_UNSEEN_RESULTS.md)。

{lead}

[主张评议](CITY_SOUND_UNSEEN_CLAIMS.md)、[近期查新](CITY_SOUND_UNSEEN_NOVELTY.md)、[执行状态](EXPERIMENT_TRACKER.md)。

历史：[四臂组件消融](CITY_SOUND_ABLATION_RESULTS.md)、[两臂预处理](CITY_SOUND_PRESOLVE_RESULTS.md)、[覆盖与周期运营](CITY_SOUND_COVERAGE_RESULTS.md)、[空间稳健性](CITY_SOUND_ROBUSTNESS_RESULTS.md)。各批端点分开，无择优池化。
''')
    for p in [ROOT/'idea-stage/IDEA_REPORT.md',ROOT.parent/'publication_selection/idea-stage/IDEA_REPORT.md']:
        old=p.read_text().replace('> 当前进展','> 历史进展',1);backup(p)
        link=os.path.relpath(ROOT/'refine-logs/CITY_SOUND_UNSEEN_RESULTS.md',p.parent)
        write(p,f'> 当前进展（U1同城新需求）：{lead} 见[完整报告]({link})。\n\n'+old)
    for p,t in [(ROOT/'EXPERIMENT_LOG.md',f'\n## city_sound_unseen — {now}\n\n{lead}\n\n复现：city_acoustic/unseen/README.md。10秒名义solver预算、2workers、native threads1/presolveon。新输入同一生成分布，目的地自然重合8个；旧需求和旧路线精确重建后再生成。无调参、延时重试或选择性重跑。\n'),
      (ROOT/'idea-stage/docs/research_contract.md',f'\nU1完成：{lead} 连续安静是运营指标，非健康/福祉因果主张。近邻模型与可核查差异见CITY_SOUND_UNSEEN_NOVELTY.md。\n'),
      (ROOT/'refine-logs/EXPERIMENT_PLAN.md','\n\n## U1执行状态\n\nCITY_SOUND_UNSEEN_PLAN.md全量540调用已完成。801–806已经使用。预算扫描、24订单、额外城市、扩充路线与A1/A2本轮未执行；不得写成已完成。\n')]:
        with p.open('a') as f:f.write(t)
        changed.append(p)
    status=dict(timestamp=now,version=v,phase='city_sound_unseen',state='complete',method_calls=540,paired_problems=270,cases=30,independent_demand_seeds=6,checks=s['checks'],offered_rows=s['offered_rows'],claim_supported=claim['claim_supported'],replication_classification=s['replication_classification'],review_independence='same-family',acceptance_status='provisional',integrity_status='unavailable',submission_ready=False,unseen_validation_run=True,consumed_validation_seeds=list(range(801,807)),report='refine-logs/CITY_SOUND_UNSEEN_RESULTS.md')
    for p in [BASE/'STAGE_STATUS.json',ROOT/'city_acoustic/STAGE_STATUS.json']:write(p,json.dumps(status,indent=2)+'\n')
    for p in [ROOT/'city_acoustic/stage_events.jsonl',ROOT/'.aris/meta/events.jsonl']:
        with p.open('a') as f:f.write(json.dumps(status)+'\n')
        changed.append(p)
    with (BASE/'IMPLEMENTATION_LOG.md').open('a') as f:f.write(f'\nFinalized {now}: {lead}\n')
    for name in ['CODE_REVIEW','FINAL_REVIEW','CLAIMS','PLAN','NOVELTY']:
        p=ROOT/f'refine-logs/CITY_SOUND_UNSEEN_{name}.md'
        if p.exists():q=p.with_name(f'CITY_SOUND_UNSEEN_{name}_{v}.md');shutil.copyfile(p,q);changed.extend([p,q])
    files={p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('ARTIFACT_INVENTORY')}
    files.update(changed);files.update((ROOT/'refine-logs').glob('CITY_SOUND_UNSEEN*.md'))
    for group in ['experiment-bridge','result-to-claim','novelty-check']:
        files.update(p for p in (ROOT/f'.aris/traces/{group}/20260927_unseen').rglob('*') if p.is_file())
    files.add(ROOT/'findings.md')
    entries=[dict(path=os.path.relpath(p,ROOT),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)]
    inv=BASE/f'ARTIFACT_INVENTORY_{v}.json';write(inv,json.dumps(dict(timestamp=now,files=len(entries),total_bytes=sum(e['bytes'] for e in entries),artifacts=entries),indent=2)+'\n')
    for manifest,relative in [(ROOT/'MANIFEST.md',ROOT),(ROOT.parent/'MANIFEST.md',ROOT.parent),(PROJECT/'MANIFEST.md',PROJECT)]:
        with manifest.open('a') as f:
            for p in sorted(files|{inv}):f.write(f'| {now} | experiment-bridge | {os.path.relpath(p,relative)} | city-unseen | 540调用、全部退化与同城边界；散列见inventory |\n')
    print(json.dumps(dict(version=v,files=len(entries),inventory=str(inv)),ensure_ascii=False))

if __name__=='__main__':main()

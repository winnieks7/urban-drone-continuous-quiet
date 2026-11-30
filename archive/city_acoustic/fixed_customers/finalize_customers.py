"""Post-run administrative publication; never changes frozen experiment sources."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());c=s['views']['cumulative']
    claim=json.loads((BASE/'claim_verdict.json').read_text())
    assert s['problems']==180 and s['new_calls']==120
    assert json.loads((BASE/'local_evidence_check.json').read_text())['passed']
    assert (BASE/'FINAL_REVIEW.md').exists() and claim['claim_supported'] in ['yes','partial','no']
    frozen=json.loads((BASE/'frozen_hashes.json').read_text())
    for p,h in frozen.items():assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    (BASE/'source_consistency.json').write_text(json.dumps(dict(all_passed=True,files=len(frozen),checked=list(frozen)),indent=2)+'\n')
    v=json.loads((BASE/'report_version.json').read_text())['version'];now=datetime.now(timezone.utc).isoformat()
    lead=f"I3保留全部180个原始R客户集合，对120个原填充安静违规方案各完成一次10秒名义预算。累计证据为{c['empty']}个空集、{c['already_compliant']}个原已合格、{c['repaired']}个调整后完整保留、{c['cannot_preserve_all']}个不能完整保留、{c['unresolved']}个未决。{s['checks']}份检查通过，2160条原订单身份完整。同客户次指标为可行见证成本，不是全局最优代价；主张评议{claim['claim_supported']}、same-family provisional。"
    changed=[]
    def write(p,text):p.write_text(text);changed.append(p)
    def publish(p,text):
        if p.exists():
            q=p.with_name(p.stem+f'_before_fixed_customers_{v}'+p.suffix)
            assert not q.exists();shutil.copyfile(p,q);changed.append(q)
        q=p.with_name(p.stem+f'_{v}'+p.suffix);q.write_text(text);changed.append(q)
        shutil.copyfile(q,p);changed.append(p)
    p=ROOT/'refine-logs/EXPERIMENT_TRACKER.md';old=p.read_text()
    publish(p,f'''# 当前实验状态：I3固定客户修复完成

{lead}

|阶段|状态|说明|
|---|---|---|
|登记/小例/代码复核|通过|CSV/JSON种子类型阻塞在求解前修复|
|完整队列|完成|180个原集合，120次统一预算，旧F和R结果不改|
|数据核验|通过|身份、三视图区间、几何/资源、同客户成本复算|
|主张评议|{claim['claim_supported']}|正式完整性审计与现实验证仍缺|
|次目标最优修复|未执行|本批仅保留数目标与可行见证成本|
|投稿准备|尚未就绪|继续按缩窄主张补充相关工作与外部有效性|

[结果](CITY_SOUND_FIXED_CUSTOMERS_RESULTS.md)、[主张评议](CITY_SOUND_FIXED_CUSTOMERS_CLAIMS.md)、[登记](CITY_SOUND_FIXED_CUSTOMERS_PLAN.md)。

## 历史记录（保留）

'''+old)
    publish(ROOT/'refine-logs/EXPERIMENT_RESULTS.md',f'''# 当前结果入口

最新：[I3固定客户修复](CITY_SOUND_FIXED_CUSTOMERS_RESULTS.md)。

{lead}

[主张评议](CITY_SOUND_FIXED_CUSTOMERS_CLAIMS.md)、[最终核验](CITY_SOUND_FIXED_CUSTOMERS_FINAL_REVIEW.md)。

历史：[I2容量界补充](CITY_SOUND_BOUND_CLOSURE_RESULTS.md)、[I1组合对照](CITY_SOUND_INTERACTION_RESULTS.md)、[U1同城新需求](CITY_SOUND_UNSEEN_RESULTS.md)。I2历史表22/135/23不回写；I3新见证另外使index81的完整F容量确定为7。一般不能把受限上界当完整F上界，合法受限见证则也是完整F下界，见LOGIC_CLARIFICATION.md。
''')
    for p in [ROOT/'idea-stage/IDEA_REPORT.md',ROOT.parent/'publication_selection/idea-stage/IDEA_REPORT.md']:
        old=p.read_text().replace('> 当前进展','> 历史进展',1)
        link=os.path.relpath(ROOT/'refine-logs/CITY_SOUND_FIXED_CUSTOMERS_RESULTS.md',p.parent)
        publish(p,f'> 当前进展（I3固定客户）：{lead} 见[报告]({link})。\n\n'+old)
    for p,body in [
      (ROOT/'EXPERIMENT_LOG.md',f'\n## city_sound_fixed_customers — {now}\n\n{lead}\n\n复现见city_acoustic/fixed_customers/README.md；求解前旧证据、新单次与累计证据分别保存。\n'),
      (ROOT/'idea-stage/docs/research_contract.md',f'\n\nI3完成：{lead} 结论针对指定原R客户集合，不能推及所有R最优基线。I2历史表不回写；I3的index81完整保留7位客户达到R上界，因而也确定该例完整F=7，此例外单独记录。\n'),
      (ROOT/'refine-logs/EXPERIMENT_PLAN.md',f'\n\n## I3执行状态\n\nCITY_SOUND_FIXED_CUSTOMERS_PLAN.md全部180个问题、120次新调用完成。{lead} 次目标优化/消融/额外城市未在本批执行。\n')]:
        with p.open('a') as f:f.write(body)
        changed.append(p)
    status=dict(timestamp=now,version=v,phase='city_sound_fixed_customers',state='complete',
                reference_pairs=180,new_calls=120,**{k:c[k] for k in ['empty','already_compliant','repaired','cannot_preserve_all','unresolved']},
                checks=s['checks'],offered_rows=2160,committed_rows=1200,
                claim_supported=claim['claim_supported'],review_independence='same-family',acceptance_status='provisional',
                integrity_status='unavailable',submission_ready=False,unseen_validation_run=False,
                secondary_cost_optimization_run=False,report='refine-logs/CITY_SOUND_FIXED_CUSTOMERS_RESULTS.md')
    for p in [BASE/'STAGE_STATUS.json',ROOT/'city_acoustic/STAGE_STATUS.json']:write(p,json.dumps(status,indent=2)+'\n')
    for p in [ROOT/'city_acoustic/stage_events.jsonl',ROOT/'.aris/meta/events.jsonl']:
        with p.open('a') as f:f.write(json.dumps(status)+'\n')
        changed.append(p)
    with (BASE/'IMPLEMENTATION_LOG.md').open('a') as f:f.write(f'\nFinalized {now}: {lead}\nFrozen source/input/reference consistency: {len(frozen)} matches. Finalizer is post-freeze administrative output.\n')
    for name in ['CODE_REVIEW','FINAL_REVIEW','CLAIMS']:
        p=ROOT/f'refine-logs/CITY_SOUND_FIXED_CUSTOMERS_{name}.md'
        q=p.with_name(f'CITY_SOUND_FIXED_CUSTOMERS_{name}_{v}.md')
        shutil.copyfile(BASE/f'{name}.md',q);shutil.copyfile(q,p);changed.extend([p,q])
    p=ROOT/'refine-logs/CITY_SOUND_FIXED_CUSTOMERS_PLAN.md'
    q=p.with_name(f'CITY_SOUND_FIXED_CUSTOMERS_PLAN_{v}.md');shutil.copyfile(p,q);changed.append(q)
    files={p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('ARTIFACT_INVENTORY')}
    files.update(changed);files.update((ROOT/'refine-logs').glob('CITY_SOUND_FIXED_CUSTOMERS*.md'));files.add(ROOT/'findings.md')
    for group in ['experiment-bridge','result-to-claim']:
        files.update(p for p in (ROOT/f'.aris/traces/{group}/20260928_fixed_customers').rglob('*') if p.is_file())
    entries=[dict(path=os.path.relpath(p,ROOT),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)]
    inv=BASE/f'ARTIFACT_INVENTORY_{v}.json'
    inv.write_text(json.dumps(dict(timestamp=now,files=len(entries),total_bytes=sum(e['bytes'] for e in entries),artifacts=entries),indent=2)+'\n')
    for m,relative in [(ROOT/'MANIFEST.md',ROOT),(ROOT.parent/'MANIFEST.md',ROOT.parent),(ROOT.parent.parent/'MANIFEST.md',ROOT.parent.parent)]:
        with m.open('a') as f:
            for p in sorted(files|{inv}):f.write(f'| {now} | experiment-bridge/result-to-claim | {os.path.relpath(p,relative)} | city-fixed-customers | 180原接单集合；120固定预算，三视图与同客户成本 |\n')
    print(json.dumps(dict(version=v,files=len(entries),inventory=str(inv)),ensure_ascii=False))

if __name__=='__main__':main()

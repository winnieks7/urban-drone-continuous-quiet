"""Finalize current pointers only after all I1 reviews; preserve prior experiments."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent;PROJECT=ROOT.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());a=s['all'];claim=json.loads((BASE/'claim_verdict.json').read_text())
    assert claim['claim_supported'] in ['yes','partial','no']
    assert s['records']==180 and json.loads((BASE/'local_evidence_check.json').read_text())['passed']
    assert (BASE/'FINAL_REVIEW.md').exists()
    checked=[]
    for path,h in json.loads((BASE/'frozen_hashes.json').read_text()).items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==h,path;checked.append(path)
    (BASE/'source_consistency.json').write_text(json.dumps(dict(all_passed=True,files=len(checked),checked=checked),indent=2)+'\n')
    v=json.loads((BASE/'report_version.json').read_text())['version'];now=datetime.now(timezone.utc).isoformat();changed=[]
    lead=f"I1已见实例机制对照完成：180个同单航次合格选项的配对问题，{a['positive']}个认证正容量代价、{a['zero']}个认证零代价、{a['unresolved']}个未决；正例全部有限突发需求，西侧机队2/4设置。R全部容量闭合，712份方案核验和2160条订单身份检查通过。120零代价例中60个R方案不满足连续360秒保障，但存在同容量合格F方案。主张评议{claim['claim_supported']}，同家族暂定；不代表跨城市、真实居民福祉或通用算法创新。"
    def write(p,t):p.write_text(t);changed.append(p)
    def backup(p):
        if p.exists():
            q=p.with_name(p.stem+f'_before_interaction_{v}'+p.suffix);assert not q.exists();shutil.copyfile(p,q);changed.append(q)
    p=ROOT/'refine-logs/EXPERIMENT_TRACKER.md';old=p.read_text();backup(p)
    write(p,f'''# 当前实验状态：I1组合安静机制对照完成

{lead}

|阶段|状态|说明|
|---|---|---|
|预登记/微例/新鲜代码审阅|通过|16穷举设置，显式正例与分析性空集；未修改原solver|
|同选项集合模型对照|完成|180个R调用+180个复用U1 C3端点；30案例|
|核验与最终数据审阅|通过|原始、构造、复用F、raw MILP；全部零/未决保留|
|主张评议|{claim['claim_supported']}|同家族暂定，见独立判决|
|未决机制问题|49个|此外1个正例F界未闭合；补充求解另登记|
|投稿准备|尚未就绪|边界/同客户语义/近邻全文与应用真实性仍需按主张闭合|

[完整结果](CITY_SOUND_INTERACTION_RESULTS.md)、[主张评议](CITY_SOUND_INTERACTION_CLAIMS.md)、[预登记](CITY_SOUND_INTERACTION_PLAN.md)、[下一步说明](../city_acoustic/interaction/NEXT_STEP_NOTE.md)。

## 历史执行记录（保留）

'''+old)
    write(ROOT/f'refine-logs/EXPERIMENT_TRACKER_{v}.md',p.read_text())
    p=ROOT/'refine-logs/EXPERIMENT_RESULTS.md';backup(p);write(p,f'''# 当前实验结果入口

最新：[组合安静机制对照](CITY_SOUND_INTERACTION_RESULTS.md)。

{lead}

[主张评议](CITY_SOUND_INTERACTION_CLAIMS.md)、[最终核验](CITY_SOUND_INTERACTION_FINAL_REVIEW.md)、[执行状态](EXPERIMENT_TRACKER.md)。

历史：[U1同城新需求](CITY_SOUND_UNSEEN_RESULTS.md)、[四臂消融](CITY_SOUND_ABLATION_RESULTS.md)、[预处理](CITY_SOUND_PRESOLVE_RESULTS.md)、[覆盖](CITY_SOUND_COVERAGE_RESULTS.md)。端点按批次保存，不择优池化。
''')
    for p in [ROOT/'idea-stage/IDEA_REPORT.md',ROOT.parent/'publication_selection/idea-stage/IDEA_REPORT.md']:
        old=p.read_text().replace('> 当前进展','> 历史进展',1);backup(p);link=os.path.relpath(ROOT/'refine-logs/CITY_SOUND_INTERACTION_RESULTS.md',p.parent)
        write(p,f'> 当前进展（I1机制对照）：{lead} 见[报告]({link})。\n\n'+old)
    for p,text in [(ROOT/'EXPERIMENT_LOG.md',f'\n## city_sound_interaction — {now}\n\n{lead}\n\n完整流程见city_acoustic/interaction/README.md。先登记全部180，保留零/未决；F只复用U1 C3；无跨批加速主张。首版图标签修正有留档，数值未改。\n'),
                   (ROOT/'idea-stage/docs/research_contract.md',f'\n\nI1已完成：{lead} 只支持固定保守模型的存在性与条件性容量关系；同客户不变目前仅有展示例，普遍服务集合保持未经实验。\n'),
                   (ROOT/'refine-logs/EXPERIMENT_PLAN.md','\n\n## I1执行状态\n\nCITY_SOUND_INTERACTION_PLAN.md的180个R调用与180复用F配对已完成。50个F界未闭合，其中49机制未决；后续补充预算、同客户修复、参数/路线/跨城敏感性本轮未执行。\n')]:
        with p.open('a') as f:f.write(text)
        changed.append(p)
    status=dict(timestamp=now,version=v,phase='city_sound_interaction',state='complete',relaxed_calls=180,reused_full_endpoints=180,cases=30,positive=11,zero=120,unresolved=49,checks=712,offered_rows=2160,claim_supported=claim['claim_supported'],review_independence='same-family',acceptance_status='provisional',integrity_status='unavailable',submission_ready=False,unseen_validation_run=False,exploratory_seen_instances=True,report='refine-logs/CITY_SOUND_INTERACTION_RESULTS.md')
    for p in [BASE/'STAGE_STATUS.json',ROOT/'city_acoustic/STAGE_STATUS.json']:write(p,json.dumps(status,indent=2)+'\n')
    for p in [ROOT/'city_acoustic/stage_events.jsonl',ROOT/'.aris/meta/events.jsonl']:
        with p.open('a') as f:f.write(json.dumps(status)+'\n')
        changed.append(p)
    with (BASE/'IMPLEMENTATION_LOG.md').open('a') as f:f.write(f'\nFinalized {now}: {lead}\nSource/input/protocol consistency: {len(checked)} frozen entries passed. Generic evidence_check unavailable; local deterministic checks are not formal experiment-audit.\n')
    for name in ['CODE_REVIEW','FINAL_REVIEW','CLAIMS']:
        src=BASE/f'{name}.md';p=ROOT/f'refine-logs/CITY_SOUND_INTERACTION_{name}.md';shutil.copyfile(src,p);changed.append(p)
    for name in ['CODE_REVIEW','FINAL_REVIEW','CLAIMS','PLAN']:
        p=ROOT/f'refine-logs/CITY_SOUND_INTERACTION_{name}.md';q=p.with_name(f'CITY_SOUND_INTERACTION_{name}_{v}.md');shutil.copyfile(p,q);changed.append(q)
    files={p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('ARTIFACT_INVENTORY')}
    files.update(changed);files.update((ROOT/'refine-logs').glob('CITY_SOUND_INTERACTION*.md'))
    for group in ['experiment-bridge','result-to-claim']:
        files.update(p for p in (ROOT/f'.aris/traces/{group}/20260928_interaction').rglob('*') if p.is_file())
    files.add(ROOT/'findings.md')
    entries=[dict(path=os.path.relpath(p,ROOT),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)]
    inv=BASE/f'ARTIFACT_INVENTORY_{v}.json';inv.write_text(json.dumps(dict(timestamp=now,files=len(entries),total_bytes=sum(e['bytes'] for e in entries),artifacts=entries),indent=2)+'\n')
    for manifest,relative in [(ROOT/'MANIFEST.md',ROOT),(ROOT.parent/'MANIFEST.md',ROOT.parent),(PROJECT/'MANIFEST.md',PROJECT)]:
        with manifest.open('a') as f:
            for p in sorted(files|{inv}):f.write(f'| {now} | experiment-bridge/result-to-claim | {os.path.relpath(p,relative)} | city-interaction | 180配对；11正/120零/49未决；散列见inventory |\n')
    print(json.dumps(dict(version=v,files=len(entries),inventory=str(inv)),ensure_ascii=False))
if __name__=='__main__':main()

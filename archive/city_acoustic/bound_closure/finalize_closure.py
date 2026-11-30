"""Publish current I2 evidence pointers without replacing I1 artifacts."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent;PROJECT=ROOT.parent.parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text());a=s['views']['I2_cumulative'];claim=json.loads((BASE/'claim_verdict.json').read_text())
    assert claim['claim_supported'] in ['yes','partial','no']
    assert s['calls']==50 and json.loads((BASE/'local_evidence_check.json').read_text())['passed'] and (BASE/'FINAL_REVIEW.md').exists()
    checked=[]
    for p,h in json.loads((BASE/'frozen_hashes.json').read_text()).items():
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p;checked.append(p)
    (BASE/'source_consistency.json').write_text(json.dumps(dict(all_passed=True,files=len(checked),checked=checked),indent=2)+'\n')
    v=json.loads((BASE/'report_version.json').read_text())['version'];now=datetime.now(timezone.utc).isoformat();changed=[]
    lead=f"I2全部50个原未闭合F问题已各补充一次60秒名义预算。原I1保持11正/120零/49未决；累计知识区间得到{a['positive']}正/{a['zero']}零/{a['unresolved']}未决。新F60单次闭合{s['new_standalone_certified']}/50，累计闭合{s['newly_closed_cumulative']}/50，其中{s['newly_closed_logic_only']}个旧界仅靠模型包含关系即可闭合。{s['checks']}份本批方案核验通过；新600条和累计2160条订单记录完整。主张评议{claim['claim_supported']}，同家族暂定；不是新算法速度、未见验证或居民福利实证。"
    def write(p,text):p.write_text(text);changed.append(p)
    def backup(p):
        if p.exists():
            q=p.with_name(p.stem+f'_before_bound_closure_{v}'+p.suffix);assert not q.exists();shutil.copyfile(p,q);changed.append(q)
    p=ROOT/'refine-logs/EXPERIMENT_TRACKER.md';old=p.read_text();backup(p);write(p,f'''# 当前实验状态：I2容量界补充完成

{lead}

|阶段|状态|说明|
|---|---|---|
|预登记/小例/新鲜代码审查|通过|所有原50个未闭合F，不按效应方向筛选|
|统一预算补充|完成|50调用，{s['cases']}案例，原模型/C3代码不变；R不重跑|
|四视图汇总与核验|通过|I1、逻辑收紧、新单次、累计知识分别保存|
|主张评议|{claim['claim_supported']}|同家族暂定，证据范围见评议|
|剩余机制未决|{a['unresolved']}|本轮不自动递增预算，保留未决|
|同客户集合修复|尚未执行|设计说明已保存，需另登记|
|投稿准备|尚未就绪|模型边界、相关工作和应用实证依主张继续闭合|

[结果](CITY_SOUND_BOUND_CLOSURE_RESULTS.md)、[主张评议](CITY_SOUND_BOUND_CLOSURE_CLAIMS.md)、[预登记](CITY_SOUND_BOUND_CLOSURE_PLAN.md)、[下一步](../city_acoustic/bound_closure/NEXT_STEP_NOTE.md)。

## 历史记录（保留）

'''+old)
    write(ROOT/f'refine-logs/EXPERIMENT_TRACKER_{v}.md',p.read_text())
    p=ROOT/'refine-logs/EXPERIMENT_RESULTS.md';backup(p);write(p,f'''# 当前结果入口

最新：[I2容量界补充](CITY_SOUND_BOUND_CLOSURE_RESULTS.md)。

{lead}

[主张评议](CITY_SOUND_BOUND_CLOSURE_CLAIMS.md)、[最终检查](CITY_SOUND_BOUND_CLOSURE_FINAL_REVIEW.md)。

历史：[I1组合对照](CITY_SOUND_INTERACTION_RESULTS.md)、[U1同城新需求](CITY_SOUND_UNSEEN_RESULTS.md)、[四臂消融](CITY_SOUND_ABLATION_RESULTS.md)。原批次数字不回写；累计知识界按预登记标注来源。
''')
    for p in [ROOT/'idea-stage/IDEA_REPORT.md',ROOT.parent/'publication_selection/idea-stage/IDEA_REPORT.md']:
        old=p.read_text().replace('> 当前进展','> 历史进展',1);backup(p);link=os.path.relpath(ROOT/'refine-logs/CITY_SOUND_BOUND_CLOSURE_RESULTS.md',p.parent);write(p,f'> 当前进展（I2界补充）：{lead} 见[报告]({link})。\n\n'+old)
    for p,text in [(ROOT/'EXPERIMENT_LOG.md',f'\n## city_sound_bound_closure — {now}\n\n{lead}\n\n复现见city_acoustic/bound_closure/README.md。全部50次新原始端点及限时/退化保留，模型不变，非跨批速度实验。\n'),
       (ROOT/'idea-stage/docs/research_contract.md',f'\n\nI2完成：{lead} 累计区间是合法证据合取，非一个算法的返回。相同接单量不等于相同客户、相同延误或所有成本不变。\n'),
       (ROOT/'refine-logs/EXPERIMENT_PLAN.md',f'\n\n## I2执行状态\n\nCITY_SOUND_BOUND_CLOSURE_PLAN.md全部50调用完成，累计{a["positive"]}/{a["zero"]}/{a["unresolved"]}正/零/未决。固定客户集合、额外预算、更多路线/城市/声学参数未在本轮执行。\n')]:
        with p.open('a') as f:f.write(text)
        changed.append(p)
    status=dict(timestamp=now,version=v,phase='city_sound_bound_closure',state='complete',new_calls=50,reference_pairs=180,cases=s['cases'],positive=a['positive'],zero=a['zero'],unresolved=a['unresolved'],checks=s['checks'],new_offered_rows=600,cumulative_offered_rows=2160,claim_supported=claim['claim_supported'],review_independence='same-family',acceptance_status='provisional',integrity_status='unavailable',submission_ready=False,unseen_validation_run=False,exploratory_seen_instances=True,report='refine-logs/CITY_SOUND_BOUND_CLOSURE_RESULTS.md')
    for p in [BASE/'STAGE_STATUS.json',ROOT/'city_acoustic/STAGE_STATUS.json']:write(p,json.dumps(status,indent=2)+'\n')
    for p in [ROOT/'city_acoustic/stage_events.jsonl',ROOT/'.aris/meta/events.jsonl']:
        with p.open('a') as f:f.write(json.dumps(status)+'\n')
        changed.append(p)
    with (BASE/'IMPLEMENTATION_LOG.md').open('a') as f:f.write(f'\nFinalized {now}: {lead}\nFrozen consistency:{len(checked)} matches. Finalization/review admin files are postprocessing outputs, not frozen performance sources.\n')
    for name in ['CODE_REVIEW','FINAL_REVIEW','CLAIMS']:
        p=ROOT/f'refine-logs/CITY_SOUND_BOUND_CLOSURE_{name}.md';shutil.copyfile(BASE/f'{name}.md',p);changed.append(p)
    for name in ['CODE_REVIEW','FINAL_REVIEW','CLAIMS','PLAN']:
        p=ROOT/f'refine-logs/CITY_SOUND_BOUND_CLOSURE_{name}.md';q=p.with_name(f'CITY_SOUND_BOUND_CLOSURE_{name}_{v}.md');shutil.copyfile(p,q);changed.append(q)
    files={p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('ARTIFACT_INVENTORY')};files.update(changed);files.update((ROOT/'refine-logs').glob('CITY_SOUND_BOUND_CLOSURE*.md'));files.add(ROOT/'findings.md')
    for group in ['experiment-bridge','result-to-claim']:files.update(p for p in (ROOT/f'.aris/traces/{group}/20260928_bound_closure').rglob('*') if p.is_file())
    entries=[dict(path=os.path.relpath(p,ROOT),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)]
    inv=BASE/f'ARTIFACT_INVENTORY_{v}.json';inv.write_text(json.dumps(dict(timestamp=now,files=len(entries),total_bytes=sum(e['bytes'] for e in entries),artifacts=entries),indent=2)+'\n')
    for manifest,relative in [(ROOT/'MANIFEST.md',ROOT),(ROOT.parent/'MANIFEST.md',ROOT.parent),(PROJECT/'MANIFEST.md',PROJECT)]:
        with manifest.open('a') as f:
            for p in sorted(files|{inv}):f.write(f'| {now} | experiment-bridge/result-to-claim | {os.path.relpath(p,relative)} | city-bound-closure | 50补充调用；原批次保留，四视图见报告 |\n')
    print(json.dumps(dict(version=v,files=len(entries),inventory=str(inv)),ensure_ascii=False))
if __name__=='__main__':main()

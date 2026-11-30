"""Refresh current research pointers only after complete results and claim review."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,os,shutil
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent;PROJECT=ROOT.parent.parent


def main():
    s=json.loads((BASE/'summary/summary.json').read_text());claim=json.loads((BASE/'claim_verdict.json').read_text())
    version=json.loads((BASE/'report_version.json').read_text())['version'];now=datetime.now(timezone.utc).isoformat()
    assert s['records']==1080 and claim['claim_supported'] in ['yes','partial','no']
    assert json.loads((BASE/'source_consistency.json').read_text())['all_passed']
    assert (BASE/'FINAL_REVIEW.md').exists()
    methods={r['algorithm']:r for r in s['method_summary'] if r['condition']=='all'}
    lead='四臂1080次调用全部完成；认证数（各270问题）为'+ '、'.join(f"{a}={r['capacity_certified']}" for a,r in methods.items())+'；容量间隙总和为'+ '、'.join(f"{a}={r['gap_sum']}" for a,r in methods.items())+f"。独立重构核验{s['checks']}份方案，接拒需求{s['offered_rows']}条。结论判决{claim['claim_supported']}，同模型家族复核、暂定；全部阴性、退化、持平和限时记录保留。"
    changed=[]
    def write(p,text):p.write_text(text);changed.append(p)
    def backup(p):
        if p.exists():
            target=p.with_name(p.stem+f'_before_ablation_{version}'+p.suffix);assert not target.exists();shutil.copyfile(p,target);changed.append(target)
    p=ROOT/'refine-logs/EXPERIMENT_TRACKER.md';old=p.read_text();backup(p)
    write(p,f'''# 当前实验状态：四臂组件消融完成

2026-09-27。{lead}

|阶段|状态|说明|
|---|---|---|
|24设置×4小例门禁|通过|1146可行组合保留；实际开关及原生线程见证|
|同批次四臂实验|完成|270问题×4，30环境—种子案例，两个本地worker|
|结果与主张复核|{claim['claim_supported']}|具体结论和边界见报告/评议|
|未见801–806|尚未执行|沿用既有后续计划，运行前固定具体方法/代码|
|投稿准备|证据尚未闭合|近期文献完整模型、城市传播/居民有效性、外部泛化未验证|

[实验结果](CITY_SOUND_ABLATION_RESULTS.md)、[结论评议](CITY_SOUND_ABLATION_CLAIMS.md)、[登记范围](CITY_SOUND_ABLATION_EXECUTION_PLAN.md)。

## 历史阶段记录（保留）

'''+old)
    write(ROOT/f'refine-logs/EXPERIMENT_TRACKER_{version}.md',p.read_text())
    p=ROOT/'refine-logs/EXPERIMENT_RESULTS.md';backup(p)
    write(p,f'''# 当前实验结果入口

最新阶段：[连续安静约束四臂组件消融](CITY_SOUND_ABLATION_RESULTS.md)。

{lead}

[主张评议](CITY_SOUND_ABLATION_CLAIMS.md)、[执行状态](EXPERIMENT_TRACKER.md)。

历史：[两臂预处理](CITY_SOUND_PRESOLVE_RESULTS.md)、[覆盖与周期运营](CITY_SOUND_COVERAGE_RESULTS.md)、[空间稳健性](CITY_SOUND_ROBUSTNESS_RESULTS.md)。新四臂成绩没有使用历史/其他臂方案来提高自身成绩，也没有新增科学容量池化。
''')
    for p in [ROOT/'idea-stage/IDEA_REPORT.md',ROOT.parent/'publication_selection/idea-stage/IDEA_REPORT.md']:
        old=p.read_text().replace('> 当前进展','> 历史进展',1);backup(p)
        link=os.path.relpath(ROOT/'refine-logs/CITY_SOUND_ABLATION_RESULTS.md',p.parent)
        write(p,f'> 当前进展（2026-09-27四臂组件消融）：{lead} 见[完整报告]({link})。\n\n'+old)
    additions=[(ROOT/'EXPERIMENT_LOG.md',f'\n## city_sound_ablation — {now}\n\n{lead}\n\n复现：city_acoustic/ablation/README.md。10秒名义solver预算，扣除增强方法前处理；pipeline另记。固定原生线程1；历史auto线程端点不用于本轮成绩。全部1080调用，无延时重试、择优删除、未见追加或容量池化。\n'),
       (ROOT/'idea-stage/docs/research_contract.md',f'\n2026-09-27四臂消融：{lead} 结论范围限定固定已见实例；方法原创性与居民福祉尚不能据此主张。\n'),
       (ROOT/'refine-logs/EXPERIMENT_PLAN.md','\n\n## 四臂消融执行状态更新\n\nCITY_SOUND_ABLATION_EXECUTION_PLAN.md中的R0与C0–C3已全部完成，见CITY_SOUND_ABLATION_RESULTS.md。原消融计划中的未见801–806、预算扫描、额外自然替代与路线扩充仍未执行；不得把计划写成已完成。\n')]
    for p,text in additions:
        with p.open('a') as f:f.write(text)
        changed.append(p)
    status=dict(timestamp=now,version=version,phase='city_sound_ablation',state='complete',method_calls=1080,paired_problems=270,cases=30,
        independent_demand_seeds=6,checks=s['checks'],offered_rows=s['offered_rows'],claim_supported=claim['claim_supported'],
        review_independence='same-family',acceptance_status='provisional',submission_ready=False,unseen_validation_run=False,
        report='refine-logs/CITY_SOUND_ABLATION_RESULTS.md')
    for p in [BASE/'STAGE_STATUS.json',ROOT/'city_acoustic/STAGE_STATUS.json']:write(p,json.dumps(status,indent=2)+'\n')
    for p in [ROOT/'city_acoustic/stage_events.jsonl',ROOT/'.aris/meta/events.jsonl']:
        with p.open('a') as f:f.write(json.dumps(status)+'\n')
        changed.append(p)
    with (BASE/'IMPLEMENTATION_LOG.md').open('a') as f:f.write(f'\nFinalized {now}: {lead}\n')
    for name in ['CODE_REVIEW','FINAL_REVIEW','CLAIMS','EXECUTION_PLAN']:
        p=ROOT/f'refine-logs/CITY_SOUND_ABLATION_{name}.md'
        if p.exists():q=p.with_name(f'CITY_SOUND_ABLATION_{name}_{version}.md');shutil.copyfile(p,q);changed.extend([p,q])
    files={p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('ARTIFACT_INVENTORY')}
    files.update(changed);files.update((ROOT/'refine-logs').glob('CITY_SOUND_ABLATION*.md'))
    for folder in [ROOT/'.aris/traces/experiment-bridge/20260927_ablation',ROOT/'.aris/traces/result-to-claim/20260927_ablation']:
        files.update(p for p in folder.rglob('*') if p.is_file())
    files.add(ROOT/'findings.md');files.add(ROOT/'city_acoustic/solve_city.py')
    entries=[dict(path=os.path.relpath(p,ROOT),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)]
    inv=BASE/f'ARTIFACT_INVENTORY_{version}.json';write(inv,json.dumps(dict(timestamp=now,files=len(entries),total_bytes=sum(e['bytes'] for e in entries),artifacts=entries),indent=2)+'\n')
    for manifest,relative in [(ROOT/'MANIFEST.md',ROOT),(ROOT.parent/'MANIFEST.md',ROOT.parent),(PROJECT/'MANIFEST.md',PROJECT)]:
        with manifest.open('a') as f:
            for p in sorted(files|{inv}):f.write(f'| {now} | experiment-bridge | {os.path.relpath(p,relative)} | city-ablation | 1080调用与全部退化保留；当前散列见inventory |\n')
    print(json.dumps(dict(version=version,files=len(entries),inventory=str(inv)),ensure_ascii=False))

if __name__=='__main__':main()

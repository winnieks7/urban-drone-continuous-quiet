"""One-shot verification and archive of M4; existing archives remain immutable."""
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import json

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
OLD = [
    'city_acoustic/transfer/ARTIFACT_INVENTORY_20260928_220540.json',
    'manuscript/ARTIFACT_INVENTORY_20260929_085347.json',
    'city_acoustic/sensitivity/ARTIFACT_INVENTORY_20260929_131323.json',
    'manuscript_full/ARTIFACT_INVENTORY_20260929_164753.json',
    'manuscript_full/ARTIFACT_INVENTORY_APPLICATION_20260929.json',
    'manuscript_full/ARTIFACT_INVENTORY_OPERATIONAL_20260929.json',
    'scene_selection_20260930/INVENTORY.json',
    'city_acoustic/china_scene/INVENTORY.json',
    'city_acoustic/china_multidate/INVENTORY.json',
]


def read(p): return json.loads(p.read_text())
def save(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')


def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def main():
    assert not (BASE/'INVENTORY.json').exists(), 'Stage already archived'
    prior=[]
    for name in OLD:
        rows=read(ROOT/name)['artifacts']
        for row in rows:
            p=ROOT/row['path']
            assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
        prior.append(dict(inventory=name,entries=len(rows),unchanged=True))
    registration=read(BASE/'registration.json')
    for name,digest in registration['files'].items(): assert sha(ROOT/name)==digest,name
    evidence=read(BASE/'summary/evidence_hashes.json')
    for name,digest in evidence.items(): assert sha(BASE/name)==digest,name
    done=read(BASE/'runs/completion.json'); numeric=read(BASE/'summary/numeric_checks.json')
    summary=read(BASE/'summary/summary.json'); manuscript=read(BASE/'manuscript/MANUSCRIPT_CHECKS.json')
    assert done['passed'] and numeric['passed'] and manuscript['passed']
    assert done['groups']==numeric['groups']==summary['completed_groups']==36
    assert done['settings']==numeric['settings']==summary['protected_settings']==288
    assert done['actual_milp_calls']==numeric['actual_milp_calls']==summary['actual_milp_calls']==329
    with (BASE/'summary/all_settings.csv').open() as f: rows=list(csv.DictReader(f))
    assert len(rows)==len({(r['group'],r['q'],r['variant']) for r in rows})==288
    audit=read(BASE/'review/EXPERIMENT_AUDIT.json');claims=read(BASE/'review/CLAIMS_FROM_RESULTS.json')
    for r in [audit,claims]:
        assert r['review_independence']=='same-family' and r['acceptance_status']=='provisional'
    assert audit['integrity_status'] in ['pass','warn','fail']
    assert claims['claim_supported'] in ['yes','partial','no']
    traces=[]
    for skill,response in [('experiment-audit','001-review.response.md'),('result-to-claim','003-review.response.md')]:
        d=BASE/'.aris/traces'/skill/'2026-09-30_run01'
        assert read(d/'run.meta.json')['status']=='complete'
        assert (d/response).stat().st_size>100
        traces.append(dict(skill=skill,path=str(d.relative_to(BASE)),status='complete'))
    timestamp=datetime.now(timezone.utc).isoformat()
    checks=dict(passed=True,created_utc=timestamp,prior_archive_entries_unchanged=sum(r['entries'] for r in prior),
        prior_archives=prior,frozen_files_unchanged=len(registration['files']),raw_evidence_files_unchanged=len(evidence),
        groups=36,settings=288,actual_milp_calls=329,routes_reconstructed=done['routes_checked'],
        schedules_independently_checked=done['schedules_checked'],numeric_checks=numeric,manuscript_checks=manuscript,
        integrity_status=audit['integrity_status'],claim_supported=claims['claim_supported'],
        review_independence='same-family',acceptance_status='provisional',shared_reviewer_for_two_audits=True,
        reviews=traces,evaluation_type='simulation_only',
        scope='Numeric and file-integrity checks do not upgrade the separately recorded provisional semantic judgments.')
    save(BASE/'FINAL_CHECKS.json',checks)
    files=sorted(p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='INVENTORY.json')
    save(BASE/'INVENTORY.json',dict(stage='Shanghai fleet and source mitigation; English application manuscript',created_utc=timestamp,
        artifacts=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p)) for p in files]))
    heading='## Shanghai fleet and source interventions — 2026-09-30'
    entry=f'''\n\n{heading}

完成全部 36 组 × 四种配置 × 两种安静时长的固定承诺比较，共 288 个保护设置；329 次新 MILP、1,227 份调度检查通过。保留全部不利和未确定结果、原始与共同证据名义分类，并完成以上海为主要应用场景的新版英文工作稿。

- [完整结果]({BASE/'summary/RESULTS_ZH.md'})
- [现实意义与论文结论]({BASE/'summary/RESEARCH_FINDINGS_ZH.md'})
- [英文工作稿]({BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'})
- [上海补充材料]({BASE/'manuscript/SHANGHAI_SUPPLEMENT.md'})
- [历史城市完整结果]({BASE/'manuscript/LEGACY_RESULTS_SUPPLEMENT.md'})
- [审计]({BASE/'review/EXPERIMENT_AUDIT.md'})
- [主张判断]({BASE/'review/CLAIMS_FROM_RESULTS.md'})
- [最终检查]({BASE/'FINAL_CHECKS.json'})
- [全文件清单]({BASE/'INVENTORY.json'})
'''
    for parent in [ROOT,ROOT.parent,ROOT.parent.parent]:
        p=parent/'MANIFEST.md';existing=p.read_text() if p.exists() else '# Manifest\n'
        assert heading not in existing
        local=entry
        if parent==ROOT:
            local+='\n|时间 UTC|技能|文件|阶段|说明|\n|---|---|---|---|---|\n'
            for fp in files+[BASE/'INVENTORY.json']:
                local+=f'|{timestamp}|experiment-plan/experiment-audit/result-to-claim/nature-writing|{fp.relative_to(ROOT)}|M4-Shanghai|配对干预、完整结果与英文稿归档|\n'
        p.write_text(existing+local)
    print(json.dumps(dict(passed=True,prior_entries=checks['prior_archive_entries_unchanged'],archived_files=len(files),
        integrity_status=audit['integrity_status'],claim_supported=claims['claim_supported']),ensure_ascii=False,indent=2))


if __name__=='__main__': main()

"""Verify and index the completed Shanghai multi-date stage without changing evidence."""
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
]


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def main():
    # Finalization is deliberately one-shot; later amendments get a new archive.
    assert not (BASE / 'INVENTORY.json').exists(), 'Stage already archived'
    prior = []
    for name in OLD:
        rows = read(ROOT / name)['artifacts']
        for row in rows:
            p = ROOT / row['path']
            assert p.stat().st_size == row['bytes'], str(p)
            assert sha(p) == row['sha256'], str(p)
        prior.append(dict(inventory=name, entries=len(rows), unchanged=True))
    registration = read(BASE / 'registration.json')
    for name, digest in registration['files'].items():
        assert sha(ROOT / name) == digest, name
    evidence = read(BASE / 'summary/evidence_hashes.json')
    for name, digest in evidence.items():
        assert sha(BASE / name) == digest, name
    completion = read(BASE / 'runs/completion.json')
    numeric = read(BASE / 'summary/numeric_checks.json')
    summary = read(BASE / 'summary/summary.json')
    assert completion['passed'] and numeric['passed']
    assert completion['groups'] == numeric['groups_checked'] == summary['completed_groups'] == 36
    assert completion['settings'] == numeric['settings_checked'] == summary['settings'] == 216
    assert completion['actual_milp_calls'] == numeric['actual_milp_calls'] == summary['actual_milp_calls'] == 311
    with (BASE / 'summary/all_settings.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 216 and len({(r['group'], r['q'], r['receivers']) for r in rows}) == 216
    audit = read(BASE / 'review/EXPERIMENT_AUDIT.json')
    claims = read(BASE / 'review/CLAIMS_FROM_RESULTS.json')
    for r in (audit, claims):
        assert r['review_independence'] == 'same-family'
        assert r['acceptance_status'] == 'provisional'
    assert audit['integrity_status'] in ('pass', 'warn', 'fail')
    assert claims['claim_supported'] in ('yes', 'partial', 'no')
    trace_records = []
    for skill in ('experiment-audit', 'result-to-claim'):
        trace = BASE / '.aris/traces' / skill / '2026-09-30_run01'
        meta = read(trace / 'run.meta.json')
        assert meta['status'] == 'complete'
        assert (trace / '001-review.response.md').stat().st_size > 0
        trace_records.append(dict(skill=skill, path=str(trace.relative_to(BASE)), status='complete'))
    timestamp = datetime.now(timezone.utc).isoformat()
    checks = dict(
        passed=True, created_utc=timestamp,
        prior_archive_entries_unchanged=sum(x['entries'] for x in prior), prior_archives=prior,
        frozen_files_unchanged=len(registration['files']), raw_evidence_files_unchanged=len(evidence),
        groups=36, settings=216, actual_milp_calls=311,
        routes_reconstructed_per_group=completion['routes_checked'],
        schedules_independently_checked=completion['schedules_checked'],
        numeric_checks=numeric,
        integrity_status=audit['integrity_status'], claim_supported=claims['claim_supported'],
        review_independence='same-family', acceptance_status='provisional', reviews=trace_records,
        evaluation_type='simulation_only',
        scope='File integrity and numeric checks; semantic audit verdict is recorded separately and is not promoted by these checks.',
    )
    save(BASE / 'FINAL_CHECKS.json', checks)
    files = sorted(p for p in BASE.rglob('*') if p.is_file()
                   and '__pycache__' not in p.parts and p.name != 'INVENTORY.json')
    inventory = dict(stage='Shanghai multi-date paired urban simulation', created_utc=timestamp,
                     artifacts=[dict(path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=sha(p))
                                for p in files])
    save(BASE / 'INVENTORY.json', inventory)
    heading = '## Shanghai multi-date paired experiments — 2026-09-30'
    entry = f'''\n\n{heading}

完成上海 3 个片区、6 个新日期样本和 2 个站点布局的 36 组实验，共 216 个安静保护设置；311 次 MILP、1,077 份调度复核，完整保留零代价、客户损失与未确定结果。真实地图、地面快递时间节奏与合成目的地组成城市运营仿真。审阅记录与主张边界见下列报告。

- [完整实验结果]({BASE / 'summary/RESULTS_ZH.md'})
- [运营含义与后续工作]({BASE / 'summary/RESEARCH_FINDINGS_ZH.md'})
- [对比图]({BASE / 'summary/service_tradeoff.png'})
- [实验审计]({BASE / 'review/EXPERIMENT_AUDIT.md'})
- [结果与主张判断]({BASE / 'review/CLAIMS_FROM_RESULTS.md'})
- [完成状态与归档核对]({BASE / 'FINAL_CHECKS.json'})
- [文件清单和哈希]({BASE / 'INVENTORY.json'})
'''
    assert (BASE / 'summary/RESEARCH_FINDINGS_ZH.md').exists()
    for parent in (ROOT, ROOT.parent, ROOT.parent.parent):
        p = parent / 'MANIFEST.md'
        existing = p.read_text() if p.exists() else '# Manifest\n'
        assert heading not in existing, f'Manifest stage already exists: {p}'
        if parent == ROOT:
            entry_here = entry + '\n| 时间 UTC | 技能 | 文件 | 阶段 | 说明 |\n|---|---|---|---|---|\n'
            for pth in files + [BASE / 'INVENTORY.json']:
                entry_here += f"| {timestamp} | experiment-plan/experiment-audit/result-to-claim | {pth.relative_to(ROOT)} | M3-Shanghai | 完整多日期配对实验与审阅归档 |\n"
        else:
            entry_here = entry
        p.write_text(existing + entry_here)
    print(json.dumps(dict(passed=True, prior_archive_entries_unchanged=checks['prior_archive_entries_unchanged'],
                          archived_files=len(files), integrity_status=audit['integrity_status'],
                          claim_supported=claims['claim_supported']), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

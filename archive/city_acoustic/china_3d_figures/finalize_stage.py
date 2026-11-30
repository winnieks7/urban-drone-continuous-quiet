"""Verify source identity and figure delivery, then archive this separate stage once."""
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import json
import re

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
OLD=[
    'city_acoustic/transfer/ARTIFACT_INVENTORY_20260928_220540.json',
    'manuscript/ARTIFACT_INVENTORY_20260929_085347.json',
    'city_acoustic/sensitivity/ARTIFACT_INVENTORY_20260929_131323.json',
    'manuscript_full/ARTIFACT_INVENTORY_20260929_164753.json',
    'manuscript_full/ARTIFACT_INVENTORY_APPLICATION_20260929.json',
    'manuscript_full/ARTIFACT_INVENTORY_OPERATIONAL_20260929.json',
    'scene_selection_20260930/INVENTORY.json',
    'city_acoustic/china_scene/INVENTORY.json',
    'city_acoustic/china_multidate/INVENTORY.json',
    'city_acoustic/china_mitigation/INVENTORY.json',
]


def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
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
    for name,h in read(BASE/'INPUT_HASHES.json').items():
        assert sha(BASE.parent/name)==h,name
    data=read(BASE/'DATA_CHECKS.json')
    assert data['passed'] and data['same_spatial_routes'] and data['new_optimization_calls']==0
    csv_counts={}
    for name,expected in [('trajectory_segments',896),('schedule_times',12),('rolling_quiet',722)]:
        with (BASE/'source_data'/f'{name}.csv').open() as f:rows=list(csv.DictReader(f))
        assert len(rows)==expected
        csv_counts[name]=len(rows)
    manuscript=read(BASE/'qa/manuscript_checks.json')
    assert manuscript['passed']
    paper=(BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI_3D.md').read_text()
    old=(BASE.parent/'china_mitigation/manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
    assert paper.split('## Abstract\n')[1].split('## 1. Introduction')[0]==old.split('## Abstract\n')[1].split('## 1. Introduction')[0]
    for i in range(1,5):
        assert (BASE.parent/f'china_mitigation/manuscript/TABLE_{i}.md').read_text().strip() in paper
    assert re.findall(r'\\tag\{(\d+)\}',paper)==[str(i) for i in range(1,12)]
    local_links=0
    for p in [BASE/'README_ZH.md',*sorted((BASE/'manuscript').glob('*.md'))]:
        for name in re.findall(r'\]\((/[^)\n]+)\)',p.read_text()):
            assert Path(name).exists(),name
            local_links+=1
    visual=read(BASE/'qa/visual_review.json')
    assert visual['passed']
    figure_checks=[]
    for name in ['scene_3d','spacetime_comparison','all_scenes_3d']:
        for ext in ['pdf','svg','png']:
            assert (BASE/'figures'/f'{name}.{ext}').stat().st_size>1000
        t=read(BASE/'qa'/f'{name}.text-audit.json')
        c=read(BASE/'qa'/f'{name}.collision-audit.json')
        a=read(BASE/'qa'/f'{name}.alignment.json')
        assert t['auditable'] and t['below_minimum_count']==0
        assert c['auditable'] and c['summary']['fail']==0
        assert a['verdict'] in ['PASS','NOT APPLICABLE']
        assert next(x for x in visual['figures'] if x['name']==name)['visual_pass']
        figure_checks.append(dict(name=name,alignment=a['verdict'],minimum_text_pt=t['minimum_found_pt'],collision_verdict=c['verdict'],collision_warnings=c['summary']['warn'],manual_visual_review='PASS'))
    source=read(BASE/'qa/source_preflight.json')
    assert source['summary']['counts']['FAIL']==0
    for row in read(BASE/'qa/export_checks.json'):
        assert abs(row['width_mm']-183)<.001
    timestamp=datetime.now(timezone.utc).isoformat()
    final=dict(passed=True,created_utc=timestamp,prior_archives=prior,prior_archive_entries=sum(x['entries'] for x in prior),
        input_hashes_unchanged=True,csv_rows=csv_counts,manuscript=manuscript,local_links_checked=local_links,
        figures=figure_checks,source_preflight_failures=0,source_preflight_warnings_documented=True,new_optimization_calls=0,
        interpretation='Visualization and manuscript integration only; prior empirical results and evidence status unchanged.')
    save(BASE/'FINAL_CHECKS.json',final)
    files=[p for p in sorted(BASE.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and p.name!='.DS_Store']
    artifacts=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p)) for p in files]
    save(BASE/'INVENTORY.json',dict(stage='Shanghai 3D and space-time figures',created_utc=timestamp,artifacts=artifacts))
    heading='## Shanghai 3D scene and space–time figure integration — 2026-09-30'
    intro='完成三维场景、时空轨迹与全部上海片区立体图，整合新版英文正文及补充材料。图件保留原几何和调度，新增优化调用为 0；摘要及四张实验表保持不变。\n'
    links=f'\n- [英文正文]({BASE}/manuscript/FULL_MANUSCRIPT_SHANGHAI_3D.md)\n- [上海补充材料]({BASE}/manuscript/SHANGHAI_SUPPLEMENT_3D.md)\n- [图件与复现说明]({BASE}/README_ZH.md)\n- [完成检查]({BASE}/FINAL_CHECKS.json)\n- [归档清单]({BASE}/INVENTORY.json)\n'
    for p in [ROOT/'MANIFEST.md',ROOT.parent/'MANIFEST.md',ROOT.parents[1]/'MANIFEST.md']:
        assert heading not in p.read_text()
        with p.open('a') as f:
            f.write('\n\n'+heading+'\n\n'+intro+links)
            if p.parent==ROOT:
                f.write('\n|时间|工作流|文件|阶段|说明|\n|---|---|---|---|---|\n')
                for item in artifacts+[dict(path=str((BASE/'INVENTORY.json').relative_to(ROOT)))]:
                    f.write(f"|{timestamp}|nature-figure|{item['path']}|Shanghai-3D|原数据图件、质量检查与稿件整合|\n")
    for row in artifacts:
        assert sha(ROOT/row['path'])==row['sha256']
    print(json.dumps(dict(passed=True,archived_artifacts=len(artifacts),prior_archive_entries_unchanged=final['prior_archive_entries'],local_links_checked=local_links,figures=3,new_optimization_calls=0)))


if __name__=='__main__':main()

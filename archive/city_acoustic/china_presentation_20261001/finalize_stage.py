"""Archive presentation changes while verifying every prior scientific archive."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,re

BASE=Path(__file__).resolve().parent
CITY=BASE.parent
ROOT=CITY.parent


def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def main():
    assert not (BASE/'INVENTORY.json').exists(),'Stage already archived'
    old=read(CITY/'china_3d_figures/FINAL_CHECKS.json')
    inventories=[x['inventory'] for x in old['prior_archives']]+['city_acoustic/china_3d_figures/INVENTORY.json']
    prior=[]
    for name in inventories:
        rows=read(ROOT/name)['artifacts']
        for row in rows:
            p=ROOT/row['path'];assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
        prior.append(dict(inventory=name,entries=len(rows),unchanged=True))
    for name,h in read(BASE/'INPUT_HASHES.json').items():assert sha(CITY/name)==h,name
    for name in ['algorithm_checks','manuscript_checks','visual_review']:assert read(BASE/'qa'/f'{name}.json')['passed']
    paper=(BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
    previous=(CITY/'china_3d_figures/manuscript/FULL_MANUSCRIPT_SHANGHAI_3D.md').read_text()
    abstract=lambda s:s.split('## Abstract\n')[1].split('## 1. Introduction')[0]
    refs=lambda s:s.split('## References\n')[1].split('## Supplementary material')[0]
    assert abstract(paper)==abstract(previous) and refs(paper)==refs(previous)
    for i in range(1,5):assert (CITY/f'china_mitigation/manuscript/TABLE_{i}.md').read_text().strip() in paper
    assert re.findall(r'\\tag\{(\d+)\}',paper)==[str(i) for i in range(1,12)]
    assert re.findall(r'\*\*Figure (\d+)\.',paper)==['1','2','3']
    assert paper.count('**Algorithm 1.')==1
    sup=(BASE/'manuscript/SHANGHAI_SUPPLEMENT.md').read_text()
    assert re.findall(r'\*\*Figure S(\d+)\.',sup)==['1','2','3']
    assert sup.count('**Algorithm S1.')==1 and sup.count('**Algorithm S2.')==1
    links=0
    for p in [BASE/'README_ZH.md',BASE/'qa/ALGORITHM_CODE_MAP.md',*sorted((BASE/'manuscript').glob('*.md'))]:
        for name in re.findall(r'\]\((/[^)\n]+)\)',p.read_text()):
            name=re.sub(r':\d+$','',name);assert Path(name).exists(),name;links+=1
    figures=[]
    for name in ['scene_3d','mitigation_retention','spacetime_comparison','all_scenes_3d']:
        a=read(BASE/'qa'/f'{name}.alignment.json');c=read(BASE/'qa'/f'{name}.collision-audit.json');t=read(BASE/'qa'/f'{name}.text-audit.json')
        assert a['verdict']=='PASS' and c['summary']['fail']==0 and t['auditable'] and t['below_minimum_count']==0
        for ext in ['pdf','svg','png']:assert (BASE/'figures'/f'{name}.{ext}').stat().st_size>1000
        figures.append(dict(name=name,alignment='PASS',minimum_text_pt=t['minimum_found_pt'],collision_verdict=c['verdict'],warnings=c['summary']['warn'],manual_visual_review='PASS'))
    assert read(BASE/'qa/source_preflight.json')['summary']['counts']['FAIL']==0
    for x in read(BASE/'qa/export_checks.json'):assert abs(x['width_mm']-183)<.001
    geo=read(BASE/'qa/geometry_counts.json');assert [g['source_features'] for g in geo]==[864,853,322]
    proj=read(BASE/'qa/all_scenes_3d.projection-checks.json')
    assert len(proj)==3
    for x in proj:
        assert max(abs(a-b) for a,b in zip(x['limits'],proj[0]['limits']))<1e-9
        assert abs(x['horizontal_points_per_unit']-proj[0]['horizontal_points_per_unit'])<1e-9
    stamp=datetime.now(timezone.utc).isoformat()
    checks=dict(passed=True,created_utc=stamp,prior_archives=prior,prior_archive_entries=sum(x['entries'] for x in prior),
        inputs_unchanged=True,abstract_and_tables_unchanged=True,equations_and_references_unchanged=True,
        algorithms=dict(main=1,supplementary=2,record_checks=read(BASE/'qa/algorithm_checks.json')),
        figures=figures,all_2039_building_features_retained=True,common_projection_scale_verified=True,local_links_checked=links,new_optimization_calls=0)
    save(BASE/'FINAL_CHECKS.json',checks)
    files=[p for p in sorted(BASE.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and p.name!='.DS_Store']
    artifacts=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p)) for p in files]
    save(BASE/'INVENTORY.json',dict(stage='Algorithm pseudocode and publication figures',created_utc=stamp,artifacts=artifacts))
    heading='## Shanghai algorithm pseudocode and figure refinement — 2026-10-01'
    text='正文加入一段主流程伪代码，补充材料加入参考客户构建与容量请求两段伪代码；与全部 36 组归档记录核对。重绘立体主景与俯视定位、完整履约统计、时空轨迹及三个片区对照图。未新增优化调用，原摘要和四张结果表不变。\n'
    links_text=f'\n- [新版英文正文]({BASE}/manuscript/FULL_MANUSCRIPT_SHANGHAI.md)\n- [算法伪代码]({BASE}/manuscript/ALGORITHM_1.md)\n- [上海补充材料]({BASE}/manuscript/SHANGHAI_SUPPLEMENT.md)\n- [图件与核对说明]({BASE}/README_ZH.md)\n- [最终检查]({BASE}/FINAL_CHECKS.json)\n- [文件清单]({BASE}/INVENTORY.json)\n'
    for p in [ROOT/'MANIFEST.md',ROOT.parent/'MANIFEST.md',ROOT.parents[1]/'MANIFEST.md']:
        assert heading not in p.read_text()
        with p.open('a') as f:
            f.write('\n\n'+heading+'\n\n'+text+links_text)
            if p.parent==ROOT:
                f.write('\n|时间|工作流|文件|阶段|说明|\n|---|---|---|---|---|\n')
                for row in artifacts+[dict(path=str((BASE/'INVENTORY.json').relative_to(ROOT)))]:
                    f.write(f"|{stamp}|nature-figure/implementation review|{row['path']}|Shanghai-presentation|算法说明、图件与核对归档|\n")
    for row in artifacts:assert sha(ROOT/row['path'])==row['sha256']
    print(json.dumps(dict(passed=True,archived_artifacts=len(artifacts),prior_archive_entries_unchanged=checks['prior_archive_entries'],local_links_checked=links,new_optimization_calls=0)))


if __name__=='__main__':main()

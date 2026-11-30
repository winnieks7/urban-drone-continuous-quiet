"""Archive the district-map revision while preserving all earlier scientific records."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,re
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;ROOT=CITY.parent;OLD=CITY/'china_study_area_20261001'

def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def main():
    assert not (BASE/'INVENTORY.json').exists(),'Archived stage; do not overwrite'
    old=read(OLD/'FINAL_CHECKS.json');inventories=[x['inventory'] for x in old['prior_archives']]+['city_acoustic/china_study_area_20261001/INVENTORY.json']
    prior=[]
    for name in inventories:
        rows=read(ROOT/name)['artifacts']
        for r in rows:
            p=ROOT/r['path'];assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],str(p)
        prior.append(dict(inventory=name,entries=len(rows),unchanged=True))
    assert sum(r['entries'] for r in prior)==1301
    for name,h in read(BASE/'INPUT_HASHES.json').items():assert sha(CITY/name)==h,name
    for name,h in read(BASE/'SOURCE_PROVENANCE.json')['all_raw_files_sha256'].items():assert sha(BASE/'raw'/name)==h,name
    for name in ['district_geometry_checks','manuscript_checks','visual_review']:assert read(BASE/'qa'/f'{name}.json')['passed']
    geo=read(BASE/'qa/district_geometry_checks.json')
    assert geo['districts']==16 and geo['municipality_union_difference_within_figure_m2']<1
    assert not geo['pairwise_overlap_area_gt_0_001_m2']
    rows=read(BASE/'source_data/tile_district_intersections.json')
    assert [r['code'] for r in rows]==['L','M','H']
    assert {d['district'] for d in rows[0]['districts']}=={'Jiading','Putuo','Changning'}
    assert rows[0]['centre_district']=='Jiading' and not rows[0]['fully_inside_one_district']
    assert all(r['centre_district']=='Pudong New Area' and r['fully_inside_one_district'] for r in rows[1:])
    for r in rows:assert abs(sum(d['share'] for d in r['districts'])-1)<1e-9
    for name in ['ALGORITHM_1.md','ALGORITHM_SUPPLEMENT.md']:
        assert (BASE/'manuscript'/name).read_bytes()==(OLD/'manuscript'/name).read_bytes()
    paper=(BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text();sup=(BASE/'manuscript/SHANGHAI_SUPPLEMENT.md').read_text()
    previous=(OLD/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
    assert paper.split('## Abstract\n')[1].split('## 1. Introduction')[0]==previous.split('## Abstract\n')[1].split('## 1. Introduction')[0]
    assert paper.split('## References\n')[1].split('## Supplementary material')[0]==previous.split('## References\n')[1].split('## Supplementary material')[0]
    for i in range(1,5):assert (CITY/f'china_mitigation/manuscript/TABLE_{i}.md').read_text().strip() in paper
    assert re.findall(r'\\tag\{(\d+)\}',paper)==[str(i) for i in range(1,12)]
    assert re.findall(r'\*\*Figure (\d+)\.',paper)==['1','2','3','4']
    assert re.findall(r'\*\*Figure S(\d+)\.',sup)==['1','2','3']
    assert paper.count('**Algorithm 1.')==1 and sup.count('**Algorithm S1.')==1 and sup.count('**Algorithm S2.')==1
    assert 'GADM' not in paper and 'GADM' not in sup
    links=0
    for p in [BASE/'README_ZH.md',*sorted((BASE/'manuscript').glob('*.md'))]:
        for name in re.findall(r'\]\((/[^)\n]+)\)',p.read_text()):
            name=re.sub(r':\d+$','',name);assert Path(name).exists(),name;links+=1
    q=BASE/'qa';a=read(q/'study_area.alignment.json');c=read(q/'study_area.collision-audit.json');t=read(q/'study_area.text-audit.json')
    assert a['verdict']=='PASS' and c['summary']['fail']==0 and t['auditable'] and t['below_minimum_count']==0
    assert read(q/'source_preflight.json')['summary']['counts']['FAIL']==0
    exp=read(q/'export_checks.json');assert abs(exp['width_mm']-183)<.001 and abs(exp['height_mm']-124)<.001
    assert exp['image_count']==0 and exp['selectable_text_characters']>500 and exp['pdf_sha256']==sha(BASE/'figures/study_area.pdf')
    extent=read(q/'map_extents.json');old_extent=read(OLD/'qa/map_extents.json')
    assert extent['limits']==old_extent['limits']
    assert extent['complete_eligible_cells_city']==234 and extent['eligible_cells_intersecting_zoom']==185
    for r in read(q/'district_label_positions.json'):assert r['inside_own_district']
    for ext in ['pdf','svg','png']:assert (BASE/'figures'/f'study_area.{ext}').stat().st_size>1000
    stamp=datetime.now(timezone.utc).isoformat()
    checks=dict(passed=True,created_utc=stamp,prior_archives=prior,prior_archive_entries=sum(r['entries'] for r in prior),
        inputs_unchanged=True,source_download_hashes_verified=True,main_figures=4,supplementary_figures=3,
        original_algorithms_unchanged=True,original_experiment_geometry_unchanged=True,abstract_tables_equations_and_references_unchanged=True,
        map=dict(eligible_cells_city=234,cells_intersecting_zoom=185,selected_tiles=3,all_views_unchanged=True,districts=16,district_source='OpenStreetMap',source_timestamp=read(BASE/'raw/districts_metadata.json')['osm_base_timestamp'],tile_assignments=rows,municipality_union_difference_in_view_m2=geo['municipality_union_difference_within_figure_m2']),
        figure=dict(alignment='PASS',collision_verdict=c['verdict'],collision_failures=c['summary']['fail'],warnings=c['summary']['warn'],manual_visual_review='PASS',minimum_text_pt=t['minimum_found_pt'],width_mm=exp['width_mm'],height_mm=exp['height_mm'],fully_vector_pdf=True),
        local_links_checked=links,new_optimization_calls=0)
    save(BASE/'FINAL_CHECKS.json',checks)
    files=[p for p in sorted(BASE.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and p.name!='.DS_Store']
    artifacts=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p)) for p in files]
    save(BASE/'INVENTORY.json',dict(stage='Shanghai district boundaries and study-area refinement',created_utc=stamp,artifacts=artifacts))
    heading='## Shanghai district-boundary figure — 2026-10-01'
    prose='Figure 1 加入上海 16 区边界，采用已保存的 OSM 市界及区界快照，更新地理背景来源。核验 L 片区跨嘉定/普陀/长宁，M/H 位于浦东新区；完整保留 234 个候选网格和原始实验几何。正文仅更新地理说明与图件，未新增求解。\n'
    linktext=f'\n- [新版正文]({BASE}/manuscript/FULL_MANUSCRIPT_SHANGHAI.md)\n- [区界版 Figure 1 PDF]({BASE}/figures/study_area.pdf)\n- [上海补充材料]({BASE}/manuscript/SHANGHAI_SUPPLEMENT.md)\n- [区界与来源说明]({BASE}/README_ZH.md)\n- [最终检查]({BASE}/FINAL_CHECKS.json)\n- [文件清单]({BASE}/INVENTORY.json)\n'
    for p in [ROOT/'MANIFEST.md',ROOT.parent/'MANIFEST.md',ROOT.parents[1]/'MANIFEST.md']:
        assert heading not in p.read_text()
        with p.open('a') as f:
            f.write('\n\n'+heading+'\n\n'+prose+linktext)
            if p.parent==ROOT:
                f.write('\n|时间|工作流|文件|阶段|说明|\n|---|---|---|---|---|\n')
                for row in artifacts+[dict(path=str((BASE/'INVENTORY.json').relative_to(ROOT)))]:
                    f.write(f"|{stamp}|nature-figure / district map|{row['path']}|Shanghai-districts|区界、来源核验、正文与图件归档|\n")
    for r in artifacts:assert sha(ROOT/r['path'])==r['sha256']
    print(json.dumps(dict(passed=True,archived_artifacts=len(artifacts),prior_archive_entries_unchanged=checks['prior_archive_entries'],local_links_checked=links,new_optimization_calls=0)))
if __name__=='__main__':main()

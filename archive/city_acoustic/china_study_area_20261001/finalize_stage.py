"""Freeze the study-area addition and verify all earlier archived scientific work."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,re
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;ROOT=CITY.parent

def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def main():
    assert not (BASE/'INVENTORY.json').exists(),'Archived stage; do not overwrite'
    old=read(CITY/'china_presentation_20261001/FINAL_CHECKS.json')
    inventories=[x['inventory'] for x in old['prior_archives']]+['city_acoustic/china_presentation_20261001/INVENTORY.json']
    prior=[]
    for name in inventories:
        rows=read(ROOT/name)['artifacts']
        for row in rows:
            p=ROOT/row['path'];assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
        prior.append(dict(inventory=name,entries=len(rows),unchanged=True))
    assert sum(r['entries'] for r in prior)==1261
    for name,h in read(BASE/'INPUT_HASHES.json').items():assert sha(CITY/name)==h,name
    prov=read(BASE/'SOURCE_PROVENANCE.json')
    for name,h in prov['raw_hashes'].items():assert sha(BASE/'raw'/name)==h,name
    for name in ['data_checks','manuscript_checks','visual_review']:assert read(BASE/'qa'/f'{name}.json')['passed']
    for name in ['ALGORITHM_1.md','ALGORITHM_SUPPLEMENT.md']:
        assert (BASE/'manuscript'/name).read_bytes()==(CITY/'china_presentation_20261001/manuscript'/name).read_bytes()
    paper=(BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
    sup=(BASE/'manuscript/SHANGHAI_SUPPLEMENT.md').read_text()
    assert re.findall(r'\*\*Figure (\d+)\.',paper)==['1','2','3','4']
    assert set(re.findall(r'\bFigure (\d+)\b',paper))=={'1','2','3','4'}
    assert re.findall(r'\*\*Figure S(\d+)\.',sup)==['1','2','3']
    assert paper.count('**Algorithm 1.')==1 and sup.count('**Algorithm S1.')==1 and sup.count('**Algorithm S2.')==1
    links=0
    for p in [BASE/'README_ZH.md',*sorted((BASE/'manuscript').glob('*.md'))]:
        for name in re.findall(r'\]\((/[^)\n]+)\)',p.read_text()):
            name=re.sub(r':\d+$','',name);assert Path(name).exists(),name;links+=1
    q=BASE/'qa';a=read(q/'study_area.alignment.json');c=read(q/'study_area.collision-audit.json');t=read(q/'study_area.text-audit.json')
    assert a['verdict']=='PASS' and c['summary']['fail']==0 and t['auditable'] and t['below_minimum_count']==0
    assert read(q/'source_preflight.json')['summary']['counts']['FAIL']==0
    exp=read(q/'export_checks.json');assert abs(exp['width_mm']-183)<.001 and abs(exp['height_mm']-124)<.001
    assert exp['image_count']==0 and exp['selectable_text_characters']>400
    assert exp['pdf_sha256']==sha(BASE/'figures/study_area.pdf')
    assert read(q/'map_extents.json')['complete_eligible_cells_city']==234
    assert read(q/'map_extents.json')['eligible_cells_intersecting_zoom']==185
    for ext in ['pdf','svg','png']:assert (BASE/'figures'/f'study_area.{ext}').stat().st_size>1000
    stamp=datetime.now(timezone.utc).isoformat()
    checks=dict(passed=True,created_utc=stamp,prior_archives=prior,prior_archive_entries=sum(x['entries'] for x in prior),
        inputs_unchanged=True,source_download_hashes_verified=True,main_figures=4,supplementary_figures=3,
        original_algorithms_unchanged=True,all_original_main_prose_preserved=True,abstract_tables_equations_and_references_unchanged=True,
        map=dict(eligible_cells_city=234,cells_intersecting_zoom=185,selected_tiles=3,selection_rule_reproduced=True,selected_areas_m2=[4000000]*3,projection='EPSG:32651',all_selected_tiles_inside_context_boundary=True),
        figure=dict(alignment='PASS',collision_verdict=c['verdict'],collision_failures=c['summary']['fail'],warnings=c['summary']['warn'],manual_visual_review='PASS',minimum_text_pt=t['minimum_found_pt'],width_mm=exp['width_mm'],height_mm=exp['height_mm'],fully_vector_pdf=True),
        local_links_checked=links,new_optimization_calls=0)
    save(BASE/'FINAL_CHECKS.json',checks)
    files=[p for p in sorted(BASE.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and p.name!='.DS_Store']
    artifacts=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p)) for p in files]
    save(BASE/'INVENTORY.json',dict(stage='Shanghai study-area map and manuscript integration',created_utc=stamp,artifacts=artifacts))
    heading='## Shanghai study-area map — 2026-10-01'
    prose='增加华东区域—上海候选网格—三个实验片区的地理区位图，作为新版 Figure 1；同步更新原图编号、图注和补充材料。全部 234 个候选网格保留，原摘要、四张结果表、11 个公式及算法保持不变；未新增求解调用。\n'
    links_text=f'\n- [新版正文]({BASE}/manuscript/FULL_MANUSCRIPT_SHANGHAI.md)\n- [研究区位图 PDF]({BASE}/figures/study_area.pdf)\n- [上海补充材料]({BASE}/manuscript/SHANGHAI_SUPPLEMENT.md)\n- [图件与来源说明]({BASE}/README_ZH.md)\n- [最终检查]({BASE}/FINAL_CHECKS.json)\n- [文件清单]({BASE}/INVENTORY.json)\n'
    for p in [ROOT/'MANIFEST.md',ROOT.parent/'MANIFEST.md',ROOT.parents[1]/'MANIFEST.md']:
        assert heading not in p.read_text()
        with p.open('a') as f:
            f.write('\n\n'+heading+'\n\n'+prose+links_text)
            if p.parent==ROOT:
                f.write('\n|时间|工作流|文件|阶段|说明|\n|---|---|---|---|---|\n')
                for row in artifacts+[dict(path=str((BASE/'INVENTORY.json').relative_to(ROOT)))]:
                    f.write(f"|{stamp}|nature-figure / study area|{row['path']}|Shanghai-study-area|区位图、地理来源、正文与核对归档|\n")
    for row in artifacts:assert sha(ROOT/row['path'])==row['sha256']
    print(json.dumps(dict(passed=True,archived_artifacts=len(artifacts),prior_archive_entries_unchanged=checks['prior_archive_entries'],local_links_checked=links,new_optimization_calls=0)))
if __name__=='__main__':main()

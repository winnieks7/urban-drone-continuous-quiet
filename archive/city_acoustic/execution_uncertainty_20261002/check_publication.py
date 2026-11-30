"""Document and archive consistency for the completed perturbation study."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import csv,hashlib,json,re,math
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent;PREV=BASE.parent/'admission_mitigation_20261002'
def read(p):return json.loads(p.read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tables(text):return [m.group(0).strip() for m in re.finditer(r'^\|.*(?:\n\|.*)*',text,re.M)]
def main():
    s=read(BASE/'summary/summary.json');assert s['passed']
    reg=read(BASE/'registration.json')
    for name,h in reg['files'].items():assert digest(ROOT/name)==h,name
    for name,h in read(BASE/'summary/evidence_hashes.json').items():assert digest(BASE/name)==h,name
    rows=list(csv.DictReader((BASE/'summary/all_settings.csv').open()))
    fixed=list(csv.DictReader((BASE/'summary/fixed_execution.csv').open()))
    assert len(rows)==648 and len(fixed)==369
    for a in s['aggregates']:
        rr=[r for r in rows if int(r['q'])==a['q'] and r['scenario']==a['scenario']]
        ff=[f for f in fixed if int(f['q'])==a['q'] and f['scenario']==a['scenario']]
        c=Counter(r['classification'] for r in rr)
        assert len(rr)==36 and [c['full_retention'],c['cannot_preserve_all'],c['unresolved']]==[a['full'],a['excluded'],a['unresolved']]
        assert len(ff)==a['fixed_count'] and sum(f['all_pass']=='True' for f in ff)==a['fixed_all']
        assert sum(f['restored']=='True' for f in ff)==a['restored']
        assert a['fixed_all']+a['restored']+a['failed_excluded']+a['failed_unresolved']==len(ff)
    ceilings=list(csv.DictReader((BASE/'summary/source_budget_ceiling.csv').open()))
    assert len(ceilings)==36
    for r in ceilings:
        val=10*math.log10(float(r['absolute_exposure_budget'])/float(r['sum_individual_minimum_exposure']))
        assert abs(val-float(r['source_shift_ceiling_db']))<1e-12
    mainpath=BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md';supppath=BASE/'manuscript/UNCERTAINTY_SUPPLEMENT.md'
    m=mainpath.read_text();p=(PREV/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text();supp=supppath.read_text()
    assert not any(ord(c)<32 and c not in '\n\t' for c in m+supp)
    assert r'\frac{B_A}' in supp and r'\right)' in supp
    assert re.findall(r'^\*\*Figure (\d+)\.',m,re.M)==list(map(str,range(1,9)))
    assert re.findall(r'^\*\*Table (\d+)\.',m,re.M)==list(map(str,range(1,7)))
    assert tables(m)==tables(p)
    refs=lambda t:t.split('## References\n')[1].split('## Supplementary material and data')[0]
    assert refs(m)==refs(p) and len(re.findall(r'^\d+\. ',refs(m),re.M))==20
    assert re.findall(r'^\*\*Table (S\d+)\.',supp,re.M)==['S14','S15','S16']
    assert re.findall(r'^\*\*Figure (S\d+)\.',supp,re.M)==['S8','S9']
    names={'source02':'+0.2 dB','source1':'+1 dB','source3':'+3 dB',**{f'position{k}':f'P{k}' for k in [1,2,3]},**{f'joint{k}':f'+1 dB + P{k}' for k in [1,2,3]}}
    for a in s['aggregates']:
        row=[a['q'],names[a['scenario']],a['full'],a['excluded'],a['unresolved']]
        assert '|'+ '|'.join(map(str,row))+'|' in tables(supp)[0]
        row=[a['q'],names[a['scenario']],a['fixed_count'],a['fixed_quiet_continuous'],a['fixed_quiet_padded'],a['fixed_peak'],a['fixed_exposure'],a['fixed_all'],a['restored']]
        assert '|'+ '|'.join(map(str,row))+'|' in tables(supp)[1]
        iv='NA' if a['median_time_change_lower'] is None else f"[{math.floor(a['median_time_change_lower']*100)/100:.2f}, {math.ceil(a['median_time_change_upper']*100)/100:.2f}]"
        row=[a['q'],names[a['scenario']],a['time_pairs'],iv,a['restored'],a['restored_with_route_changes'],a['restored_with_only_departure_changes']]
        assert '|'+ '|'.join(map(str,row))+'|' in tables(supp)[2]
    links=0
    for path in [mainpath,supppath,BASE/'RESULTS_ZH.md',BASE/'SOURCE_DATA_INDEX.md']:
        for link in re.findall(r'\]\(([^)]+)\)',path.read_text()):
            if link.startswith('/'):
                assert Path(link).exists(),(path.name,link);links+=1
    long=[]
    for paragraph in m.split('## References')[0].split('\n\n'):
        if paragraph.startswith(('#','|','!','**Figure','**Table','```')):continue
        plain=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',paragraph)
        for sentence in re.split(r'(?<=[.!?])\s+',plain):
            if len(sentence.split())>30:long.append(sentence)
    assert not long,long
    abstract=m.split('## Abstract')[1].split('**Keywords:')[0];assert '—' not in abstract
    result=dict(passed=True,checked_utc=datetime.now(timezone.utc).isoformat(),settings=648,fixed_executions=369,
        main_figures=8,main_tables=6,old_tables_preserved=6,old_references_preserved=20,supplement_tables=3,
        supplemental_retention_rows_verified=18,supplemental_execution_rows_verified=18,supplemental_time_rows_verified=18,
        frozen_files_unchanged=len(reg['files']),local_links_resolved=links,source_budget_ceilings_checked=36,
        long_body_sentences=0,all_outcome_categories_included=True,manuscript_sha256=digest(mainpath),supplement_sha256=digest(supppath),
        scope='Internal numerical/document checks; solver dual bounds not independently proved; not external review')
    (BASE/'MANUSCRIPT_CHECKS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

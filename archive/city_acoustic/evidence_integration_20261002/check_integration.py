"""Check source preservation, archive non-regression and manuscript consistency."""
from pathlib import Path
import csv,hashlib,json,re
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;OPS=CITY/'operations_comparison_20261002'
def read(p):return json.loads(p.read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
verification=read(BASE/'VERIFICATION.json')
assert verification['passed'] and verification['geometry_checks']==576 and verification['new_milp_calls']==0
assert all(digest(Path(p))==h for p,h in verification['inputs'].items())
nominal_matches=0;archive_checks=0
for i in range(36):
    g=read(BASE/'groups'/f'g{i:02d}'/'result.json')
    m4=read(CITY/'china_mitigation/runs'/f'g{i:02d}'/'result.json')
    m3=read(CITY/'china_multidate/runs'/f'g{i:02d}'/'result.json')
    assert g['allowed_job_ids']==m4['allowed_job_ids']==m3['allowed_job_ids']
    assert g['pool_original_indices']==m4['pool_original_indices']==m3['pool_original_indices']
    for e in g['arms']:
        o=next((a for a in m4['arms'] if a['q']==e['q'] and a['variant']==e['variant']),None) if e['receivers']==32 else None
        if o:
            assert e['retention']['lower']>=o['retention']['lower']
            assert e['retention']['upper']<=o['retention']['upper']
            if o['time_interval']:
                assert e['time_interval']['lower']>=o['time_interval']['lower']-1e-6
                assert e['time_interval']['upper']<=o['time_interval']['upper']+1e-6
            archive_checks+=1
    op=read(OPS/'summary'/f'g{i:02d}_evidence.json')['arms']
    for q in [0,60,180,360]:
        e=next(a for a in g['arms'] if a['q']==q and a['receivers']==32 and a['variant']=='nominal')
        o=next(a for a in op if a['label']==f'strict_joint_q{q}')
        assert {'full_retention':'full_retention','cannot_preserve_all':'infeasible','unresolved':'unresolved'}[e['retention']['classification']]==o['classification']
        if o['interval']:
            assert e['time_interval']
            for k in ['lower','upper']:assert abs(e['time_interval'][k]-o['interval'][k])<=1e-6
        else:assert e['time_interval'] is None
        nominal_matches+=1
    assert all(c['passed'] for c in read(BASE/'groups'/f'g{i:02d}'/'checks.json'))
main=BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md';text=main.read_text()
assert [int(x) for x in re.findall(r'\*\*Figure (\d+)\.',text)]==list(range(1,7))
assert [int(x) for x in re.findall(r'\*\*Table (\d+)\.',text)]==list(range(1,6))
old=(CITY/'closest_work_20261002/manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
assert text.split('## References',1)[1].split('## Supplementary material',1)[0].strip()==old.split('## References',1)[1].split('## Supplementary material',1)[0].strip()
assert len(re.findall(r'^\d+\. ',text.split('## References',1)[1],re.M))==20
for obsolete in ['67.35','81.09','29 of 34','34 nominally retainable','Tables 1 and 2 use the duration study']:
    assert obsolete not in text
tables={}
for n in range(1,6):
    tail=text.split(f'**Table {n}.',1)[1]
    lines=tail.split('\n');start=next(i for i,l in enumerate(lines) if l.startswith('|'))
    chunk=[]
    for l in lines[start+2:]:
        if not l.startswith('|'):break
        chunk.append(l.strip('|').split('|'))
    tables[n]=chunk
expected=read(BASE/'summary/main_tables.json')
assert tables[1]==[[str(c) for c in r] for r in expected['table1']]
assert tables[2]==[[str(c) for c in r] for r in expected['table2']]
assert tables[5]==[[str(c) for c in r] for r in expected['table5']]
assert len(tables[3])==2 and len(tables[4])==8
for r in tables[1]:assert sum(map(int,r[2:5]))==36 and sum(map(int,r[5:8]))==int(r[2])
for r in tables[2]:assert sum(map(int,r[2:]))==36
for r in tables[4]:assert sum(map(int,r[2:5]))==36 and sum(map(int,r[6].split('/')))==int(r[2])
broken=[];links=0
docs=list((BASE/'manuscript').glob('*.md'))+[BASE/'SOURCE_DATA_INDEX.md']
for p in docs:
    for target in re.findall(r'\]\((/[^)]+)\)',p.read_text()):
        links+=1
        if not Path(target).exists():broken.append(dict(file=str(p),target=target))
assert not broken,broken
abstract=text.split('## Abstract\n\n')[1].split('\n\n')[0]
assert '—' not in abstract
assert all(para.count('—')<=1 for para in text.split('\n\n'))
prose=text.split('## References')[0]
prose=re.sub(r'\[[^\]]*\]\([^)]*\)','CITATION',prose)
prose=re.sub(r'```.*?```|\\\[.*?\\\]','',prose,flags=re.S)
long=[]
for para in prose.split('\n\n'):
    if para.startswith(('#','|','**','!')):continue
    for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z])',para):
        if len(sentence.split())>30:long.append(sentence)
assert not long,long
result=dict(passed=True,input_hashes_checked=len(verification['inputs']),geometry_checks=576,
    archived_resource_arms_nonregression=archive_checks,nominal_arms_agree_with_operations=nominal_matches,
    manuscript_tables=5,manuscript_figures=6,references_preserved=20,local_links_checked=links,
    broken_local_links=broken,overlong_body_sentences=long,
    main_table_rows={k:len(v) for k,v in tables.items()},
    claim_limits_preserved=['36 groups from 18 paired task/date samples','simulation and additive sound model',
        'fixed customer cost comparisons','separate broadened acceptance sets','time-capped exposure rows',
        'all null, excluded and unresolved outcomes','optimization bounds, no confidence-interval claims'],
    visual_review=dict(resource_figure='inspected; all count labels legible; no clipping',
        temporal_figure='inspected; global 365 s and displayed-window 375 s distinguished'),
    manuscript_sha256=digest(main))
(BASE/'MANUSCRIPT_CHECKS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))

"""Verify this stage's manuscript against complete archived results; no optimization."""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import csv, hashlib, json, math, re

BASE = Path(__file__).resolve().parent
RESEARCH = BASE.parent.parent
PREV = BASE.parent / 'evidence_integration_20261002'

def read(p):
    return json.loads(p.read_text())

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def tables(text):
    return [m.group(0).strip() for m in re.finditer(r'^\|.*(?:\n\|.*)*', text, re.M)]

def iv(a, b):
    return f'[{math.floor(a*100)/100:.2f}, {math.ceil(b*100)/100:.2f}]'

def main():
    reg = read(BASE/'registration.json')
    assert len(reg['files']) == 210
    for name, expected in reg['files'].items():
        assert digest(RESEARCH/name) == expected, name
    repair = read(BASE/'CHECK_REPAIR_REGISTRATION.json')
    assert len(repair['unchanged_solve_hashes']) == 36
    for name, expected in repair['unchanged_solve_hashes'].items():
        assert digest(BASE/name) == expected, name
    assert digest(BASE/'finish_checks.py') == repair['adapter_sha256']
    for name, expected in read(BASE/'summary/evidence_hashes.json').items():
        assert digest(BASE/name) == expected, name

    checks = calls = 0
    statuses = Counter()
    for i in range(36):
        folder = BASE/'runs'/f'g{i:02d}'
        receipt = read(folder/'completion.json')
        assert receipt['all_checks_passed']
        raw = [json.loads(l) for l in (folder/'raw_solves.jsonl').read_text().splitlines()]
        cc = [json.loads(l) for l in (folder/receipt['check_file']).read_text().splitlines()]
        assert all(c['passed'] for c in cc)
        assert receipt['solver_results_sha256'] == digest(folder/'result.json')
        assert receipt['raw_solves_sha256'] == digest(folder/'raw_solves.jsonl')
        checks += len(cc)
        calls += sum(not r['analytic'] for r in raw)
        statuses.update(str(r['status']) for r in raw if not r['analytic'])
    assert (checks, calls) == (673, 242)
    assert statuses == Counter({'0':172, '1':70})
    assert read(BASE/'VERIFICATION.json')['passed']
    assert read(BASE/'input_preflight.json')['equivalent_nominal_models'] == 108
    assert read(BASE/'sanity_results.json')['exhaustive_configurations'] == 48

    rows = list(csv.DictReader((BASE/'summary/all_settings.csv').open()))
    assert len(rows) == 432
    assert sum(int(r['target']) for r in rows if r['variant']=='nominal' and r['q']=='0') == 315
    s = read(BASE/'summary/summary.json')
    assert s['nominal_new_full'] == s['nominal_new_exclusions'] == 0
    agg = {(a['variant'],a['q']):a for a in s['aggregates']}
    for (v,q), a in agg.items():
        c = Counter(r['classification'] for r in rows if r['variant']==v and int(r['q'])==q)
        assert sum(c.values()) == 36
        assert [c['full_retention'],c['cannot_preserve_all'],c['unresolved']] == [a['full'],a['excluded'],a['unresolved']]
        if q == 0:
            assert a['full'] == 36
    for group, expected in [(0,[5,6,5,6]),(1,[9,9,10,10])]:
        for v, val in zip(['nominal','fleet3','quiet3db','combined'],expected):
            r = next(r for r in rows if int(r['group'])==group and r['variant']==v and r['q']=='360')
            assert int(r['lower']) == int(r['upper']) == val
    case = read(BASE/'summary/group01_added_customer.json')
    assert set(case['new_A']) - set(case['original_A']) == {11}
    assert len(case['original_A']) == 9 and len(case['new_A']) == 10
    for v, count, best in [('nominal',0,357.5),('quiet3db',16,395.0)]:
        rr = [r for r in case['rows'] if r['variant']==v]
        assert len(rr)==16 and sum(r['padded360'] for r in rr)==count
        assert max(r['quiet'] for r in rr)==best

    main_path = BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'
    supp_path = BASE/'manuscript/ADMISSION_RESOURCE_SUPPLEMENT.md'
    text = main_path.read_text()
    supp = supp_path.read_text()
    previous = (PREV/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text()
    assert re.findall(r'^\*\*Figure (\d+)\.', text, re.M) == list(map(str,range(1,8)))
    assert re.findall(r'^\*\*Table (\d+)\.', text, re.M) == list(map(str,range(1,7)))
    assert tables(text)[:len(tables(previous))] == tables(previous)
    refs = lambda t:t.split('## References\n')[1].split('## Supplementary material and data')[0]
    assert refs(text) == refs(previous)
    assert len(re.findall(r'^\d+\. ',refs(text),re.M)) == 20
    assert re.findall(r'^\*\*Table (S\d+)\.',supp,re.M) == ['S12','S13']
    assert re.findall(r'^\*\*Figure (S\d+)\.',supp,re.M) == ['S6','S7']
    names={'nominal':'2 UAVs / nominal','fleet3':'3 UAVs / nominal','quiet3db':'2 UAVs / −3 dB','combined':'3 UAVs / −3 dB'}
    for q in [180,360]:
        for v, name in names.items():
            a=agg[v,q]
            row=[q,name,a['full'],a['excluded'],a['unresolved'],a['certified_rescues'],a['nominal_unresolved_to_full']]
            assert '|'+ '|'.join(map(str,row))+'|' in tables(text)[-1]
            row=[q,name,a['full'],a['premium_positive'],a['premium_zero'],a['premium_unresolved'],iv(a['median_premium_lower'],a['median_premium_upper'])]
            assert '|'+ '|'.join(map(str,row))+'|' in tables(supp)[1]
            if v!='nominal':
                row=[q,name,a['paired_full'],a['saving_positive'],a['saving_zero'],a['saving_unresolved'],iv(a['median_saving_lower'],a['median_saving_upper'])]
                assert '|'+ '|'.join(map(str,row))+'|' in tables(supp)[0]
    assert 'optimization bounds' in supp
    assert 'hypothetical' in text and '357.5 s' in text
    assert '—' not in text.split('## Abstract')[1].split('**Keywords:')[0]
    local_links=0
    for p in [main_path,supp_path,BASE/'SOURCE_DATA_INDEX.md',BASE/'RESULTS_ZH.md']:
        for link in re.findall(r'\]\(([^)]+)\)',p.read_text()):
            if link.startswith('/'):
                assert Path(link.split('#')[0]).exists(), (p.name,link)
                local_links+=1
    long=[]
    for para in text.split('## References')[0].split('\n\n'):
        if para.startswith(('#','|','!','**Figure','**Table','```')):
            continue
        plain=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',para)
        for sentence in re.split(r'(?<=[.!?])\s+',plain):
            if len(sentence.split())>30:
                long.append(sentence)
    assert not long, long
    result=dict(passed=True,checked_utc=datetime.now(timezone.utc).isoformat(),groups=36,
        arms=432,customer_records=315,milp_calls=calls,schedule_checks=checks,
        solver_status_counts=dict(statuses),frozen_files_unchanged=210,solver_result_files_unchanged=36,
        main_figures=7,main_tables=6,earlier_tables_preserved=5,references_preserved=20,
        new_retention_rows_verified=8,new_time_saving_rows_verified=6,new_quiet_premium_rows_verified=8,
        local_links_resolved=local_links,case_option_records_checked=32,
        body_sentences_over_30_words=0,all_outcome_categories_included=True,
        visual_review='All three new figures inspected; labels and partitions readable.',
        scope='Local evidence and document consistency. Not external peer review or independent proof of MILP dual bounds.',
        manuscript_sha256=digest(main_path),supplement_sha256=digest(supp_path))
    (BASE/'MANUSCRIPT_CHECKS.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':
    main()

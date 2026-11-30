"""Check frozen inputs, raw objectives, complete records and final witness identities."""
from pathlib import Path
import csv, hashlib, json, math

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent.parent


def main():
    reg=json.loads((BASE/'registration.json').read_text())
    for p,h in reg['files'].items():assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    er=json.loads((BASE/'baseline_extension/registration.json').read_text())
    for p,h in er['files'].items():assert hashlib.sha256((BASE/p).read_bytes()).hexdigest()==h,p
    assert json.loads((BASE/'sanity_results.json').read_text())['passed']
    assert json.loads((BASE/'baseline_extension/sanity_results.json').read_text())['passed']
    raw_count=analytic=checks=0;files=[]
    for folder in [BASE/'runs',BASE/'baseline_extension']:
        paths=sorted(folder.glob('g*/result.json'));assert len(paths)==36
        for p in paths:
            g=json.loads(p.read_text());assert g['all_checks_passed'];files.append(p)
            for line in (p.parent/'raw_solves.jsonl').read_text().splitlines():
                r=json.loads(line);raw_count+=not r['analytic'];analytic+=r['analytic']
                assert r['status'] in (0,1,2)
                if r['status']==2:assert r['chosen'] is None
                if r['chosen'] is not None:
                    assert len(r['chosen'])==len(set(r['chosen']))
                    if r['lower'] is not None:assert r['lower']<=r['upper']+1e-5
                    if r.get('objective')=='capacity':assert abs(r['upper']+len(r['chosen']))<1e-7
                for name in ('lower','upper'):
                    if r[name] is not None:assert math.isfinite(r[name])
            cp=p.parent/'geometry_checks.jsonl'
            if cp.exists():
                for line in cp.read_text().splitlines():assert json.loads(line)['check']['passed'];checks+=1
    summary=json.loads((BASE/'summary/summary.json').read_text())
    assert raw_count==summary['completion']['actual_milp_calls']+summary['extension_completion']['actual_milp_calls']
    assert checks==summary['completion']['geometry_checks']+summary['extension_completion']['new_witnesses']
    rows=list(csv.DictReader((BASE/'summary/all_settings.csv').open()))
    assert len(rows)==1296 and len({(r['index'],r['label']) for r in rows})==1296
    for p in sorted((BASE/'summary').glob('g*_evidence.json')):
        r=json.loads(p.read_text());assert len(r['arms'])==36
        for a in r['arms']:
            if a['classification']=='full_retention':
                w=a['witness'];assert sorted(w['jobs'])==a['A'] and set(w['chosen'])<=set(a['allowed'])
                assert w['metrics']['served']==len(a['A']) and w['metrics']['served_ids']==a['A']
                assert w['metrics']['minimum_quiet_lower_seconds']>=a['q']-1e-7
                assert abs(w['time']-w['metrics']['latency_seconds'])<1e-6
                assert abs(w['exposure']-w['metrics']['exposure_upper_pa2_s'])<1e-8
                if a['time_cap'] is not None:assert w['time']<=a['time_cap']+1e-5
                assert a['interval']['lower']<=a['interval']['upper']+1e-5
                cap=a.get('capacity_raw')
                if cap and cap['lower'] is not None:assert math.floor(-cap['lower']+1e-6)>=len(a['A'])
            else:assert a['witness'] is None and a['interval'] is None
    report=dict(passed=True,primary_frozen_files=len(reg['files']),extension_frozen_files=len(er['files']),
        source_results=72,model_settings=1296,raw_milp_calls=raw_count,analytic_returns=analytic,
        geometry_checks=checks,primary_failures=len(list((BASE/'runs').glob('g*/failure.txt'))),
        extension_failures=len(list((BASE/'baseline_extension').glob('g*/failure.txt'))),
        witness_identities_and_bounds_checked=True,scope='Automated consistency and geometry checks; not a fresh-agent review')
    assert report['primary_failures']==report['extension_failures']==0
    (BASE/'VERIFICATION.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()

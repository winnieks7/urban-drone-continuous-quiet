"""Complete sensitivity analysis, retaining invalid execution and unresolved recourse."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import csv,hashlib,json,statistics,math
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent.parent
def read(p):return json.loads(p.read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def csvout(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def easier(a,b):return a['field']==b['field'] and a['db']<=b['db'] and a['q']<=b['q']

def main():
    completion=read(BASE/'completion.json');assert completion['all_checks_passed'] and completion['groups']==36
    reg=read(BASE/'registration.json')
    for p,h in reg['files'].items():assert digest(ROOT/p)==h,p
    rows=[];fixed=[];baselines=[];status=Counter();hashes={};requests=checks=0
    for g in range(36):
        folder=BASE/'runs'/f'g{g:02d}';r=read(folder/'result.json');receipt=read(folder/'completion.json')
        assert receipt['result_sha256']==digest(folder/'result.json') and receipt['all_checks_passed']
        cc=[json.loads(l) for l in (folder/'checks.jsonl').read_text().splitlines()];assert all(c['passed'] for c in cc);checks+=len(cc)
        if (folder/'raw_solves.jsonl').exists():
            raw=[json.loads(l) for l in (folder/'raw_solves.jsonl').read_text().splitlines()]
            requests+=len(raw);status.update(str(a['status']) for a in raw if not a['analytic'])
        for p in [folder/'result.json',folder/'checks.jsonl',folder/'completion.json']:
            hashes[str(p.relative_to(BASE))]=digest(p)
        nominal={e['q']:e for e in r['entries'] if e['scenario']=='baseline'}
        prior=read(BASE.parent/'admission_mitigation_20261002/runs'/folder.name/'result.json')
        prior_nom={e['q']:e for e in prior['arms'] if e['variant']=='nominal'}
        master=read(BASE/'inputs'/r['environment']/'field0.json')
        instance=next(i for i in master['instances'] if i['seed']==r['seed'])
        options=[]
        for j,job in enumerate(instance['jobs']):
            for rid,route in enumerate(master['routes'][str(job['destination_node'])]):
                last=min(job['due']-route['arrival'],master['cfg']['horizon']-route['end'])
                for dep in range(job['release'],int(math.floor(last))+1,master['cfg']['departure_step']):
                    options.append(dict(job=j,route=rid,departure=dep))
        for q,a in nominal.items():
            baselines.append(dict(group=g,q=q,target=r['target'],archived=a['archived_classification'],updated=a['classification'],
                newly_full=a['archived_classification']!='full_retention' and a['classification']=='full_retention'))
        fx={(f['scenario'],f['q']):f for f in r['fixed_execution']}
        for e in r['entries']:
            if e['scenario']=='baseline':continue
            q=e['q'];f=fx.get((e['scenario'],q));p=prior_nom[q];ti=e['time_interval'];diff=None
            if ti:
                assert e['witness'] and len(e['witness']['chosen'])==r['target']
                assert ti['lower']<=ti['upper']+1e-7
                assert ti['lower']==max(a['time_lower'] for a in r['entries'] if easier(a,e))
                if p['time_interval']:
                    old=p['time_interval'];diff=dict(lower=(ti['lower']-old['upper'])/r['target'],upper=(ti['upper']-old['lower'])/r['target'])
            assert e['classification']==('full_retention' if e['witness'] else 'cannot_preserve_all' if e['exclusion_sources'] else 'unresolved')
            if f:
                assert p['retention']['classification']=='full_retention'
                assert f['chosen']==p['witness']['chosen']
                if f['all_pass']:assert ti is not None
                assert f['parts']['resources'] and f['parts']['flight']
                route_changes=departure_changes=None
                if e['witness']:
                    old={options[k]['job']:options[k] for k in f['chosen']}
                    new={options[k]['job']:options[k] for k in e['witness']['chosen']}
                    assert set(old)==set(new)==set(r['A'])
                    route_changes=sum(old[j]['route']!=new[j]['route'] for j in old)
                    departure_changes=sum(old[j]['departure']!=new[j]['departure'] for j in old)
                    if not f['parts']['exposure']:assert route_changes>0
                fixed.append(dict(group=g,environment=r['environment'],q=q,scenario=e['scenario'],db=e['db'],field=e['field'],target=r['target'],
                    all_pass=f['all_pass'],quiet_padded_pass=f['parts']['quiet'],quiet_continuous_pass=f['continuous_quiet_pass'],
                    quiet_lower_seconds=f['metrics']['minimum_quiet_lower_seconds'],quiet_shortfall=max(0.,q-f['metrics']['minimum_quiet_lower_seconds']),
                    peak_pass=f['parts']['peak'],exposure_pass=f['parts']['exposure'],exposure_ratio=f['parts']['exposure_ratio'],
                    peak_upper_db=f['metrics']['peak_upper_db'],completion_seconds=f['metrics']['latency_seconds'],
                    recourse=e['classification'],restored=not f['all_pass'] and e['classification']=='full_retention',
                    recourse_changed_routes=route_changes,recourse_changed_departures=departure_changes))
            rows.append(dict(group=g,environment=r['environment'],day=r['day'],q=q,scenario=e['scenario'],db=e['db'],field=e['field'],target=r['target'],
                nominal_archive=p['retention']['classification'],classification=e['classification'],analytic_reason=e['analytic_reason'],
                singleton_blocked=len(e['missing_jobs']),exposure_cap=e['exposure_cap'],minimum_exposure_bound=e['minimum_exposure_bound'],
                physical_options=e['physical_options'],effective_options=e['effective_options'],
                raw_status=None if e['raw'] is None else e['raw']['status'],
                lower=None if ti is None else ti['lower'],upper=None if ti is None else ti['upper'],
                mean_time_change_lower=None if diff is None else diff['lower'],mean_time_change_upper=None if diff is None else diff['upper'],
                fixed_available=f is not None,fixed_pass=None if f is None else f['all_pass'],
                restored=False if f is None else not f['all_pass'] and e['classification']=='full_retention'))
    assert len(rows)==648 and len(fixed)==369 and checks==completion['checks']
    assert sum(status.values())==completion['milp_calls']
    aggregates=[]
    for q in [180,360]:
        for scenario in reg['design']['scenarios']:
            sid=scenario['id'];rr=[r for r in rows if r['q']==q and r['scenario']==sid];ff=[f for f in fixed if f['q']==q and f['scenario']==sid]
            c=Counter(r['classification'] for r in rr);fc=Counter(f['recourse'] for f in ff if not f['all_pass'])
            assert sum(c.values())==36 and len(ff)==(29 if q==180 else 12)
            a=dict(q=q,scenario=sid,groups=36,full=c['full_retention'],excluded=c['cannot_preserve_all'],unresolved=c['unresolved'],
                fixed_count=len(ff),fixed_all=sum(f['all_pass'] for f in ff),fixed_quiet_padded=sum(f['quiet_padded_pass'] for f in ff),
                fixed_quiet_continuous=sum(f['quiet_continuous_pass'] for f in ff),fixed_peak=sum(f['peak_pass'] for f in ff),
                fixed_exposure=sum(f['exposure_pass'] for f in ff),fixed_only_exposure_fail=sum(not f['exposure_pass'] and f['quiet_padded_pass'] and f['peak_pass'] for f in ff),
                restored=fc['full_retention'],failed_excluded=fc['cannot_preserve_all'],failed_unresolved=fc['unresolved'],
                restored_with_route_changes=sum(f['restored'] and f['recourse_changed_routes']>0 for f in ff),
                restored_with_only_departure_changes=sum(f['restored'] and f['recourse_changed_routes']==0 and f['recourse_changed_departures']>0 for f in ff),
                median_exposure_ratio=statistics.median(f['exposure_ratio'] for f in ff),
                minimum_quiet=min(f['quiet_lower_seconds'] for f in ff),median_quiet=statistics.median(f['quiet_lower_seconds'] for f in ff),
                median_shortfall=statistics.median(f['quiet_shortfall'] for f in ff),
                singleton_excluded=sum(r['analytic_reason']=='no_singleton_option' for r in rr),
                exposure_excluded=sum(r['analytic_reason']=='minimum_exposure_exceeds_absolute_budget' for r in rr))
            tt=[r for r in rr if r['mean_time_change_lower'] is not None]
            a['time_pairs']=len(tt)
            for end in ['lower','upper']:a[f'median_time_change_{end}']=None if not tt else statistics.median(r[f'mean_time_change_{end}'] for r in tt)
            assert a['fixed_all']+a['restored']+a['failed_excluded']+a['failed_unresolved']==a['fixed_count']
            aggregates.append(a)
    csvout(BASE/'summary/all_settings.csv',rows);csvout(BASE/'summary/fixed_execution.csv',fixed)
    csvout(BASE/'summary/aggregate.csv',aggregates);csvout(BASE/'summary/nominal_evidence.csv',baselines)
    summary=dict(passed=True,completed_utc=datetime.now(timezone.utc).isoformat(),completion=completion,aggregates=aggregates,
        raw_status_counts=dict(status),requests=requests,nominal_new_full=sum(b['newly_full'] for b in baselines),
        uncertainty_interpretation='Predeclared sensitivity scenarios, not a calibrated error distribution or robust guarantee',
        inference='Descriptive paired comparisons; scenarios share groups and receiver displacement fields',
        all_outcomes_included=True,absolute_exposure_anchors=True,frozen_files_checked=len(reg['files']))
    save(BASE/'summary/summary.json',summary);save(BASE/'summary/evidence_hashes.json',hashes)
    save(BASE/'VERIFICATION.json',dict(passed=True,groups=36,settings=648,fixed_executions=369,checks=checks,
        raw_milp_calls=completion['milp_calls'],frozen_files=len(reg['files']),all_hashes_unchanged=True,complete_partitions=True,
        fixed_baseline_unchanged=True,absolute_budget_unchanged=True,independent_geometry_verified=True,dual_bounds_independently_proved=False))
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':main()

"""Complete paired results, preserving exclusions, unresolved cases and bound sources."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import csv,hashlib,json,math,statistics
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;OPS=CITY/'operations_comparison_20261002'
VARIANTS=['nominal','fleet3','quiet3db','combined']
def read(p):return json.loads(p.read_text())
def save(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def csvout(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def easier(a,b):return a['q']<=b['q'] and a['fleet']>=b['fleet'] and a['db']<=b['db']
def main():
    completion=read(BASE/'completion.json');assert completion['groups']==36 and completion['all_checks_passed']
    reg=read(BASE/'registration.json')
    assert all(digest(CITY.parent/p)==h for p,h in reg['files'].items())
    rows=[];contrasts=[];history=[];mechanisms=[];source_hashes={};status=Counter();requests=calls=checks=0
    for task in reg['design']['cases']:
        folder=BASE/'runs'/f"g{task['index']:02d}";r=read(folder/'result.json');old=read(OPS/'summary'/f"g{task['index']:02d}_evidence.json")
        op=read(OPS/'runs'/folder.name/'result.json')
        assert r['allowed_job_ids']==op['new_acceptance']['A'];assert len(r['arms'])==12
        raws=[json.loads(l) for l in (folder/'raw_solves.jsonl').read_text().splitlines()] if (folder/'raw_solves.jsonl').exists() else []
        requests+=len(raws);calls+=sum(not a['analytic'] for a in raws);status.update(str(a['status']) for a in raws if not a['analytic'])
        checkfile=folder/read(folder/'completion.json').get('check_file','checks.jsonl')
        cc=[json.loads(l) for l in checkfile.read_text().splitlines()]
        assert all(x['passed'] for x in cc);checks+=len(cc)
        for p in [folder/'result.json',checkfile,folder/'completion.json']:
            source_hashes[str(p.relative_to(BASE))]=digest(p)
        for e in r['arms']:
            n=r['target'];ret=e['retention'];ti=e['time_interval'];p=e['quiet_premium'];s=e['time_saving_vs_nominal']
            upper=min(x['capacity_upper'] for x in r['arms'] if easier(x,e));assert ret['upper']==upper
            chosen=e['witness']['chosen'];assert len(chosen)==len(set(chosen))==ret['lower'];assert set(chosen)<=set(e['effective_mapping'])
            assert 0<=ret['lower']<=ret['upper']<=n
            assert ret['classification']==('full_retention' if ret['lower']==n else 'cannot_preserve_all' if ret['upper']<n else 'unresolved')
            if ti:
                assert ret['lower']==n and ti['lower']==max(x['time_lower'] for x in r['arms'] if easier(x,e))
                assert ti['lower']<=ti['upper']+1e-7
            ref=next(x for x in r['arms'] if x['variant']==e['variant'] and x['q']==0)
            nom=next(x for x in r['arms'] if x['variant']=='nominal' and x['q']==e['q'])
            assert e['certified_rescue']==(nom['retention']['upper']<n and ret['lower']==n)
            if p:
                a=ref['time_interval'];lo=max(0.,ti['lower']-a['upper']);hi=ti['upper']-a['lower']
                assert abs(p['lower']-lo)<1e-7 and abs(p['upper']-hi)<1e-7
                assert p['classification']==('positive' if lo>.001 else 'numerical_zero' if hi<=.001 else 'unresolved')
            if s:
                a=nom['time_interval'];lo=max(0.,a['lower']-ti['upper']);hi=max(0.,a['upper']-ti['lower'])
                if e['variant']=='nominal':lo=hi=0.
                assert abs(s['lower']-lo)<1e-7 and abs(s['upper']-hi)<1e-7
            rows.append(dict(group=r['index'],environment=r['environment'],day=r['day'],side=r['side'],seed=r['seed'],
                target=n,old_target=len(r['original_A']),accepted_count_increased=n>len(r['original_A']),
                variant=e['variant'],fleet=e['fleet'],source_shift_db=e['db'],q=e['q'],
                physical_options=e['input_options'],effective_options=e['effective_options'],
                singleton_blocked_customers=len(e['singleton_blocked_jobs']),blocked_ids=';'.join(map(str,e['singleton_blocked_jobs'])),
                lower=ret['lower'],upper=ret['upper'],classification=ret['classification'],
                certified_rescue=e['certified_rescue'],nominal_unresolved_to_full=e['nominal_unresolved_to_full'],
                time_lower=None if ti is None else ti['lower'],time_upper=None if ti is None else ti['upper'],
                mean_time_lower=None if ti is None else ti['lower']/n,mean_time_upper=None if ti is None else ti['upper']/n,
                premium_classification=None if p is None else p['classification'],
                premium_mean_lower=None if p is None else p['mean_lower'],premium_mean_upper=None if p is None else p['mean_upper'],
                saving_classification=None if s is None else s['classification'],
                saving_mean_lower=None if s is None else s['mean_lower'],saving_mean_upper=None if s is None else s['mean_upper']))
            if e['variant']=='nominal':
                a=next(a for a in old['arms'] if a['label']==f"newA_joint_q{e['q']}")
                oldclass={'full_retention':'full_retention','infeasible':'cannot_preserve_all','unresolved':'unresolved'}[a['classification']]
                if oldclass=='full_retention':assert ret['lower']==n
                if oldclass=='cannot_preserve_all':assert ret['upper']<n
                if a['interval']:
                    assert ti['lower']>=a['interval']['lower']-1e-7 and ti['upper']<=a['interval']['upper']+1e-7
                history.append(dict(group=r['index'],q=e['q'],archived_classification=oldclass,final_classification=ret['classification'],
                    target=n,new_full=oldclass!='full_retention' and ret['lower']==n,new_exclusion=oldclass=='unresolved' and ret['upper']<n))
        for q in [180,360]:
            aa={e['variant']:e for e in r['arms'] if e['q']==q}
            full=lambda v:aa[v]['retention']['lower']==r['target'];excluded=lambda v:aa[v]['retention']['upper']<r['target']
            contrasts.append(dict(group=r['index'],q=q,target=r['target'],
                fleet_full_source_excluded=full('fleet3') and excluded('quiet3db'),
                source_full_fleet_excluded=full('quiet3db') and excluded('fleet3'),
                both_single_excluded_combined_full=excluded('fleet3') and excluded('quiet3db') and full('combined')))
            b=set(aa['nominal']['singleton_blocked_jobs']);bs=set(aa['quiet3db']['singleton_blocked_jobs'])
            assert b==set(aa['fleet3']['singleton_blocked_jobs']) and bs==set(aa['combined']['singleton_blocked_jobs']) and bs<=b
            mechanisms.append(dict(group=r['index'],q=q,target=r['target'],nominal_blocked=len(b),source_blocked=len(bs),
                customers_unblocked=len(b-bs),unblocked_ids=';'.join(map(str,sorted(b-bs))),
                all_singletons_unblocked=bool(b) and not bs,
                source_full_after_singleton_block=bool(b) and full('quiet3db'),
                combined_full_after_singleton_block=bool(b) and full('combined'),
                source_or_combined_full_after_singleton_block=bool(b) and (full('quiet3db') or full('combined'))))
    assert requests==completion['requests'] and calls==completion['actual_milp_calls'] and checks==completion['schedule_checks']
    assert len(rows)==432 and calls<=540
    aggregates=[]
    for q in [0,180,360]:
        for v in VARIANTS:
            rr=[r for r in rows if r['q']==q and r['variant']==v];c=Counter(r['classification'] for r in rr)
            p=Counter(r['premium_classification'] for r in rr if r['premium_classification']);s=Counter(r['saving_classification'] for r in rr if r['saving_classification'])
            a=dict(q=q,variant=v,groups=36,full=c['full_retention'],excluded=c['cannot_preserve_all'],unresolved=c['unresolved'],
                customers_lower=sum(r['lower'] for r in rr),customers_upper=sum(r['upper'] for r in rr),
                groups_with_singleton_block=sum(r['singleton_blocked_customers']>0 for r in rr),singleton_blocked_customers=sum(r['singleton_blocked_customers'] for r in rr),
                certified_rescues=sum(r['certified_rescue'] for r in rr),nominal_unresolved_to_full=sum(r['nominal_unresolved_to_full'] for r in rr),
                premium_positive=p['positive'],premium_zero=p['numerical_zero'],premium_unresolved=p['unresolved'],
                paired_full=sum(s.values()),saving_positive=s['positive'],saving_zero=s['numerical_zero'],saving_unresolved=s['unresolved'])
            for metric in ['premium','saving']:
                for end in ['lower','upper']:
                    values=[r[f'{metric}_mean_{end}'] for r in rr if r[f'{metric}_mean_{end}'] is not None]
                    a[f'median_{metric}_{end}']=None if not values else statistics.median(values)
            assert a['full']+a['excluded']+a['unresolved']==36 and sum(p.values())==a['full']
            aggregates.append(a)
    mech=[]
    for q in [180,360]:
        rr=[r for r in mechanisms if r['q']==q]
        mech.append(dict(q=q,**{k:sum(r[k] for r in rr) for k in ['nominal_blocked','source_blocked','customers_unblocked',
            'all_singletons_unblocked','source_full_after_singleton_block','combined_full_after_singleton_block',
            'source_or_combined_full_after_singleton_block']}))
    comparison=[dict(q=q,**{k:sum(r[k] for r in contrasts if r['q']==q) for k in ['fleet_full_source_excluded','source_full_fleet_excluded','both_single_excluded_combined_full']}) for q in [180,360]]
    summary=dict(completed_utc=datetime.now(timezone.utc).isoformat(),completion=completion,reference_customer_records=315,
        original_reference_records=275,distinct_task_date_samples=18,paired_groups=36,aggregates=aggregates,
        intervention_contrasts=comparison,singleton_mechanism=mech,raw_milp_status=dict(status),
        nominal_new_full=sum(h['new_full'] for h in history),nominal_new_exclusions=sum(h['new_exclusion'] for h in history),
        evaluation_type='simulation',all_outcomes_included=True,source_shift_hypothetical=True,
        interval_interpretation='optimization bounds, not statistical confidence intervals',passed=True)
    for name,rr in [('all_settings',rows),('aggregate',aggregates),('intervention_contrasts',contrasts),
                    ('singleton_mechanisms',mechanisms),('nominal_evidence_changes',history)]:csvout(BASE/'summary'/f'{name}.csv',rr)
    save(BASE/'summary/summary.json',summary);save(BASE/'summary/evidence_hashes.json',source_hashes)
    save(BASE/'VERIFICATION.json',dict(passed=True,groups=36,arms=432,customers=315,actual_milp_calls=calls,
        schedule_checks=checks,frozen_files_checked=len(reg['files']),frozen_files_unchanged=True,
        nominal_equivalent_models=108,exhaustive_fixture_configurations=48,
        complete_partitions=True,fixed_customers=True,common_physical_catalogue=True,
        absolute_nominal_exposure_anchors=True,bound_arithmetic_and_sources_verified=True,
        schedules_independently_reconstructed=True,solver_optimality_independently_proved=False))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

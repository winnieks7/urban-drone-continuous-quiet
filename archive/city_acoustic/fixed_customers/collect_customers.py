"""Recompute identity, interval provenance, all classifications and paired costs."""
import csv
from collections import Counter
from customer_core import *
from run_customers import verify, save

CLASSES=['empty','already_compliant','repaired','cannot_preserve_all','unresolved']

def write_csv(p, rows):
    if not rows: p.write_text(''); return
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def summary(rows,view='cumulative'):
    c=Counter(r[view]['classification'] for r in rows)
    return dict(problems=len(rows),**{k:c[k] for k in CLASSES},
                certified=sum(r[view]['lower']==r[view]['upper'] for r in rows),
                commitment_sum=sum(r['target'] for r in rows),
                retained_lower_sum=sum(r[view]['lower'] for r in rows),
                retained_upper_sum=sum(r[view]['upper'] for r in rows),
                cancellation_lower_sum=sum(r[view]['cancellation_lower'] for r in rows),
                cancellation_upper_sum=sum(r[view]['cancellation_upper'] for r in rows))

def cost_stats(rows):
    keys=['mean_latency_delta','total_latency_delta','max_customer_latency_increase',
          'total_wait_delta','flight_seconds_delta','distance_m_delta','exposure_delta',
          'route_changes','departure_changes','old_minimum_quiet','new_minimum_quiet']
    result=dict(problems=len(rows),customers=sum(r['costs']['customers'] for r in rows))
    for k in keys:
        a=np.array([r['costs'][k] for r in rows],dtype=float)
        tol=1e-12 if k=='exposure_delta' else 1e-7
        result[k]=dict(min=float(a.min()),median=float(np.median(a)),max=float(a.max()),
                       negative=int((a < -tol).sum()),zero=int((abs(a)<=tol).sum()),positive=int((a>tol).sum())) if len(a) else None
    return result

def main():
    verify(); design=json.loads((BASE/'design.json').read_text()); old,relaxed,extra=load_refs()
    problems=design['problems']; rows=[]; checks=[]; offered=[]; customer_costs=[]
    for c in design['cases']:
        folder=BASE/'runs'/c['environment']/f"s{c['seed']}"
        done=json.loads((folder/'completion.json').read_text());assert done['all_checks_passed']
        rr=list(map(json.loads,(folder/'results.jsonl').read_text().splitlines()))
        cc=list(map(json.loads,(folder/'checks.jsonl').read_text().splitlines()))
        oo=json.loads((folder/'all_offered_jobs.json').read_text())
        pp=json.loads((folder/'paired_customer_costs.json').read_text())
        assert len(rr)==done['records']==6 and len(cc)==done['checks'] and len(oo)==done['offered']==72
        assert len(pp)==done['paired_customers']
        rows.extend(rr);checks.extend(cc);offered.extend(oo);customer_costs.extend(pp)
    assert len(rows)==len({key(r) for r in rows})==180
    assert [r['index'] for r in rows]==[p['index'] for p in problems]
    assert len(offered)==len({(key(o),o['job']) for o in offered})==2160
    assert all(c['passed'] for c in checks)
    assert len(checks)==len({(c['problem_index'],c['check_target']) for c in checks})
    i2={key(r):r for r in csv.DictReader((CITY/'bound_closure/summary/paired_all_views.csv').open())}
    table=[];per_problem_cost=[];rejected=0;new_calls=[]
    instances={};speeds={}
    for env in prior.ENVS:
        m=json.loads((CITY/'unseen/inputs'/env/'options.json').read_text())
        speeds[env]=m['cfg']['speed']
        instances[env]={(i['seed'],i['regime']):i for i in m['instances']}
    for row in rows:
        k=key(row);baseline=relaxed[k];A=set(row['allowed_job_ids']);target=len(A)
        assert A==set(baseline['metrics']['served_ids']) and target==row['target']
        passed=row['baseline_padded_passed'];new=row['new_result'];w=row['cumulative_witness']
        assert (new is not None)==(not passed)
        assert set(w['metrics']['served_ids'])<=A and len(w['chosen'])==len(w['schedule'])==w['metrics']['served']
        assert w['metrics']['served_ids']==sorted(o['job'] for o in w['schedule'])
        candidates=[(0,'empty')];upper=[('target',target),('I1_F',old[k]['capacity_upper'])]
        if k in extra:upper.append(('I2_F60',extra[k]['capacity_upper']))
        if passed:candidates=[(target,'original_R')]
        for log in row['old_candidate_log']:
            r=old[k] if log['source']=='I1_F' else extra[k]
            orig={ix:o for ix,o in zip(r['chosen'],r['schedule'])}
            expected=[ix for ix,o in zip(r['chosen'],r['schedule']) if o['job'] in A]
            assert log['chosen']==expected
            if log['passed']:candidates.append((len(log['chosen']),log['source']+'_intersection'))
            else:rejected+=1
        assert row['pre_solve']['lower']==max(n for n,_ in candidates)
        assert row['pre_solve']['upper']==min(v for _,v in upper)
        if new is not None:
            new_calls.append(new);assert new['nominal_budget_seconds']==BUDGET
            assert set(new['metrics']['served_ids'])<=A
            assert row['standalone']['lower']==new['metrics']['served']
            assert row['standalone']['upper']==min(target,new['capacity_upper'])
            candidates.append((new['metrics']['served'],'I3_new'));upper.append(('I3_new',new['capacity_upper']))
        else: assert row['standalone']['lower']==row['standalone']['upper']==target
        cum=row['cumulative']
        assert cum['lower']==max(n for n,_ in candidates)==w['metrics']['served']
        assert cum['upper']==min(v for _,v in upper)==w['capacity_upper']
        assert cum['upper_sources']==[s for s,v in upper if v==cum['upper']]
        assert cum['witness_source']==w['witness_source']
        for view in ['pre_solve','standalone','cumulative']:
            v=row[view]
            assert v['classification']==classify(target,passed,v['lower'],v['upper'])
            assert v['cancellation_lower']==target-v['upper'] and v['cancellation_upper']==target-v['lower']
        identity=[o for o in offered if key(o)==k]
        assert len(identity)==12 and {o['job'] for o in identity if o['committed']}==A
        assert {o['job'] for o in identity if o['cumulative_accepted']}==set(w['metrics']['served_ids'])
        if new is not None: assert {o['job'] for o in identity if o['new_accepted']}==set(new['metrics']['served_ids'])
        if target and cum['lower']==target:
            inst=instances[row['environment']][(row['seed'],row['regime'])]
            expected_cost,expected_customers=costs(inst,baseline,w,speeds[row['environment']])
            assert row['costs']==expected_cost
            existing=[{a:b for a,b in c.items() if a not in KEYS+['problem_index','classification','source']}
                      for c in customer_costs if key(c)==k]
            assert existing==expected_customers
            per_problem_cost.append(dict(**{a:row[a] for a in ['index']+KEYS},
                 classification=cum['classification'],source=w['witness_source'],**row['costs']))
        else:assert row['costs'] is None and not any(key(c)==k for c in customer_costs)
        entry={a:row[a] for a in ['index']+KEYS+['target','baseline_padded_passed','baseline_continuous_passed']}
        entry.update(I2_classification=i2[k]['cumulative_classification'],new_called=new is not None,
                     new_solver_status=None if new is None else new['solver_status'])
        for view in ['pre_solve','standalone','cumulative']:
            entry.update({view+'_'+a:row[view][a] for a in ['classification','lower','upper','cancellation_lower','cancellation_upper','witness_source']})
        table.append(entry)
    assert len(new_calls)==120 and sum(o['committed'] for o in offered)==1200
    strata=[]
    for view in ['pre_solve','standalone','cumulative']:
        for dim in ['all','environment','seed','regime','condition']:
            for value in (['all'] if dim=='all' else sorted({r[dim] for r in rows})):
                subset=rows if dim=='all' else [r for r in rows if r[dim]==value]
                strata.append(dict(view=view,dimension=dim,value=value,**summary(subset,view)))
    transitions=Counter((r['pre_solve']['classification'],r['cumulative']['classification']) for r in rows)
    cross=Counter((i2[key(r)]['cumulative_classification'],r['cumulative']['classification']) for r in rows)
    costs_rows=[r for r in rows if r['costs'] is not None]
    repaired=[r for r in costs_rows if r['cumulative']['classification']=='repaired']
    result=dict(problems=180,cases=30,new_calls=120,checks=len(checks),checks_by_target=dict(Counter(c['check_target'] for c in checks)),
        offered_rows=len(offered),committed_rows=1200,retained_rows=sum(o['cumulative_accepted'] for o in offered),
        paired_customer_rows=len(customer_costs),views={v:summary(rows,v) for v in ['pre_solve','standalone','cumulative']},
        nonempty=summary([r for r in rows if r['target']]),original_violations=summary([r for r in rows if not r['baseline_padded_passed']]),
        padded_only_violations=sum(not r['baseline_padded_passed'] and r['baseline_continuous_passed'] for r in rows),
        new_solver_statuses=dict(Counter(str(r['solver_status']) for r in new_calls)),
        old_intersections_rejected=rejected,standalone_closed=sum(r['capacity_upper']==r['metrics']['served'] for r in new_calls),
        new_lower_worse_than_prior=sum(r['new_result'] is not None and r['standalone']['lower']<r['pre_solve']['lower'] for r in rows),
        new_upper_looser_than_prior=sum(r['new_result'] is not None and r['standalone']['upper']>r['pre_solve']['upper'] for r in rows),
        transitions=[dict(before=a,after=b,problems=n) for (a,b),n in sorted(transitions.items())],
        I2_cross=[dict(I2=a,I3=b,problems=n) for (a,b),n in sorted(cross.items())],
        witness_sources=dict(Counter(r['cumulative']['witness_source'] for r in rows)),
        costs_all_preserved=cost_stats(costs_rows),costs_repaired=cost_stats(repaired),strata=strata)
    out=BASE/'summary';out.mkdir(exist_ok=True)
    write_csv(out/'paired_results.csv',table);write_csv(out/'strata.csv',strata)
    write_csv(out/'all_offered_jobs.csv',offered);write_csv(out/'customer_costs.csv',customer_costs)
    write_csv(out/'problem_costs.csv',per_problem_cost)
    save(out/'summary.json',result);save(out/'independent_checks.json',checks)
    save(BASE/'local_evidence_check.json',dict(passed=True,problems=180,new_calls=120,checks=len(checks),
         offered_rows=2160,committed_rows=1200,paired_customer_rows=len(customer_costs),contradictions=0,
         original_ID_coverage=True,intervals_recomputed=True,paired_costs_recomputed=True,
         frozen_files=len(json.loads((BASE/'frozen_hashes.json').read_text())),
         generic_evidence_check='unresolved',integrity_status='unavailable',
         scope='local identity, feasibility and arithmetic checks; not independent dual verification or formal integrity audit'))
    print(json.dumps({k:v for k,v in result.items() if k not in ['strata','costs_all_preserved','costs_repaired']},indent=2))

if __name__=='__main__':main()

"""Rebuild shared-pool constants and recompute every reported time interval."""
import csv
from collections import Counter
import numpy as np
from time_core import *
from run_time import verify,selection,save

def write_csv(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def summarize(rows,view):
    labels=Counter(r[view]['delta']['classification'] for r in rows)
    return dict(problems=len(rows),positive=labels['positive'],numerical_zero=labels['numerical_zero'],
        unresolved=labels['unresolved'],R_closed=sum(r[view]['R']['closed'] for r in rows),
        F_closed=sum(r[view]['F']['closed'] for r in rows),
        both_closed=sum(r[view]['R']['closed'] and r[view]['F']['closed'] for r in rows),
        delta_lower_sum=sum(r[view]['delta']['lower'] for r in rows),
        delta_upper_sum=sum(r[view]['delta']['upper'] for r in rows),
        mean_delta_lower_median=None if not rows else float(np.median([r[view]['delta']['mean_lower'] for r in rows])),
        mean_delta_upper_median=None if not rows else float(np.median([r[view]['delta']['mean_upper'] for r in rows])))

def main():
    verify();selected,cases,background=selection();cohorts,relaxed=references()
    design=json.loads((BASE/'design.json').read_text());assert design['problems']==selected
    assert design['background']==background and design['cases']==cases
    rows=[];checks=[];offered=[];paired=[]
    for c in cases:
        folder=BASE/'runs'/c['environment']/f"s{c['seed']}";done=json.loads((folder/'completion.json').read_text())
        rr=list(map(json.loads,(folder/'results.jsonl').read_text().splitlines()))
        cc=list(map(json.loads,(folder/'checks.jsonl').read_text().splitlines()))
        oo=json.loads((folder/'all_offered_jobs.json').read_text());pp=json.loads((folder/'paired_customer_costs.json').read_text())
        assert done['all_checks_passed'] and len(rr)==done['records'] and len(cc)==done['checks']==6*len(rr)
        assert len(oo)==done['offered']==12*len(rr) and len(pp)==done['committed']
        rows.extend(rr);checks.extend(cc);offered.extend(oo);paired.extend(pp)
    assert len(rows)==len({key(r) for r in rows})==116 and [r['index'] for r in rows]==[p['index'] for p in selected]
    assert len(offered)==len({(key(o),o['job']) for o in offered})==1392
    assert len(paired)==len({(key(p),p['job']) for p in paired})==766
    assert len(checks)==len({(c['problem_index'],c['check_target']) for c in checks})==696
    assert all(c['passed'] and not c['time_optimality_checked'] for c in checks)
    original=None;active_case=None;prepared={};table=[];armtable=[];costtable=[]
    for r in rows:
        c=(r['environment'],r['seed'])
        if c!=active_case:
            original=json.loads((CITY/'unseen/inputs'/r['environment']/'options.json').read_text())
            instances={i['regime']:i for i in original['instances'] if i['seed']==r['seed']}
            prepared={};active_case=c
        m,q=configure(original,r['regime'],r['condition']);inst=instances[r['regime']]
        if r['regime'] not in prepared:prepared[r['regime']]=core.prepare(m,inst)
        data=prepared[r['regime']];A=set(cohorts[key(r)]['allowed_job_ids'])
        assert A==set(r['allowed_job_ids']) and len(A)==r['target']
        pool,mapping,diag=shared_pool(m,inst,data,A,q);const=constants(inst,pool,A)
        assert mapping==r['pool_original_indices'] and diag==r['pool_diagnostics'] and const==r['constants']
        assert r['order']==(['R','F'] if r['index']%2==0 else ['F','R'])
        baseline=relaxed[key(r)];oldF=cohorts[key(r)]['cumulative_witness']
        oldRcost=baseline['metrics']['latency_seconds'];oldFcost=oldF['metrics']['latency_seconds']
        prior_upper=dict(R=min(oldRcost,oldFcost),F=min(oldFcost,oldRcost) if cohorts[key(r)]['baseline_padded_passed'] else oldFcost)
        analytic=max(0.,const['analytic_minimum']-BOUND_PAD)
        expected={};new_upper={};new_lower={}
        for arm in ['R','F']:
            a=r['raw'][arm];assert a['constants']==const and a['nominal_budget_seconds']==BUDGET
            assert a['solver_status']==a['status'] and a['status'] in [0,1]
            assert a['schedule']==[data['opts'][ix] for ix in a['chosen']]
            assert set(a['chosen'])<=set(mapping)
            ids={o['job'] for o in a['schedule']};full=ids==A
            assert ids<=A and full==a['full_commitment_incumbent']
            cost=sum(o['latency'] for o in a['schedule'])
            assert cost==a['metrics']['latency_seconds']
            assert abs(a['objective']-(-const['M']*len(ids)+cost))<1e-6
            converted=None if a['dual_bound'] is None else a['dual_bound']+const['M']*len(A)
            assert converted==a['converted_lower_unpadded']
            lo=max(analytic,-math.inf if converted is None else converted-BOUND_PAD)
            assert lo==a['time_lower']
            assert a['time_upper']==(cost if full else None)
            upper=min(prior_upper[arm],cost) if full else prior_upper[arm]
            new_upper[arm]=upper;new_lower[arm]=lo
            armtable.append(dict(**{z:r[z] for z in ['index']+KEYS},arm=arm,target=len(A),
                solver_status=a['status'],raw_served=len(ids),full_incumbent=full,
                raw_latency=cost,raw_full_time_upper=cost if full else None,
                dual_bound=a['dual_bound'],M=const['M'],Lmax=const['Lmax'],analytic_minimum=const['analytic_minimum'],
                converted_lower_unpadded=converted,standalone_lower=lo,standalone_upper=upper,
                prior_upper=prior_upper[arm],full_new_worse_than_prior=full and cost>prior_upper[arm]+COST_TOL,
                no_full_incumbent=not full,dual_missing=converted is None))
        expected['pre_solve']=dict(R=(analytic,prior_upper['R']),F=(analytic,prior_upper['F']))
        expected['standalone']=dict(R=(new_lower['R'],new_upper['R']),F=(new_lower['F'],new_upper['F']))
        expected['cumulative']=dict(R=(new_lower['R'],min(new_upper.values())),F=(max(new_lower.values()),new_upper['F']))
        entry={z:r[z] for z in ['index']+KEYS+['target','I3_classification']}
        for view,arms in expected.items():
            for arm,(lo,hi) in arms.items():
                iv=r[view][arm];assert 0<=lo<=hi and iv['lower']==lo and iv['upper']==hi
                assert iv['width']==hi-lo and iv['closed']==(hi-lo<=COST_TOL)
                entry.update({f'{view}_{arm}_{z}':iv[z] for z in ['lower','upper','closed','upper_source']})
            d=delta_interval(r[view]['R'],r[view]['F'],len(A));assert d==r[view]['delta']
            entry.update({f'{view}_delta_{z}':d[z] for z in ['lower','upper','mean_lower','mean_upper','classification']})
        witnesses=r['cumulative_witnesses']
        for arm in ['R','F']:
            w=witnesses[arm];assert set(w['metrics']['served_ids'])==A
            assert w['schedule']==[data['opts'][ix] for ix in w['chosen']]
            assert w['time_upper']==sum(o['latency'] for o in w['schedule'])==r['cumulative'][arm]['upper']
            assert w['witness_source']==r['cumulative'][arm]['upper_source']
        oo=[o for o in offered if key(o)==key(r)]
        assert len(oo)==12 and {o['job'] for o in oo if o['committed']}==A
        assert {o['job'] for o in oo if o['R_accepted']}=={o['job'] for o in oo if o['F_accepted']}==A
        for arm in ['R','F']:assert {o['job'] for o in oo if o[arm+'_raw_accepted']}==set(r['raw'][arm]['metrics']['served_ids'])
        costs,expected_pairs=prior.costs(inst,witnesses['R'],witnesses['F'],m['cfg']['speed'])
        assert costs==r['paired_witness_costs']
        actual_pairs=[{a:b for a,b in p.items() if a not in ['index']+KEYS} for p in paired if key(p)==key(r)]
        assert actual_pairs==expected_pairs
        costtable.append(dict(**{z:r[z] for z in ['index']+KEYS},**costs))
        table.append(entry)
    strata=[]
    for view in ['pre_solve','standalone','cumulative']:
        for dim in ['all','environment','seed','regime','condition','I3_classification']:
            for value in (['all'] if dim=='all' else sorted({r[dim] for r in rows})):
                part=rows if dim=='all' else [r for r in rows if r[dim]==value]
                strata.append(dict(view=view,dimension=dim,value=value,**summarize(part,view)))
    transition=Counter((r['pre_solve']['delta']['classification'],r['cumulative']['delta']['classification']) for r in rows)
    s=dict(problems=116,calls=232,cases=len(cases),checks=696,offered_rows=1392,committed_rows=766,
           background_counts=dict(Counter(p['I3_classification'] for p in background)),
           views={v:summarize(rows,v) for v in ['pre_solve','standalone','cumulative']},
           arm_diagnostics={arm:dict(statuses=dict(Counter(str(a['solver_status']) for a in armtable if a['arm']==arm)),
               full_incumbents=sum(a['full_incumbent'] for a in armtable if a['arm']==arm),
               no_full_incumbents=sum(a['no_full_incumbent'] for a in armtable if a['arm']==arm),
               full_new_worse_than_prior=sum(a['full_new_worse_than_prior'] for a in armtable if a['arm']==arm),
               dual_missing=sum(a['dual_missing'] for a in armtable if a['arm']==arm)) for arm in ['R','F']},
           R_upper_tightened_by_F=sum(r['cumulative']['R']['upper']<r['standalone']['R']['upper'] for r in rows),
           F_lower_tightened_by_R=sum(r['cumulative']['F']['lower']>r['standalone']['F']['lower'] for r in rows),
           transitions=[dict(before=a,after=b,problems=n) for (a,b),n in sorted(transition.items())],
           positive_both_closed=sum(r['cumulative']['delta']['classification']=='positive' and
               r['cumulative']['R']['closed'] and r['cumulative']['F']['closed'] for r in rows),
           cost_tolerance_seconds=COST_TOL,bound_padding_seconds=BOUND_PAD,strata=strata)
    out=BASE/'summary';out.mkdir(exist_ok=True)
    write_csv(out/'background_180.csv',background);write_csv(out/'paired_time.csv',table)
    write_csv(out/'arm_endpoints.csv',armtable);write_csv(out/'strata.csv',strata)
    write_csv(out/'all_offered_jobs.csv',offered);write_csv(out/'customer_witness_costs.csv',paired)
    write_csv(out/'problem_witness_costs.csv',costtable)
    save(out/'summary.json',s);save(out/'independent_checks.json',checks)
    save(BASE/'local_evidence_check.json',dict(passed=True,problems=116,calls=232,checks=696,
         offered_rows=1392,committed_rows=766,background_rows=180,contradictions=0,
         all_pool_constants_rebuilt=True,all_intervals_recomputed=True,original_ID_coverage=True,
         frozen_files=len(json.loads((BASE/'frozen_hashes.json').read_text())),
         generic_evidence_check='unresolved',integrity_status='unavailable',
         scope='local identity, feasible metrics, model-pool constants and arithmetic; not independent exact dual verification'))
    print(json.dumps({k:v for k,v in s.items() if k!='strata'},indent=2))

if __name__=='__main__':main()

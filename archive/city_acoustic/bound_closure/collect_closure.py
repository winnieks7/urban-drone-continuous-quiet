"""Four registered views with explicit provenance, never overwriting I1."""
import csv,json
from collections import Counter
from closure_core import *
from run_closure import load_refs,selection,verify

def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
def write_csv(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def summarize(rows):
    c=Counter(r['classification'] for r in rows)
    return dict(problems=len(rows),positive=c['positive'],zero=c['zero'],unresolved=c['unresolved'],full_certified=sum(r['full_lower']==r['full_upper'] for r in rows),
                full_lower_sum=sum(r['full_lower'] for r in rows),full_upper_sum=sum(r['full_upper'] for r in rows),full_gap_sum=sum(r['full_upper']-r['full_lower'] for r in rows),
                delta_lower_sum=sum(r['delta_lower'] for r in rows),delta_upper_sum=sum(r['delta_upper'] for r in rows))
def main():
    verify();full,relaxed=load_refs();design=json.loads((BASE/'design.json').read_text());selected,cases=selection()
    assert design['problems']==selected and design['cases']==cases
    rows=[];checks=[];offered=[]
    for case in cases:
        p=BASE/'runs'/case['environment']/f"s{case['seed']}";done=json.loads((p/'completion.json').read_text());assert done['all_checks_passed']
        rr=[json.loads(x) for x in (p/'results.jsonl').read_text().splitlines()];cc=[json.loads(x) for x in (p/'checks.jsonl').read_text().splitlines()];oo=json.loads((p/'all_offered_jobs.json').read_text())
        assert len(rr)==done['records'] and len(cc)==done['checks'] and len(oo)==done['offered'];rows.extend(rr);checks.extend(cc);offered.extend(oo)
    new={key(r):r for r in rows};assert len(rows)==len(new)==50 and set(new)=={key(p) for p in selected}
    ci={(key(c),c['check_target']):c for c in checks};assert len(ci)==len(checks)
    for r in rows:
        targets=['new_returned','old_reference','new_heuristic']+(['new_raw_milp'] if r['raw_milp'] is not None else [])
        assert r['nominal_budget_seconds']==NOMINAL_BUDGET and r['quiet_seconds']==360
        for target in targets:assert ci[(key(r),target)]['passed']
    assert len(checks)==sum(3+(r['raw_milp'] is not None) for r in rows)
    inputs={e:json.loads((CITY/'unseen/inputs'/e/'options.json').read_text()) for e in prior.ENVS}
    instances={e:{(i['seed'],i['regime']):i for i in m['instances']} for e,m in inputs.items()}
    oi={(key(j),j['job']):j for j in offered};assert len(oi)==len(offered)==600
    for r in rows:
        inst=instances[r['environment']][(r['seed'],r['regime'])];chosen={s['job']:s for s in r['schedule']}
        assert set(chosen)==set(r['metrics']['served_ids'])
        for j in inst['jobs']:
            o=oi[(key(r),j['id'])];a=chosen.get(j['id'])
            assert (o['destination'],o['release'],o['due'])==(j['destination_node'],j['release'],j['due'])
            assert o['accepted']==(a is not None)
            assert (o['route'],o['departure'])==((None,None) if a is None else (a['route'],a['departure']))
    prior_problems=json.loads((CITY/'interaction/design.json').read_text())['problems'];pairs=[];cumulative_offered=[];cumulative_witnesses=[]
    views=['I1_original','I1_logic_only','F60_single_run','I2_cumulative']
    tables={v:[] for v in views}
    old_csv={key(dict(r,seed=int(r['seed']))):r for r in csv.DictReader((CITY/'interaction/summary/paired_capacity.csv').open())}
    for p in prior_problems:
        k=key(p);old=full[k];n=new.get(k);r=relaxed[k]
        computed=[compare(old,r),combine(old,None,r),compare(old if n is None else n,r),combine(old,n,r)]
        assert computed[0]['classification']==old_csv[k]['classification']
        assert computed[-1]['delta_lower']>=computed[0]['delta_lower'] and computed[-1]['delta_upper']<=computed[0]['delta_upper']
        if computed[0]['classification']!='unresolved':assert computed[-1]['classification']==computed[0]['classification']
        for view,item in zip(views,computed):
            row=dict(**p,view=view,supplemented=n is not None,**item)
            if 'upper_sources' in row:row['upper_sources']=';'.join(row['upper_sources'])
            row.setdefault('lower_witness','F60' if view=='F60_single_run' and n is not None else 'F_original')
            row.setdefault('upper_sources','F60' if view=='F60_single_run' and n is not None else 'F_original')
            row.setdefault('bound_semantics','one recorded endpoint')
            tables[view].append(row)
        cum=computed[-1];witness=old if cum['lower_witness']=='F_original' else n
        assert witness is not None and witness['metrics']['served']==cum['full_lower']
        cumulative_witnesses.append(dict(**p,source=cum['lower_witness'],chosen=witness['chosen'],schedule=witness['schedule'],metrics=witness['metrics'],capacity_lower=cum['full_lower'],capacity_upper=cum['full_upper'],upper_sources=cum['upper_sources']))
        inst=instances[p['environment']][(p['seed'],p['regime'])];chosen={s['job']:s for s in witness['schedule']}
        for j in inst['jobs']:
            a=chosen.get(j['id']);cumulative_offered.append(dict(**{z:p[z] for z in KEYS},source=cum['lower_witness'],job=j['id'],destination=j['destination_node'],release=j['release'],due=j['due'],accepted=a is not None,route=None if a is None else a['route'],departure=None if a is None else a['departure']))
        entry=dict(**p,supplemented=n is not None,original_classification=computed[0]['classification'],logic_only_classification=computed[1]['classification'],single_run_classification=computed[2]['classification'],cumulative_classification=cum['classification'],old_lower=interval(old)[0],old_upper=interval(old)[1],new_lower=None if n is None else interval(n)[0],new_upper=None if n is None else interval(n)[1],relaxed_capacity=interval(r)[0],cumulative_lower=cum['full_lower'],cumulative_upper=cum['full_upper'],delta_lower=cum['delta_lower'],delta_upper=cum['delta_upper'],lower_witness=cum['lower_witness'],upper_sources=';'.join(cum['upper_sources']))
        pairs.append(entry)
    assert len(cumulative_offered)==len({(key(o),o['job']) for o in cumulative_offered})==2160
    out=BASE/'summary';out.mkdir(exist_ok=True)
    for view in views:write_csv(out/f'{view}.csv',tables[view])
    write_csv(out/'paired_all_views.csv',pairs);write_csv(out/'new_offered_jobs.csv',offered);write_csv(out/'cumulative_offered_jobs.csv',cumulative_offered)
    save(out/'cumulative_witnesses.json',cumulative_witnesses);save(out/'independent_checks.json',checks)
    strata=[]
    for view in views:
        for dimension in ['all','environment','seed','regime','condition']:
            values=['all'] if dimension=='all' else sorted({p[dimension] for p in prior_problems})
            for value in values:
                subset=tables[view] if dimension=='all' else [p for p in tables[view] if p[dimension]==value]
                strata.append(dict(view=view,dimension=dimension,value=value,**summarize(subset)))
    write_csv(out/'strata.csv',strata)
    transitions=Counter((p['original_classification'],p['cumulative_classification']) for p in pairs)
    selected_pairs=[p for p in pairs if p['supplemented']]
    summary=dict(calls=50,reference_pairs=180,cases=len(cases),checks=len(checks),checks_by_target=dict(Counter(c['check_target'] for c in checks)),new_offered_rows=600,new_accepted=sum(o['accepted'] for o in offered),cumulative_offered_rows=2160,cumulative_accepted=sum(o['accepted'] for o in cumulative_offered),views={v:summarize(tables[v]) for v in views},
        transitions=[dict(original=a,cumulative=b,problems=n) for (a,b),n in sorted(transitions.items())],
        original_open_F=50,new_standalone_certified=sum(interval(r)[0]==interval(r)[1] for r in rows),new_solver_statuses=dict(Counter(str(r['solver_status']) for r in rows)),
        newly_closed_cumulative=sum(p['cumulative_lower']==p['cumulative_upper'] for p in selected_pairs),
        newly_closed_logic_only=sum(r['supplemented'] and r['full_lower']==r['full_upper'] for r in tables['I1_logic_only']),
        raw_new_lower_worse=sum(p['new_lower']<p['old_lower'] for p in selected_pairs),raw_new_upper_worse=sum(p['new_upper']>p['old_upper'] for p in selected_pairs),
        cumulative_old_witness_count=sum(p['lower_witness']=='F_original' for p in pairs),cumulative_new_witness_count=sum(p['lower_witness']=='F60' for p in pairs),strata=strata)
    save(out/'summary.json',summary)
    save(BASE/'local_evidence_check.json',dict(passed=True,calls=50,reference_pairs=180,checks=len(checks),new_offered_rows=600,cumulative_offered_rows=2160,all_classifications_recomputed=True,contradictions=0,frozen_files=len(json.loads((BASE/'frozen_hashes.json').read_text())),generic_evidence_check='unresolved',integrity_status='unavailable',scope='local deterministic identity/coverage/arithmetic checks; not a formal audit or independent dual proof'))
    print(json.dumps({k:v for k,v in summary.items() if k!='strata'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()

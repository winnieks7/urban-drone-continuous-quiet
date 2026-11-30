"""Complete deterministic collection; uncertainty and zero results remain explicit."""
import csv, json
from collections import Counter
from interaction_core import *
from run_interaction import key, compare, verify

def save(p,x): p.write_text(json.dumps(x,indent=2)+'\n')
def csvwrite(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def aggregate(rows,dimension='all',value='all'):
    counts=Counter(r['classification'] for r in rows)
    return dict(dimension=dimension,value=value,problems=len(rows),positive=counts['positive'],zero=counts['zero'],unresolved=counts['unresolved'],
                delta_lower_sum=sum(r['delta_lower'] for r in rows),delta_upper_sum=sum(r['delta_upper'] for r in rows),
                full_lower_sum=sum(r['full_lower'] for r in rows),full_upper_sum=sum(r['full_upper'] for r in rows),
                relaxed_lower_sum=sum(r['relaxed_lower'] for r in rows),relaxed_upper_sum=sum(r['relaxed_upper'] for r in rows),
                full_certified=sum(r['full_lower']==r['full_upper'] for r in rows),relaxed_certified=sum(r['relaxed_lower']==r['relaxed_upper'] for r in rows),
                relaxed_model_violations=sum(not r['relaxed_model_quiet_passed'] for r in rows),relaxed_continuous_violations=sum(not r['relaxed_continuous_quiet_passed'] for r in rows))
def main():
    verify();design=json.loads((BASE/'design.json').read_text());assert len(design['problems'])==180
    results=[];pairs=[];checks=[];offered=[];completed=[]
    refs={key(r):r for r in json.loads((BASE/'full_reference.json').read_text())}
    for case in design['cases']:
        p=BASE/'runs'/case['environment']/f"s{case['seed']}"
        c=json.loads((p/'completion.json').read_text());assert c['records']==6 and c['all_checks_passed'];completed.append(c)
        results.extend(json.loads(x) for x in (p/'results.jsonl').read_text().splitlines())
        pairs.extend(json.loads((p/'pairs.json').read_text()))
        checks.extend(json.loads(x) for x in (p/'checks.jsonl').read_text().splitlines())
        offered.extend(json.loads((p/'all_offered_jobs.json').read_text()))
    index={key(r):r for r in results};assert len(results)==len(index)==180
    assert set(index)==set(refs)=={key(r) for r in design['problems']}
    assert len(pairs)==len({key(p) for p in pairs})==180
    cindex={(key(c),c['check_target']):c for c in checks};assert len(cindex)==len(checks)
    for p in pairs:
        r=index[key(p)];full=refs[key(p)];assert all(p[k]==v for k,v in compare(full,r).items())
        targets=['relaxed_returned','full_reference','relaxed_heuristic']+(['relaxed_raw_milp'] if r['raw_milp'] is not None else [])
        for t in targets:
            c=cindex[(key(p),t)];assert c['passed'] and c['singleton_eligibility']['passed']
        assert p['relaxed_continuous_quiet_passed']==(cindex[(key(p),'relaxed_returned')]['certified_minimum_quiet_seconds']>=r['singleton_quiet_seconds']-1e-7)
        assert p['relaxed_model_quiet_passed']==r['joint_quiet_diagnostic']['padded_model_passed']
        assert r['capacity_certified']==(p['relaxed_lower']==p['relaxed_upper'])
        if p['classification']=='positive':assert not p['relaxed_model_quiet_passed']
    assert len(checks)==sum(3+(r['raw_milp'] is not None) for r in results)
    assert len(offered)==len({(key(j),j['job']) for j in offered})==2160
    input_instances={e:{(i['seed'],i['regime']):i for i in json.loads((CITY/'unseen/inputs'/e/'options.json').read_text())['instances']} for e in ENVS}
    for r in results:
        jobs=[j for j in offered if key(j)==key(r)];assert len(jobs)==12
        originals=input_instances[r['environment']][(r['seed'],r['regime'])]['jobs']
        selected={s['job']:s for s in r['schedule']}
        assert {j['job'] for j in jobs if j['accepted']}==set(selected)
        for j in jobs:
            original=originals[j['job']]
            assert (j['destination'],j['release'],j['due'])==(original['destination_node'],original['release'],original['due'])
            if j['accepted']:assert j['route']==selected[j['job']]['route'] and j['departure']==selected[j['job']]['departure']
    out=BASE/'summary';out.mkdir(exist_ok=True)
    pairs.sort(key=lambda p:p['index'])
    strata=[aggregate(pairs)]
    for dimension in ['environment','seed','regime','condition']:
        for v in sorted({p[dimension] for p in pairs}):strata.append(aggregate([p for p in pairs if p[dimension]==v],dimension,v))
    csvwrite(out/'paired_capacity.csv',pairs);csvwrite(out/'strata.csv',strata);csvwrite(out/'all_offered_jobs.csv',offered)
    csvwrite(out/'quiet_diagnostic_counts.csv',[dict(classification=label,**{k:v for k,v in aggregate([p for p in pairs if p['classification']==label]).items() if k not in ['dimension','value']}) for label in ['positive','zero','unresolved']])
    summary=dict(records=180,cases=30,exploratory_seen_instances=True,checks=len(checks),checks_by_target=dict(Counter(c['check_target'] for c in checks)),offered_rows=len(offered),accepted=sum(j['accepted'] for j in offered),rejected=sum(not j['accepted'] for j in offered),all=aggregate(pairs),strata=strata,
        solver_statuses=dict(Counter(str(r['solver_status']) for r in results)),analytic_empty=sum(r['solve_kind']=='analytic_no_options' for r in results),
        relaxed_lower_below_full_lower=sum(p['relaxed_lower']<p['full_lower'] for p in pairs),
        padded_only_violations=sum(not p['relaxed_model_quiet_passed'] and p['relaxed_continuous_quiet_passed'] for p in pairs),
        scope='Within frozen conservative model and fixed route library; no cross-batch speed or physical welfare claim.')
    save(out/'summary.json',summary)
    save(out/'independent_checks.json',checks)
    first={label:next((p for p in pairs if p['classification']==label),None) for label in ['positive','zero','unresolved']}
    save(out/'illustrative_cases.json',{label:None if p is None else dict(pair=p,relaxed=index[key(p)],full=refs[key(p)]) for label,p in first.items()})
    save(BASE/'local_evidence_check.json',dict(passed=True,records=180,cases=30,checks=len(checks),check_targets_unique=True,offered_rows=2160,pair_classifications_recomputed=True,frozen_hashes_checked=len(json.loads((BASE/'frozen_hashes.json').read_text())),generic_evidence_check='unresolved',integrity_status='unavailable',scope='Local deterministic coverage/identity/metric check, not formal experiment-audit and not independent dual-bound proof.'))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

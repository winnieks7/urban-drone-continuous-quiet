"""Descriptive paired comparisons. Never pool schedules/bounds across methods."""
import csv, itertools, json
from collections import Counter
from common import BASE, CITY, ARMS, CONDITIONS
import numpy as np


def dumpcsv(out, name, rows):
    with (out / f'{name}.csv').open('w') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def readrows(path): return [json.loads(l) for l in path.read_text().splitlines()]


def counterfactual(rows, dataset):
    result = []
    for r in rows:
        raw = r.get('raw_milp'); policies = r['greedy'].get('policies', [])
        h = r['heuristic_metrics']['served']; lo = r['metrics']['served']; up = r['capacity_upper']
        result.append(dict(dataset=dataset, environment=r['environment'], seed=r['seed'], regime=r['regime'], condition=r['condition'],
            returned_lower=lo, returned_upper=up, raw_lower=None if raw is None else raw['metrics']['served'],
            raw_upper=r.get('raw_solver_capacity_upper'), active_jobs=r['preprocess']['active_jobs'],
            no_external_fallback_lower=None if raw is None else raw['metrics']['served'],
            fallback_lower_gain=None if raw is None else lo-raw['metrics']['served'],
            no_active_jobs_upper=r.get('raw_solver_capacity_upper'),
            active_jobs_upper_gain=None if raw is None else raw['capacity_upper']-up,
            greedy_only_lower=h, greedy_only_upper=r['preprocess']['active_jobs'],
            greedy_only_certified=h == r['preprocess']['active_jobs'],
            greedy_seconds=r['greedy']['seconds'], policy_count=len(policies),
            policy0_lower=next((p['served'] for p in policies if p['policy'] == 0), None),
            policy1_lower=next((p['served'] for p in policies if p['policy'] == 1), None),
            policy2_lower=next((p['served'] for p in policies if p['policy'] == 2), None),
            policy3_lower=next((p['served'] for p in policies if p['policy'] == 3), None)))
    return result


def main():
    done = json.loads((BASE / 'runs/completion.json').read_text()); assert done['records'] == 1080
    rows = readrows(BASE / 'runs/raw_results.jsonl'); design = json.loads((BASE / 'design.json').read_text())
    out = BASE / 'summary'; out.mkdir(exist_ok=False)
    index = {(r['environment'], r['seed'], r['regime'], r['condition'], r['algorithm']): r for r in rows}
    assert len(rows) == len(index) == 1080
    expected = {(*[p[k] for k in ['environment', 'seed', 'regime', 'condition']], arm) for p in design['problems'] for arm in ARMS}
    assert set(index) == expected
    for r in rows:
        p = design['problems'][r['problem_index']]
        assert p['order'][r['order_position']] == r['algorithm']
        assert 0 <= r['metrics']['served'] <= r['capacity_upper'] <= 12
    stats = []
    for arm, condition in itertools.product(ARMS, ['all'] + CONDITIONS):
        rr = [r for r in rows if r['algorithm'] == arm and (condition == 'all' or r['condition'] == condition)]
        times = np.asarray([r['pipeline_seconds'] for r in rr])
        stats.append(dict(algorithm=arm, condition=condition, records=len(rr), capacity_certified=sum(r['capacity_certified'] for r in rr),
            solver_optimal=sum(r['solver_status'] == 0 for r in rr), timeouts=sum(r['solver_status'] == 1 for r in rr),
            analytic_empty=sum(r['solve_kind'] == 'analytic_no_options' for r in rr),
            preprocessing_budget_exhausted=sum(r['solve_kind'] == 'preprocessing_budget_exhausted' for r in rr),
            capacity_lower_sum=sum(r['metrics']['served'] for r in rr), capacity_upper_sum=sum(r['capacity_upper'] for r in rr),
            gap_sum=sum(r['capacity_upper']-r['metrics']['served'] for r in rr),
            pipeline_seconds_sum=float(times.sum()), pipeline_seconds_median=float(np.median(times)), pipeline_seconds_p90=float(np.quantile(times,.9)),
            fallback_count=sum(r['solution_source'] == 'verified_greedy_bound' for r in rr)))
    contrasts = [(ARMS[0],ARMS[1]), (ARMS[1],ARMS[2]), (ARMS[2],ARMS[3]), (ARMS[0],ARMS[3])]
    pairs = []
    for aa, bb in contrasts:
        for key in sorted({k[:-1] for k in index}):
            a, b = index[(*key,aa)], index[(*key,bb)]
            al, au, bl, bu = a['metrics']['served'], a['capacity_upper'], b['metrics']['served'], b['capacity_upper']
            pairs.append(dict(zip(['environment','seed','regime','condition'],key), contrast=f'{aa}_to_{bb}',
                a_lower=al, a_upper=au, b_lower=bl, b_upper=bu, lower_change=bl-al, upper_change=bu-au, gap_change=(bu-bl)-(au-al),
                a_certified=a['capacity_certified'], b_certified=b['capacity_certified'], a_seconds=a['pipeline_seconds'], b_seconds=b['pipeline_seconds'],
                seconds_change=b['pipeline_seconds']-a['pipeline_seconds']))
    contrasts_summary = []
    for aa, bb in contrasts:
        name = f'{aa}_to_{bb}'
        for cond in ['all'] + CONDITIONS:
            rr = [r for r in pairs if r['contrast'] == name and (cond == 'all' or r['condition'] == cond)]
            contrasts_summary.append(dict(contrast=name, condition=cond, records=len(rr),
                lower_better=sum(r['lower_change']>0 for r in rr), lower_equal=sum(r['lower_change']==0 for r in rr), lower_worse=sum(r['lower_change']<0 for r in rr),
                gap_smaller=sum(r['gap_change']<0 for r in rr), gap_equal=sum(r['gap_change']==0 for r in rr), gap_larger=sum(r['gap_change']>0 for r in rr),
                certificates_gained=sum(not r['a_certified'] and r['b_certified'] for r in rr), certificates_lost=sum(r['a_certified'] and not r['b_certified'] for r in rr),
                faster=sum(r['seconds_change']<0 for r in rr), slower=sum(r['seconds_change']>0 for r in rr),
                lower_change_sum=sum(r['lower_change'] for r in rr), upper_change_sum=sum(r['upper_change'] for r in rr), gap_change_sum=sum(r['gap_change'] for r in rr)))
    # Descriptive cluster summaries: six repeated demand seeds, no independent-instance p-values.
    seed_summary = []
    for arm, seed in itertools.product(ARMS, range(701,707)):
        rr = [r for r in rows if r['algorithm']==arm and r['seed']==seed]
        seed_summary.append(dict(algorithm=arm, seed=seed, problems=len(rr), lower_sum=sum(r['metrics']['served'] for r in rr),
            upper_sum=sum(r['capacity_upper'] for r in rr), gap_sum=sum(r['capacity_upper']-r['metrics']['served'] for r in rr),
            certified=sum(r['capacity_certified'] for r in rr), pipeline_seconds_sum=sum(r['pipeline_seconds'] for r in rr)))
    offered, checks = [], []
    for case in design['cases']:
        folder = BASE / 'runs' / case['environment'] / f"s{case['seed']}"
        offered += json.loads((folder / 'all_offered_jobs.json').read_text())
        checks += json.loads((folder / 'independent_checks.json').read_text())['checks']
    assert len(offered)==12960 and len(checks)==done['checks']
    assert all(r['passed'] for r in checks)
    expected_checks = set()
    for r in rows:
        key = tuple(r[k] for k in ['environment','seed','regime','condition','algorithm'])
        expected_checks.add((*key,'returned'))
        if r.get('raw_milp') is not None: expected_checks.add((*key,'raw_milp'))
        if r.get('heuristic_chosen') is not None: expected_checks.add((*key,'heuristic'))
    actual_checks = {tuple(r[k] for k in ['environment','seed','regime','condition','algorithm','check_target']) for r in checks}
    assert len(checks)==len(actual_checks) and actual_checks==expected_checks
    old = [r for r in readrows(CITY / 'presolve/runs/raw_results.jsonl') if r['algorithm']=='reduced_bound']
    new = [r for r in rows if r['algorithm']==ARMS[3]]
    assert len(old)==len(new)==270
    cf = counterfactual(old, 'historical_auto_threads') + counterfactual(new, 'current_threads1')
    cf_summary=[]
    for dataset, condition in itertools.product(['historical_auto_threads','current_threads1'],['all']+CONDITIONS):
        rr=[r for r in cf if r['dataset']==dataset and (condition=='all' or r['condition']==condition)]
        cf_summary.append(dict(dataset=dataset,condition=condition,records=len(rr),
            fallback_helped=sum((r['fallback_lower_gain'] or 0)>0 for r in rr),fallback_gain_sum=sum(r['fallback_lower_gain'] or 0 for r in rr),
            active_upper_helped=sum((r['active_jobs_upper_gain'] or 0)>0 for r in rr),active_upper_gain_sum=sum(r['active_jobs_upper_gain'] or 0 for r in rr),
            greedy_lower_sum=sum(r['greedy_only_lower'] for r in rr),greedy_certified=sum(r['greedy_only_certified'] for r in rr),
            best_over_policy0_cases=sum(r['policy0_lower'] is not None and r['greedy_only_lower']>r['policy0_lower'] for r in rr),
            best_over_policy0_gain=sum(r['greedy_only_lower']-r['policy0_lower'] for r in rr if r['policy0_lower'] is not None)))
    dumpcsv(out,'method_summary',stats); dumpcsv(out,'paired_comparison',pairs); dumpcsv(out,'contrast_summary',contrasts_summary)
    dumpcsv(out,'by_seed',seed_summary); dumpcsv(out,'all_offered_jobs',offered); dumpcsv(out,'counterfactual_records',cf); dumpcsv(out,'counterfactual_summary',cf_summary)
    regressions=[r for r in pairs if r['lower_change']<0 or r['upper_change']>0 or r['gap_change']>0]
    if regressions: dumpcsv(out,'quality_regressions',regressions)
    result=dict(records=1080,problems=270,cases=30,independent_demand_seeds=6,method_summary=stats,
        contrast_summary=contrasts_summary,by_seed=seed_summary,checks=len(checks),checks_by_target=dict(Counter(r['check_target'] for r in checks)),
        offered_rows=len(offered),quality_regression_rows=len(regressions),counterfactual_summary=cf_summary,
        order_counts={a:dict(Counter(r['order_position'] for r in rows if r['algorithm']==a)) for a in ARMS},
        scientific_pooling_performed=False,
        caveat='Fixed seen benchmark. Screening arm bundles safe deletion, required remapping, rebuilt envelope and active-job upper bound. C1->C2 bundles construction time and external fallback. C2->C3 changes cutoff plus resulting solver trajectory; pipeline timing is descriptive, not strict end-to-end budget or measured CPU time. Counterfactuals are saved-record descriptions, not re-solved ablations. Policy counts are not full plan witnesses.')
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__': main()

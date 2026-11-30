"""Descriptive paired comparisons. Never pool schedules/bounds across methods."""
import csv, itertools, json
from collections import Counter
from shared import BASE, CITY, ARMS, CONDITIONS
import numpy as np


def dumpcsv(out, name, rows):
    with (out / f'{name}.csv').open('w') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def readrows(path): return [json.loads(l) for l in path.read_text().splitlines()]


def main():
    done = json.loads((BASE / 'runs/completion.json').read_text()); assert done['records'] == 540
    rows = readrows(BASE / 'runs/raw_results.jsonl'); design = json.loads((BASE / 'design.json').read_text())
    out = BASE / 'summary'; out.mkdir(exist_ok=False)
    index = {(r['environment'], r['seed'], r['regime'], r['condition'], r['algorithm']): r for r in rows}
    assert len(rows) == len(index) == 540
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
    contrasts = [(ARMS[0],ARMS[1])]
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
    for arm, seed in itertools.product(ARMS, range(801,807)):
        rr = [r for r in rows if r['algorithm']==arm and r['seed']==seed]
        seed_summary.append(dict(algorithm=arm, seed=seed, problems=len(rr), lower_sum=sum(r['metrics']['served'] for r in rr),
            upper_sum=sum(r['capacity_upper'] for r in rr), gap_sum=sum(r['capacity_upper']-r['metrics']['served'] for r in rr),
            certified=sum(r['capacity_certified'] for r in rr), pipeline_seconds_sum=sum(r['pipeline_seconds'] for r in rr)))
    offered, checks = [], []
    for case in design['cases']:
        folder = BASE / 'runs' / case['environment'] / f"s{case['seed']}"
        offered += json.loads((folder / 'all_offered_jobs.json').read_text())
        checks += json.loads((folder / 'independent_checks.json').read_text())['checks']
    assert len(offered)==6480 and len(checks)==done['checks']
    assert all(r['passed'] for r in checks)
    expected_checks = set()
    for r in rows:
        key = tuple(r[k] for k in ['environment','seed','regime','condition','algorithm'])
        expected_checks.add((*key,'returned'))
        if r.get('raw_milp') is not None: expected_checks.add((*key,'raw_milp'))
        if r.get('heuristic_chosen') is not None: expected_checks.add((*key,'heuristic'))
    actual_checks = {tuple(r[k] for k in ['environment','seed','regime','condition','algorithm','check_target']) for r in checks}
    assert len(checks)==len(actual_checks) and actual_checks==expected_checks
    strata=[]
    for dimension, values in [('seed',range(801,807)), ('condition',CONDITIONS)]:
        for value in values:
            rr=[r for r in pairs if r[dimension]==value]
            cd=sum(int(r['b_certified'])-int(r['a_certified']) for r in rr)
            gd=sum(r['gap_change'] for r in rr)
            label=('reversal' if cd<0 or gd>0 else 'both_improved' if cd>0 and gd<0
                   else 'both_tied' if cd==0 and gd==0 else 'one_improved_other_tied')
            strata.append(dict(dimension=dimension,value=value,problems=len(rr),certificate_change=cd,gap_change=gd,label=label))
    allp=contrasts_summary[0]
    aggregate=allp['certificates_gained']>allp['certificates_lost'] and allp['gap_change_sum']<0
    replication=('consistent_same_city' if aggregate and all(r['label']!='reversal' for r in strata)
                 else 'partial_replication' if aggregate else 'joint_advantage_not_fully_replicated')
    dumpcsv(out,'replication_strata',strata)
    dumpcsv(out,'method_summary',stats); dumpcsv(out,'paired_comparison',pairs); dumpcsv(out,'contrast_summary',contrasts_summary)
    dumpcsv(out,'by_seed',seed_summary); dumpcsv(out,'all_offered_jobs',offered)
    regressions=[r for r in pairs if r['lower_change']<0 or r['upper_change']>0 or r['gap_change']>0]
    if regressions: dumpcsv(out,'quality_regressions',regressions)
    result=dict(records=540,problems=270,cases=30,independent_demand_seeds=6,method_summary=stats,
        contrast_summary=contrasts_summary,by_seed=seed_summary,checks=len(checks),checks_by_target=dict(Counter(r['check_target'] for r in checks)),
        offered_rows=len(offered),quality_regression_rows=len(regressions),replication_classification=replication,replication_strata=strata,input_diagnostics=json.loads((BASE/'input_diagnostics.json').read_text()),
        order_counts={a:dict(Counter(r['order_position'] for r in rows if r['algorithm']==a)) for a in ARMS},
        scientific_pooling_performed=False,
        caveat='New demand seeds 801–806 from the same city, fixed receiver/source/route-generation rules; now consumed validation seeds. No historical schedule pooling. C0 and C3 are unchanged. Pipeline time excludes shared preparation and independent checks, and is not a hard 10-second end-to-end budget or measured CPU time.')
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__': main()

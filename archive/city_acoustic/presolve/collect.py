"""Separate unpooled method comparison from uniform scientific evidence pooling."""
from pathlib import Path
import sys,json,copy,csv,itertools
from collections import defaultdict
import numpy as np
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE));sys.path.insert(1,str(BASE.parent))
from run import coverage,independent
from solve_city import prepare,valid,metrics
from check_city import reconstruct

def dumpcsv(out,name,rows):
    with (out/f'{name}.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

def main():
    assert json.loads((BASE/'runs/completion.json').read_text())['records']==540
    rows=[json.loads(l) for l in (BASE/'runs/raw_results.jsonl').read_text().splitlines()];out=BASE/'summary';out.mkdir(exist_ok=False)
    stats=[];paired=[];index={(r['environment'],r['seed'],r['regime'],r['condition'],r['algorithm']):r for r in rows}
    for alg,cond in itertools.product(['plain','reduced_bound'],['all','q0','q6_r8','q6_r32']):
        rr=[r for r in rows if r['algorithm']==alg and (cond=='all' or r['condition']==cond)];times=np.asarray([r['pipeline_seconds'] for r in rr])
        stats.append(dict(algorithm=alg,condition=cond,records=len(rr),capacity_certified=sum(r['capacity_certified'] for r in rr),solver_optimal=sum(r['solver_status']==0 for r in rr),solver_timeouts=sum(r['solver_status']==1 for r in rr),analytic_empty=sum(r['solve_kind']=='analytic_no_options' for r in rr),preprocessing_budget_exhausted=sum(r['solve_kind']=='preprocessing_budget_exhausted' for r in rr),capacity_lower_sum=sum(r['metrics']['served'] for r in rr),capacity_upper_sum=sum(r['capacity_upper'] for r in rr),remaining_gap_sum=sum(r['capacity_upper']-r['metrics']['served'] for r in rr),pipeline_seconds_sum=float(times.sum()),pipeline_seconds_median=float(np.median(times)),pipeline_seconds_p90=float(np.quantile(times,.9))))
    for key in sorted({k[:-1] for k in index}):
        a=index[(*key,'plain')];b=index[(*key,'reduced_bound')];ga=a['capacity_upper']-a['metrics']['served'];gb=b['capacity_upper']-b['metrics']['served']
        paired.append(dict(zip(['environment','seed','regime','condition'],key),plain_lower=a['metrics']['served'],plain_upper=a['capacity_upper'],enhanced_lower=b['metrics']['served'],enhanced_upper=b['capacity_upper'],lower_change=b['metrics']['served']-a['metrics']['served'],upper_change=b['capacity_upper']-a['capacity_upper'],gap_change=gb-ga,plain_certified=a['capacity_certified'],enhanced_certified=b['capacity_certified'],plain_seconds=a['pipeline_seconds'],enhanced_seconds=b['pipeline_seconds'],original_options=b['preprocess']['original_options'],retained_options=b['preprocess']['retained_options'],greedy_lower=b['greedy']['served'],filter_seconds=b['preprocess_seconds'],greedy_seconds=b['greedy']['seconds'],solver_status=b['solver_status'],solve_kind=b['solve_kind']))
    dumpcsv(out,'method_summary',stats);dumpcsv(out,'paired_comparison',paired)
    old_raw=[json.loads(l) for l in (BASE.parent/'coverage/runs/raw_results.jsonl').read_text().splitlines()]
    old_merged=[json.loads(l) for l in (BASE.parent/'coverage/summary/results.jsonl').read_text().splitlines()]
    sources=defaultdict(list)
    for source,rr in [('coverage_raw',old_raw),('coverage_merged',old_merged),('new',rows)]:
        for r in rr:
            name=source if source!='new' else r['algorithm']
            sources[(r['environment'],r['seed'])].append((name,r))
    pooled=[];checks=[];offered=[]
    rank={'q0':0,'q6_r8':1,'q6_r32':2};envs=list(dict.fromkeys(r['environment'] for r in rows))
    for (env,seed),case in sources.items():
        folder=BASE.parent/'coverage/inputs'/env;original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
        dests={str(j['destination_node']) for j in next(i for i in original['instances'] if i['seed']==seed)['jobs']}
        cache={(d,k):reconstruct(original,city,r) for d,rs in original['routes'].items() if d in dests for k,r in enumerate(rs)}
        for regime in ['finite_burst','periodic_burst','periodic_flow']:
            group=[(source,r) for source,r in case if r['regime']==regime];assert len(group)==12
            inst=next(i for i in original['instances'] if i['seed']==seed and i['regime']==regime);base,_=coverage.configure(original,regime,'q0');data=prepare(base,inst)
            donors=[]
            for source,r in group:
                donors.append((source,r['condition'],'returned',r['chosen']))
                if source=='reduced_bound':
                    donors.append((source,r['condition'],'heuristic',r['heuristic_chosen']))
                    if r['raw_milp'] is not None:donors.append((source,r['condition'],'raw_milp',r['raw_milp']['chosen']))
            donors=sorted(donors,key=lambda d:-len(d[3]))
            for condition in rank:
                master,q=coverage.configure(original,regime,condition)
                for source,source_condition,component,chosen in donors:
                    if valid(master,inst,data,chosen,'joint',q):break
                else:raise AssertionError('No feasible saved witness')
                upper_source,upper_record=min([(s,r) for s,r in group if rank[r['condition']]<=rank[condition]],key=lambda sr:sr[1]['capacity_upper'])
                m=metrics(master,inst,data,chosen);upper=upper_record['capacity_upper'];assert m['served']<=upper
                r=dict(instance=inst['id'],seed=seed,environment=env,regime=regime,condition=condition,method='joint',algorithm='pooled_capacity',quiet_seconds=q,periodic=master['cfg']['periodic'],protected_count=len(master['cfg']['quiet_receiver_ids']),status=None,solver_status=None,solve_kind='pooled_capacity',objective_kind='capacity',objective=-m['served'],chosen=chosen,schedule=[data['opts'][k] for k in chosen],metrics=m,capacity_upper=upper,capacity_certified=m['served']==upper,witness_source=dict(source=source,condition=source_condition,component=component),capacity_upper_source=dict(source=upper_source,condition=upper_record['condition']))
                checked=independent(master,city,r,cache);checks.append(checked);pooled.append(r)
                accepted={s['job']:s for s in r['schedule']}
                for job in inst['jobs']:
                    a=accepted.get(job['id']);offered.append(dict(environment=env,seed=seed,regime=regime,condition=condition,job=job['id'],destination=job['destination_node'],release=job['release'],due=job['due'],accepted=a is not None,departure=None if a is None else a['departure'],route=None if a is None else a['route']))
    assert len(pooled)==270 and len(offered)==3240
    (out/'pooled_results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in pooled));(out/'pooled_independent_checks.json').write_text(json.dumps(dict(records=len(checks),checks=checks),indent=2)+'\n');dumpcsv(out,'all_offered_jobs',offered)
    groups=[];idx={(r['environment'],r['seed'],r['regime'],r['condition']):r for r in pooled};regimes=['finite_burst','periodic_burst','periodic_flow'];conditions=list(rank)
    for env,regime,condition in itertools.product(envs,regimes,conditions):
        rr=[idx[(env,seed,regime,condition)] for seed in range(701,707)]
        groups.append(dict(environment=env,regime=regime,condition=condition,offered=72,capacity_lower=sum(r['metrics']['served'] for r in rr),capacity_upper=sum(r['capacity_upper'] for r in rr),capacity_certified=sum(r['capacity_certified'] for r in rr)))
    differences=[]
    def difference(a,b,kind,env,seed,regime,condition,nonnegative=False):
        lo=a['metrics']['served']-b['capacity_upper'];hi=a['capacity_upper']-b['metrics']['served']
        if nonnegative:lo=max(0,lo)
        assert lo<=hi
        differences.append(dict(kind=kind,environment=env,seed=seed,regime=regime,condition=condition,lower=lo,upper=hi))
    for env,seed in itertools.product(envs,range(701,707)):
        for condition in conditions:
            difference(idx[(env,seed,'finite_burst',condition)],idx[(env,seed,'periodic_burst',condition)],'finite_minus_periodic_burst',env,seed,'burst',condition)
            difference(idx[(env,seed,'periodic_flow',condition)],idx[(env,seed,'periodic_burst',condition)],'flow_minus_burst',env,seed,'periodic',condition)
        for regime in regimes:
            difference(idx[(env,seed,regime,'q6_r8')],idx[(env,seed,regime,'q6_r32')],'coverage_cost',env,seed,regime,'r8_minus_r32',True)
            for condition in conditions[1:]:difference(idx[(env,seed,regime,'q0')],idx[(env,seed,regime,condition)],'quiet_cost',env,seed,regime,condition,True)
    for seed,regime,condition in itertools.product(range(701,707),regimes,conditions):difference(idx[('road_west_fleet4',seed,regime,condition)],idx[('road_west',seed,regime,condition)],'fleet_gain','road_west_4_minus_2',seed,regime,condition,True)
    dg=defaultdict(list)
    for r in differences:dg[(r['kind'],r['environment'],r['regime'],r['condition'])].append(r)
    aggregate=[dict(zip(['kind','environment','regime','condition'],key),lower=sum(r['lower'] for r in rr),upper=sum(r['upper'] for r in rr)) for key,rr in dg.items()]
    dumpcsv(out,'capacity_summary',groups);dumpcsv(out,'differences_by_seed',differences);dumpcsv(out,'aggregate_differences',aggregate)
    result=dict(new_records=540,independent_seeds=6,method_summary=stats,paired=dict(records=len(paired),lower_better=sum(r['lower_change']>0 for r in paired),lower_equal=sum(r['lower_change']==0 for r in paired),lower_worse=sum(r['lower_change']<0 for r in paired),gap_smaller=sum(r['gap_change']<0 for r in paired),gap_equal=sum(r['gap_change']==0 for r in paired),gap_larger=sum(r['gap_change']>0 for r in paired)),pooled_capacity_certified=sum(r['capacity_certified'] for r in pooled),pooled_unresolved=sum(not r['capacity_certified'] for r in pooled),pooled_groups=groups,pooled_differences=aggregate,all_pooled_checked=True,offered_rows=len(offered),scope='Unpooled algorithm comparison; pooled scientific capacities separately include history. Same six previously seen demand seeds, not independent new validation.')
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['pooled_groups','pooled_differences']}))

if __name__=='__main__':main()

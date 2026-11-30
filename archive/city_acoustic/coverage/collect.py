"""Uniform saved-witness closure within environment/seed/regime; honest intervals."""
from pathlib import Path
import sys,json,copy,itertools,csv
from collections import defaultdict
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE.parent))
from solve_city import prepare,valid,metrics
from check_city import reconstruct,check
from run import configure

def main():
    run=BASE/'runs';completion=json.loads((run/'completion.json').read_text());assert completion['records']==270
    raw=[json.loads(x) for x in (run/'raw_results.jsonl').read_text().splitlines()];by_case=defaultdict(list)
    for r in raw:by_case[(r['environment'],r['seed'])].append(r)
    merged=[];checks=[];witness_count=upper_tightened=0;offered=[]
    rank={'q0':0,'q6_r8':1,'q6_r32':2}
    for (env,seed),case in by_case.items():
        folder=BASE/'inputs'/env;original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
        dests={str(j['destination_node']) for j in next(i for i in original['instances'] if i['seed']==seed)['jobs']}
        cache={(d,i):reconstruct(original,city,r) for d,rs in original['routes'].items() if d in dests for i,r in enumerate(rs)}
        for regime in ['finite_burst','periodic_burst','periodic_flow']:
            rows=[r for r in case if r['regime']==regime];assert len(rows)==3
            base,_=configure(original,regime,'q0');inst=next(i for i in original['instances'] if i['seed']==seed and i['regime']==regime);data=prepare(base,inst)
            for target in rows:
                master,q=configure(original,regime,target['condition']);r=copy.deepcopy(target);best=target
                for candidate in sorted(rows,key=lambda a:(-a['metrics']['served'],a['metrics']['latency_seconds'])):
                    if candidate['metrics']['served']<=best['metrics']['served']:break
                    if valid(master,inst,data,candidate['chosen'],'joint',q):best=candidate;break
                if best is not target:
                    assert target['status']==1
                    for key in ['chosen','schedule']:r[key]=copy.deepcopy(best[key])
                    r['metrics']=metrics(master,inst,data,r['chosen']);r['objective']=-r['metrics']['served'];r['solution_source']='verified_saved_witness'
                    r['witness_source']={k:best[k] for k in ['environment','seed','regime','condition']};witness_count+=1
                supersets=[a for a in rows if rank[a['condition']]<=rank[r['condition']]]
                bound=min(supersets,key=lambda a:a['capacity_upper']);r['capacity_upper']=bound['capacity_upper'];r['capacity_upper_source']={k:bound[k] for k in ['environment','seed','regime','condition']}
                upper_tightened+=r['capacity_upper']<target['capacity_upper']
                r.update(raw_capacity_upper=target['capacity_upper'],raw_served=target['metrics']['served'],raw_objective=target['objective'],raw_solver_gap=target['gap'],raw_solver_dual_bound=target['dual_bound'])
                r['dual_bound']=-r['capacity_upper'];r['gap']=(r['capacity_upper']-r['metrics']['served'])/max(r['metrics']['served'],1);r['capacity_certified']=r['metrics']['served']==r['capacity_upper']
                assert r['metrics']['served']<=r['capacity_upper'] and valid(master,inst,data,r['chosen'],'joint',q)
                checked=check(master,city,r,cache);checked.update(environment=env,seed=seed,regime=regime,condition=r['condition']);checks.append(checked);merged.append(r)
                accepted={s['job']:s for s in r['schedule']}
                for job in inst['jobs']:
                    a=accepted.get(job['id']);offered.append(dict(environment=env,seed=seed,regime=regime,condition=r['condition'],job=job['id'],destination=job['destination_node'],release=job['release'],due=job['due'],accepted=a is not None,departure=None if a is None else a['departure'],route=None if a is None else a['route']))
    assert len(merged)==270 and all(c['passed'] for c in checks)
    out=BASE/'summary';out.mkdir(exist_ok=False)
    (out/'results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in merged));(out/'independent_checks.json').write_text(json.dumps(dict(records=len(checks),checks=checks),indent=2)+'\n')
    index={(r['environment'],r['seed'],r['regime'],r['condition']):r for r in merged}
    envs=list(dict.fromkeys(r['environment'] for r in merged));regimes=['finite_burst','periodic_burst','periodic_flow'];conditions=list(rank)
    groups=[]
    for env,regime,condition in itertools.product(envs,regimes,conditions):
        rr=[index[(env,seed,regime,condition)] for seed in range(701,707)]
        groups.append(dict(environment=env,regime=regime,condition=condition,offered=72,capacity_lower=sum(r['metrics']['served'] for r in rr),capacity_upper=sum(r['capacity_upper'] for r in rr),raw_optimal=sum(r['status']==0 for r in rr),capacity_certified=sum(r['capacity_certified'] for r in rr)))
    differences=[]
    def diff(a,b,kind,env,seed,regime,condition,nonnegative=False):
        low=a['metrics']['served']-b['capacity_upper'];high=a['capacity_upper']-b['metrics']['served']
        if nonnegative:low=max(0,low)
        assert low<=high
        differences.append(dict(kind=kind,environment=env,seed=seed,regime=regime,condition=condition,lower=low,upper=high))
    for env,seed in itertools.product(envs,range(701,707)):
        for condition in conditions:
            diff(index[(env,seed,'finite_burst',condition)],index[(env,seed,'periodic_burst',condition)],'finite_minus_periodic_burst',env,seed,'burst',condition)
            diff(index[(env,seed,'periodic_flow',condition)],index[(env,seed,'periodic_burst',condition)],'flow_minus_burst',env,seed,'periodic',condition)
        for regime in regimes:
            diff(index[(env,seed,regime,'q6_r8')],index[(env,seed,regime,'q6_r32')],'coverage_cost',env,seed,regime,'r8_minus_r32',True)
            for condition in conditions[1:]:diff(index[(env,seed,regime,'q0')],index[(env,seed,regime,condition)],'quiet_cost',env,seed,regime,condition,True)
    for seed,regime,condition in itertools.product(range(701,707),regimes,conditions):
        diff(index[('road_west_fleet4',seed,regime,condition)],index[('road_west',seed,regime,condition)],'fleet_gain','road_west_4_minus_2',seed,regime,condition,True)
    aggregate=[];dg=defaultdict(list)
    for d in differences:dg[(d['kind'],d['environment'],d['regime'],d['condition'])].append(d)
    for key,ds in dg.items():aggregate.append(dict(zip(['kind','environment','regime','condition'],key),lower=sum(d['lower'] for d in ds),upper=sum(d['upper'] for d in ds),positive_seeds=sum(d['lower']>0 for d in ds),negative_seeds=sum(d['upper']<0 for d in ds),zero_seeds=sum(d['lower']==d['upper']==0 for d in ds),unresolved_seeds=sum(d['lower']<=0<=d['upper'] and d['lower']!=d['upper'] for d in ds)))
    for name,rr in [('capacity_summary',groups),('differences_by_seed',differences),('aggregate_differences',aggregate),('all_offered_jobs',offered)]:
        with (out/f'{name}.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=rr[0]);w.writeheader();w.writerows(rr)
    summary=dict(raw_records=len(raw),cases=30,independent_demand_seeds=6,orders_per_seed=12,raw_optimal=sum(r['status']==0 for r in raw),raw_timeouts=sum(r['status']==1 for r in raw),raw_capacity_certified=sum(r['metrics']['served']==r['capacity_upper'] for r in raw),capacity_certified=sum(r['capacity_certified'] for r in merged),unresolved=sum(not r['capacity_certified'] for r in merged),witness_improvements=witness_count,upper_bound_tightenings=upper_tightened,seconds=sum(r['seconds'] for r in raw),all_raw_and_merged_checked=True,offered_job_rows=len(offered),groups=groups,differences=aggregate)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps({k:v for k,v in summary.items() if k not in ['groups','differences']}))

if __name__=='__main__':main()

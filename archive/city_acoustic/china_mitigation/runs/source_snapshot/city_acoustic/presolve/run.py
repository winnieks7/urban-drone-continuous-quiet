"""Full paired CPU experiment; algorithms never read each other's or old results."""
from pathlib import Path
import sys,json,time,itertools,argparse,shutil,copy
from concurrent.futures import ProcessPoolExecutor,as_completed
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE.parent));sys.path.insert(0,str(BASE.parent/'coverage'))
from solve_city import prepare
from check_city import reconstruct,check
# Load the frozen input configuration semantics without importing a same-name run module.
import importlib.util
spec=importlib.util.spec_from_file_location('coverage_run',BASE.parent/'coverage/run.py');coverage=importlib.util.module_from_spec(spec);spec.loader.exec_module(coverage)
from algorithm import plain,enhance

def independent(master,city,r,cache):
    adapted=copy.copy(r)
    if adapted['status'] is None:adapted['status']=0 # checker protocol only; never stored as solver status
    checked=check(master,city,adapted,cache)
    certified=r['metrics']['served']==r['capacity_upper']
    checked.update(environment=r.get('environment'),seed=r['seed'],regime=r.get('regime'),condition=r.get('condition'),algorithm=r.get('algorithm'),solver_status=r.get('solver_status',r['status']),solve_kind=r.get('solve_kind'),capacity_certified=certified,optimality_certified=certified)
    return checked

def one_case(environment,seed):
    folder=BASE.parent/'coverage/inputs'/environment;original=json.loads((folder/'options.json').read_text());city=json.loads((folder/'city.json').read_text())
    out=BASE/'runs'/environment/f's{seed}';out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(BASE.parent.parent/'refine-logs/CITY_SOUND_PRESOLVE_PLAN.md',out/'protocol.md')
    instances=[i for i in original['instances'] if i['seed']==seed];dests={str(j['destination_node']) for j in instances[0]['jobs']}
    cache={(d,k):reconstruct(original,city,r) for d,rs in original['routes'].items() if d in dests for k,r in enumerate(rs)}
    rows=[];checks=[];prepare_times=[];started=time.perf_counter()
    with (out/'results.jsonl').open('w') as f:
        for ri,inst in enumerate(instances):
            regime=inst['regime'];m,_=coverage.configure(original,regime,'q0');start=time.perf_counter();data=prepare(m,inst);prepare_times.append(dict(regime=regime,seconds=time.perf_counter()-start))
            for ci,condition in enumerate(['q0','q6_r8','q6_r32']):
                master,q=coverage.configure(original,regime,condition)
                order=['plain','reduced_bound'] if (seed+ri+ci)%2==0 else ['reduced_bound','plain']
                for algorithm in order:
                    r=(plain if algorithm=='plain' else enhance)(master,inst,data,q,budget=10.)
                    r.update(environment=environment,regime=regime,condition=condition,protected_count=len(master['cfg']['quiet_receiver_ids']),periodic=master['cfg']['periodic'],nominal_budget_seconds=10.)
                    f.write(json.dumps(r)+'\n');f.flush();rows.append(r)
                    checked=independent(master,city,r,cache);checked['check_target']='returned';checks.append(checked)
                    if algorithm=='reduced_bound':
                        h=copy.copy(r);h.update(chosen=r['heuristic_chosen'],schedule=[data['opts'][k] for k in r['heuristic_chosen']],metrics=r['heuristic_metrics']);hc=independent(master,city,h,cache);hc['check_target']='heuristic';checks.append(hc)
                        if r['raw_milp'] is not None:
                            raw=copy.copy(r['raw_milp']);raw.update(environment=environment,regime=regime,condition=condition,algorithm=algorithm);rc=independent(master,city,raw,cache);rc['check_target']='raw_milp';checks.append(rc)
                    print(environment,seed,regime,condition,algorithm,r['metrics']['served'],r['capacity_upper'],r['solver_status'],round(r['pipeline_seconds'],3),flush=True)
    (out/'independent_checks.json').write_text(json.dumps(dict(records=len(checks),checks=checks),indent=2)+'\n')
    done=dict(environment=environment,seed=seed,records=len(rows),checks=len(checks),capacity_certified=sum(r['capacity_certified'] for r in rows),solver_optimal=sum(r['solver_status']==0 for r in rows),timeouts=sum(r['solver_status']==1 for r in rows),analytic=sum(r['solve_kind']=='analytic_no_options' for r in rows),seconds=time.perf_counter()-started,prepare_times=prepare_times,all_checks_passed=True)
    (out/'completion.json').write_text(json.dumps(done,indent=2)+'\n');return done

def main(stage):
    design=json.loads((BASE.parent/'coverage/inputs/design.json').read_text());tasks=list(itertools.product(design['environments'],design['seeds']));first=tasks[0];out=BASE/'runs';out.mkdir(exist_ok=True)
    if stage=='sanity':
        snapshot=out/'source_snapshot';snapshot.mkdir(exist_ok=False)
        for p in [BASE.parent/'solve_city.py',BASE.parent/'check_city.py',BASE.parent/'coverage/run.py',*BASE.glob('*.py')]:
            name='coverage_run.py' if p==BASE.parent/'coverage/run.py' else p.name;shutil.copyfile(p,snapshot/name)
        print(json.dumps(one_case(*first)),flush=True);return
    gate=json.loads((out/first[0]/f's{first[1]}'/'completion.json').read_text());assert gate['records']==18 and gate['all_checks_passed']
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(one_case,*task):task for task in tasks[1:]}
        for future in as_completed(jobs):print(json.dumps(future.result()),flush=True)
    rows=[json.loads(line) for env,seed in tasks for line in (out/env/f's{seed}'/'results.jsonl').read_text().splitlines()]
    assert len(rows)==540 and len({(r['environment'],r['seed'],r['regime'],r['condition'],r['algorithm']) for r in rows})==540
    (out/'raw_results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    done=dict(records=len(rows),cases=30,capacity_certified=sum(r['capacity_certified'] for r in rows),solver_optimal=sum(r['solver_status']==0 for r in rows),timeouts=sum(r['solver_status']==1 for r in rows),analytic=sum(r['solve_kind']=='analytic_no_options' for r in rows),all_cases_independently_checked=True)
    (out/'completion.json').write_text(json.dumps(done,indent=2)+'\n');print(json.dumps(done),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['sanity','full']);main(p.parse_args().stage)

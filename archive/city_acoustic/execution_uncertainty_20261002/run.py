"""Freeze inputs and execute the predeclared complete perturbation study."""
from experiment import BASE,ROOT,M3,PRIOR,SCENARIOS,QUIET,read,save,evaluate,check_results
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime,timezone
import argparse,hashlib,os,shutil,sys,time,traceback
import numpy as np
import scipy

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def freeze():
    assert not(BASE/'registration.json').exists()
    assert read(BASE/'input_preflight.json')['passed'] and read(BASE/'sanity_results.json')['passed']
    tasks=read(M3/'design.json')['cases']
    files=list(BASE.glob('*.py'))+list((BASE/'inputs').rglob('*.json'))+[BASE/'input_preflight.json',BASE/'sanity_results.json',
        BASE/'refine-logs/EXPERIMENT_PLAN_20261002.md',M3/'design.json',BASE.parent/'solve_city.py',BASE.parent/'prepare_options.py',
        BASE.parent/'presolve/algorithm.py',ROOT/'data_audit/audit_continuous_quiet.py']
    for t in tasks:files.extend([M3/'inputs'/t['environment']/'city.json',M3/'inputs'/t['environment']/'options.json',PRIOR/'runs'/f"g{t['index']:02d}"/'result.json'])
    design=dict(cases=tasks,scenarios=SCENARIOS,quiet=QUIET,groups=36,customer_records=315,perturbed_settings=648,
        fixed_execution_settings=369,nominal_full_cohorts={'180':29,'360':12},workers=4,seconds_per_solve=20.,max_milp_calls=648)
    save(BASE/'design.json',design);files.append(BASE/'design.json')
    snap=BASE/'runs/source_snapshot';snap.mkdir(exist_ok=False)
    for p in sorted(set(files)):
        if p.suffix in ['.py','.md']:
            dest=snap/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    save(BASE/'registration.json',dict(created_utc=datetime.now(timezone.utc).isoformat(),design=design,
        files={str(p.relative_to(ROOT)):digest(p) for p in sorted(set(files))},
        runtime=dict(executable=sys.executable,python=sys.version,numpy=np.__version__,scipy=scipy.__version__,workers=4,solver_threads=1,new_environment=False)))
    print('Frozen',len(set(files)),'files;',len(tasks),'groups',flush=True)
def verify():
    r=read(BASE/'registration.json')
    for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:assert os.environ[k]=='1'
    for p,h in r['files'].items():assert digest(ROOT/p)==h,p
    return r['design']
def one(task):
    out=BASE/'runs'/f"g{task['index']:02d}";out.mkdir(exist_ok=False);save(out/'task.json',task);start=time.perf_counter()
    try:
        result,masters,data,inst,raws=evaluate(task,out)
        city=read(M3/'inputs'/task['environment']/'city.json')
        checked=check_results(result,masters,data,inst,raws,city,out)
        complete=dict(index=task['index'],settings=18,fixed=len(result['fixed_execution']),milp_calls=result['actual_milp_calls'],**checked,
            seconds=time.perf_counter()-start,result_sha256=digest(out/'result.json'))
        save(out/'completion.json',complete)
        print(out.name,'calls',complete['milp_calls'],'checks',complete['checks'],'seconds',round(complete['seconds'],1),flush=True)
        return complete
    except Exception:
        (out/'failure.txt').write_text(traceback.format_exc());raise
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','run']);args=p.parse_args()
    if args.mode=='freeze':freeze();return
    design=verify();done=[];pending=[]
    for task in design['cases']:
        folder=BASE/'runs'/f"g{task['index']:02d}"
        if (folder/'completion.json').exists():done.append(read(folder/'completion.json'))
        else:assert not folder.exists();pending.append(task)
    with ProcessPoolExecutor(max_workers=4) as pool:
        fs={pool.submit(one,t):t for t in pending}
        for f in as_completed(fs):
            done.append(f.result());save(BASE/'queue_state.json',dict(completed=sorted(d['index'] for d in done),running=len(done)<36))
    verify();assert len(done)==36 and all(d['all_checks_passed'] for d in done)
    summary=dict(groups=36,settings=sum(d['settings'] for d in done),fixed=sum(d['fixed'] for d in done),
        milp_calls=sum(d['milp_calls'] for d in done),checks=sum(d['checks'] for d in done),
        reconstructed_routes=sum(d['reconstructed_routes'] for d in done),all_checks_passed=True,completed_utc=datetime.now(timezone.utc).isoformat())
    assert summary['settings']==648 and summary['fixed']==369
    save(BASE/'completion.json',summary);print(summary,flush=True)
if __name__=='__main__':main()

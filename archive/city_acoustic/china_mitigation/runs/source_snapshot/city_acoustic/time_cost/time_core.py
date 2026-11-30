"""Matched same-customer latency bounds using the unchanged lexicographic MILP."""
from pathlib import Path
import copy,json,math,sys
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;ROOT=CITY.parent
sys.path.insert(0,str(CITY/'fixed_customers'))
import customer_core as prior
core,legacy=prior.core,prior.legacy
configure,independent,reconstruct=prior.configure,prior.independent,prior.reconstruct
key,KEYS=prior.key,prior.KEYS
BUDGET=10.0
BOUND_PAD=0.0001
COST_TOL=0.001

def references():
    cohorts={key(r):r for r in map(json.loads,(CITY/'fixed_customers/runs/raw_results.jsonl').read_text().splitlines())}
    relaxed={key(r):r for r in map(json.loads,(CITY/'interaction/runs/raw_results.jsonl').read_text().splitlines())}
    assert len(cohorts)==len(relaxed)==180 and set(cohorts)==set(relaxed)
    return cohorts,relaxed

def shared_pool(master,instance,data,A,q):
    restricted,outer=prior.restrict(data,instance,A,master['cfg']['fleet'])
    assert len(outer) and A
    pool,inner,diag=legacy.screen(master,instance,restricted,q)
    original=[int(outer[k]) for k in inner]
    assert set(o['job'] for o in pool['opts'])==set(A)
    return pool,original,diag

def constants(instance,pool,A):
    maxima=[max((o['latency'] for o in pool['opts'] if o['job']==j),default=0.) for j in range(instance['n'])]
    Lmax=sum(maxima);M=Lmax+1.0
    minimum=sum(min(o['latency'] for o in pool['opts'] if o['job']==j) for j in sorted(A))
    assert minimum>=0 and M>Lmax and minimum<=Lmax
    return dict(Lmax=Lmax,M=M,analytic_minimum=minimum,target=len(A))

def solve_arm(master,instance,data,pool,mapping,A,q,arm,budget=BUDGET):
    m=copy.deepcopy(master);m['cfg']['objective']='lexicographic'
    k=constants(instance,pool,A)
    r=core.solve(m,instance,pool,'joint',q,seconds=budget)
    r['chosen']=[mapping[ix] for ix in r['chosen']]
    r['schedule']=[data['opts'][ix] for ix in r['chosen']]
    r['metrics']=core.metrics(m,instance,data,r['chosen'])
    assert set(r['metrics']['served_ids'])<=set(A)
    assert r['metrics']['latency_seconds']<=k['Lmax']+BOUND_PAD
    assert core.valid(m,instance,data,r['chosen'],'joint',q)
    full=set(r['metrics']['served_ids'])==set(A)
    if r['status']==0:assert full,'Known full-A feasible optimum cannot be partial'
    assert r['capacity_upper']>=len(A),'Solver bound contradicts known full-A witness'
    dual=r['dual_bound']
    converted=None if dual is None else dual+k['M']*len(A)
    lower=max(0.,k['analytic_minimum']-BOUND_PAD,
              -math.inf if converted is None else converted-BOUND_PAD)
    r.update(arm=arm,algorithm='unchanged_lex_M_time',nominal_budget_seconds=budget,
             solver_status=r['status'],solve_kind='milp',allowed_job_ids=sorted(A),
             full_commitment_incumbent=full,constants=k,converted_lower_unpadded=converted,
             time_lower=lower,time_upper=None if not full else r['metrics']['latency_seconds'],
             time_upper_source=None if not full else arm+'_solver',
             coordinate_scope='chosen uses full original option indices')
    return r

def witness(master,instance,data,chosen,A,q,source):
    assert len(chosen)==len(set(chosen))==len(A)
    assert set(data['opts'][i]['job'] for i in chosen)==set(A)
    assert core.valid(master,instance,data,chosen,'joint',q)
    r=legacy.analytic_record(master,instance,data,list(chosen),q,len(A),'verified_full_A_witness')
    r.update(solver_status=None,algorithm='time_upper_witness',witness_source=source,
             time_upper=r['metrics']['latency_seconds'],objective_kind='latency_witness',
             objective=r['metrics']['latency_seconds'])
    return r

def best(candidates):
    # Stable min preserves the preregistered candidate-list order on exact ties.
    return copy.deepcopy(min(candidates,key=lambda r:r['time_upper']))

def arm_interval(lower,chosen,lower_sources):
    upper=chosen['time_upper']
    assert math.isfinite(lower) and math.isfinite(upper) and 0<=lower<=upper,'Contradictory time bounds'
    return dict(lower=lower,upper=upper,width=upper-lower,closed=upper-lower<=COST_TOL,
                lower_sources=lower_sources,upper_source=chosen['witness_source'])

def delta_interval(r,f,target):
    assert target>0 and 0<=r['lower']<=r['upper'] and 0<=f['lower']<=f['upper']
    lo=max(0.,f['lower']-r['upper']);hi=f['upper']-r['lower']
    assert 0<=lo<=hi,'Contradictory quiet-time premium'
    label='positive' if lo>COST_TOL else ('numerical_zero' if hi<=COST_TOL else 'unresolved')
    return dict(lower=lo,upper=hi,mean_lower=lo/target,mean_upper=hi/target,
                classification=label,width=hi-lo)

def pair_view(r,f,target):
    return dict(R=r,F=f,delta=delta_interval(r,f,target))

def evaluate(master,instance,data,pool,mapping,A,q,old_R,old_F,order):
    for old in [old_R,old_F]:
        assert old['schedule']==[data['opts'][ix] for ix in old['chosen']]
        assert set(old['chosen'])<=set(mapping)
        assert set(old['metrics']['served_ids'])==set(A)
    baseline=witness(master,instance,data,old_R['chosen'],A,0,'old_R')
    quiet=witness(master,instance,data,old_F['chosen'],A,q,'old_I3')
    rc=[baseline,quiet];fc=[quiet]
    if core.valid(master,instance,data,old_R['chosen'],'joint',q):
        fc.append(witness(master,instance,data,old_R['chosen'],A,q,'old_R_compliant'))
    const=constants(instance,pool,A);analytic=max(0.,const['analytic_minimum']-BOUND_PAD)
    oldrw,oldfw=best(rc),best(fc)
    pre=pair_view(arm_interval(analytic,oldrw,['analytic_minima']),
                  arm_interval(analytic,oldfw,['analytic_minima']),len(A))
    raw={}
    # Both calls are completed before any cross-arm endpoint/witness combination.
    for arm in order:
        raw[arm]=solve_arm(master,instance,data,pool,mapping,A,0 if arm=='R' else q,arm)
    for arm,candidates,required_q in [('R',rc,0),('F',fc,q)]:
        record=raw[arm]
        if record['full_commitment_incumbent']:
            candidates.append(witness(master,instance,data,record['chosen'],A,required_q,arm+'_solver'))
    rw,fw=best(rc),best(fc)
    intervals={}
    for arm,chosen in [('R',rw),('F',fw)]:
        r=raw[arm];sources=[]
        if r['time_lower']==analytic:sources.append('analytic_minima')
        if r['converted_lower_unpadded'] is not None and r['time_lower']==r['converted_lower_unpadded']-BOUND_PAD:
            sources.append(arm+'_solver_dual')
        if r['time_lower']==0:sources.append('nonnegative')
        assert sources
        intervals[arm]=arm_interval(r['time_lower'],chosen,sources)
    single=pair_view(intervals['R'],intervals['F'],len(A))
    # The F witness is also R-feasible; R's optimum lower bound also bounds F.
    combined_rw=best([rw,fw]);combined_fw=fw
    combined_flower=max(intervals['F']['lower'],intervals['R']['lower'])
    flsources=intervals['F']['lower_sources'][:] if combined_flower==intervals['F']['lower'] else []
    if combined_flower==intervals['R']['lower']:flsources.append('R_optimum_lower_by_nesting')
    combined=pair_view(arm_interval(intervals['R']['lower'],combined_rw,intervals['R']['lower_sources']),
        arm_interval(combined_flower,combined_fw,flsources),len(A))
    return dict(constants=const,order=order,pre_solve=pre,standalone=single,cumulative=combined,
                raw=raw,old_witnesses=dict(R=baseline,F=quiet),
                cumulative_witnesses=dict(R=combined_rw,F=combined_fw))

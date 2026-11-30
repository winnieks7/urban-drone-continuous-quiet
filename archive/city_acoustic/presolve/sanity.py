"""Exhaustive preservation tests, budget-complementarity trap, and fallback checks."""
from pathlib import Path
import sys,json,itertools,copy,importlib.util
import numpy as np
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE));sys.path.insert(0,str(BASE.parent))
import algorithm as alg
from solve_city import prepare,valid,solve
spec=importlib.util.spec_from_file_location('coverage_sanity',BASE.parent/'coverage/sanity.py');cov=importlib.util.module_from_spec(spec);spec.loader.exec_module(cov)

def fixture(periodic,protected,edge):
    cfg=dict(height=1.,speed=1.,hover=5.,turnaround=5.,fleet=2,horizon=120,step=5,window=60,departure_step=5,quiet_db=0.,peak_db=6.,route_factor=1.2,exposure_factor=1.05,seconds=10.,objective='capacity',enforce_edge_capacity=edge,periodic=periodic,quiet_receiver_ids=protected)
    threshold=(20e-6)**2;routes={}
    for j in range(3):
        routes[str(j)]=[]
        for flight,bins,factor in [(20,5,.7),(24,6,.3)]:
            e=np.tile(np.asarray([[factor],[1.4*factor/.7]])*threshold,(1,bins))
            routes[str(j)].append(dict(flight_seconds=flight,arrival=flight/2+5,rotor_end=flight+5,end=flight+10,energy=e.tolist(),exposure_upper=float(e.sum()*5),edge_slots=[('shared',t) for t in range(1,bins)]))
    inst=dict(id='tiny',seed=0,n=3,jobs=[dict(id=j,destination_node=j,release=rel,due=rel+25) for j,rel in enumerate([0,85,110])])
    return dict(cfg=cfg,receivers=[[0,0],[1,0]],routes=routes),inst

def main():
    checks=[];preserved=0
    for periodic,protected,edge in itertools.product([False,True],[[0],[0,1]],[False,True]):
        master,inst=fixture(periodic,protected,edge);data=prepare(master,inst)
        groups=[[None]+[k for k,o in enumerate(data['opts']) if o['job']==j] for j in range(3)]
        for q in [0,15,25]:
            reduced,keep,diagnostic=alg.screen(master,inst,data,q);kept=set(keep);best=0
            for tup in itertools.product(*groups):
                chosen=[k for k in tup if k is not None];expected=cov.oracle(master,inst,data,chosen,q)
                assert expected==valid(master,inst,data,chosen,'joint',q)
                if expected:
                    assert set(chosen)<=kept;best=max(best,len(chosen));preserved+=1
            plain=alg.plain(master,inst,data,q);enhanced=alg.enhance(master,inst,data,q)
            assert plain['capacity_certified'] and enhanced['capacity_certified']
            assert plain['metrics']['served']==enhanced['metrics']['served']==best
            checks.append(dict(periodic=periodic,protected=protected,edge=edge,q=q,optimum=best,retained=len(keep),original=len(data['opts']),passed=True))
    # Prefix quiet test against an independently written scalar loop on threshold-near arrays.
    rng=np.random.default_rng(823);prefix_tests=0
    for periodic in [False,True]:
        m,_=fixture(periodic,[0,1],False);c=m['cfg'];T=(20e-6)**2
        for q in [15,25,45]:
            e=rng.choice([0.,.3*T,.9*T,T+2e-14,1.5*T],size=(200,24));got=alg.rows_quiet(e,c,q);expected=[];Q=q//5+1
            for row in e:
                good=row<=T+1e-14
                if periodic:good=np.tile(good,2)
                expected.append(all(any(all(good[s+k:s+k+Q]) for k in range(12-Q+1)) for s in range(24 if periodic else 13)))
            assert np.array_equal(got,expected);prefix_tests+=len(e)
    # A alone exceeds its own dose anchor, but B's savings make their combination feasible.
    cfg=dict(height=1.,speed=1.,hover=0.,turnaround=0.,fleet=2,horizon=40,step=1,window=20,departure_step=5,quiet_db=110.,peak_db=110.,route_factor=1.,exposure_factor=1.,seconds=10.,objective='capacity',enforce_edge_capacity=False,periodic=False,quiet_receiver_ids=[0])
    def route(exposure):return dict(flight_seconds=10.,arrival=5.,rotor_end=10.,end=10.,energy=[[exposure/10]*10],exposure_upper=exposure,edge_slots=[])
    inst=dict(id='budget_complement',seed=1,n=2,jobs=[dict(id=0,destination_node=0,release=0,due=5),dict(id=1,destination_node=1,release=15,due=20)])
    m=dict(cfg=cfg,receivers=[[0,0]],routes={'0':[route(1.),route(1.5)],'1':[route(1.),route(.4)]});d=prepare(m,inst);a=next(k for k,o in enumerate(d['opts']) if o['job']==0 and o['route']==1);b=next(k for k,o in enumerate(d['opts']) if o['job']==1 and o['route']==1)
    assert not valid(m,inst,d,[a],'joint',0) and valid(m,inst,d,[a,b],'joint',0)
    reduced,keep,_=alg.screen(m,inst,d,0);assert a in keep and b in keep
    # Analytical all-options-removed certificate; distinguish it from a solver result.
    empty=copy.deepcopy(m);empty['cfg']['peak_db']=-100.;de=prepare(empty,inst);r=alg.enhance(empty,inst,de,0)
    assert r['status'] is None and r['solver_status'] is None and r['solve_kind']=='analytic_no_options' and r['capacity_certified'] and r['capacity_upper']==0
    # Simulate a time-limited no-incumbent solver, verifying the independently feasible fallback.
    original_solve=alg.solve
    def no_incumbent(master,instance,data,method,q,seconds=None,minimum_served=None):
        r=alg.analytic_record(master,instance,data,[],q,instance['n'],'empty_fallback');r.update(status=1,solver_status=1,solve_kind='milp',optimality_certified=False);return r
    alg.solve=no_incumbent
    try:
        r=alg.enhance(m,inst,d,0);assert r['metrics']['served']==2 and r['solution_source']=='verified_greedy_bound' and r['raw_milp']['metrics']['served']==0 and r['solver_status']==1
    finally:alg.solve=original_solve
    # The legacy checker shim must never certify an unresolved non-solver record.
    from run import independent
    m['instances']=[inst]
    unresolved=alg.analytic_record(m,inst,d,[],0,2,'preprocessing_budget_exhausted')
    checked=independent(m,dict(nodes=[]),unresolved,{})
    assert checked['solver_status'] is None and not checked['optimality_certified'] and not checked['capacity_certified']
    report=dict(exhaustive_cases=len(checks),feasible_combinations_preserved=preserved,prefix_scalar_tests=prefix_tests,budget_complementarity_passed=True,analytic_empty_passed=True,no_incumbent_fallback_passed=True,checker_null_status_passed=True,checks=checks,passed=True)
    (BASE/'sanity_results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='checks'}))

if __name__=='__main__':main()

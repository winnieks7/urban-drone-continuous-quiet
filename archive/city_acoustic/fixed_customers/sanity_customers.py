"""Exhaustive subset equivalence, ID preservation and non-hereditary budget check."""
import importlib.util, itertools
from customer_core import *

spec=importlib.util.spec_from_file_location('customer_tiny',CITY/'presolve/sanity.py')
tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)

def main():
    sample=dict(environment='test',seed=801,regime='finite_burst',condition='q6_r8')
    assert key(sample)==key(dict(sample,seed='801'))
    reports=[];combinations=0;noncontiguous=0
    for periodic,protected,edge in itertools.product([False,True],[[0],[0,1]],[False,True]):
        m,i=tiny.fixture(periodic,protected,edge);m['cfg'].update(solver_threads=1,solver_presolve=True)
        data=core.prepare(m,i)
        for q,mask in itertools.product([15,25],range(8)):
            A={j for j in range(3) if mask & (1<<j)}
            restricted,keep=restrict(data,i,A,m['cfg']['fleet'])
            groups=[[None]+[k for k,o in enumerate(restricted['opts']) if o['job']==j] for j in sorted(A)]
            best=0
            for choices in itertools.product(*groups):
                picked=[k for k in choices if k is not None];original=[int(keep[k]) for k in picked]
                oracle=tiny.cov.oracle(m,i,data,original,q)
                assert oracle==core.valid(m,i,restricted,picked,'joint',q)
                assert oracle==core.valid(m,i,data,original,'joint',q)
                if oracle:best=max(best,len(picked))
                combinations+=1
            r=restricted_solve(m,i,data,A,q)
            assert r['metrics']['served']==r['capacity_upper']==best
            assert set(r['metrics']['served_ids'])<=A
            assert r['schedule']==[data['opts'][k] for k in r['chosen']]
            if A=={0,2}:noncontiguous+=1
            reports.append(dict(periodic=periodic,protected=protected,edge=edge,q=q,A=sorted(A),optimum=best))
    # A feasible two-customer combination can become infeasible after intersection.
    cfg=dict(height=1.,speed=1.,hover=0.,turnaround=0.,fleet=2,horizon=40,step=1,window=20,
        departure_step=5,quiet_db=110.,peak_db=110.,route_factor=1.,exposure_factor=1.,seconds=10.,
        objective='capacity',enforce_edge_capacity=False,periodic=False,quiet_receiver_ids=[0],
        solver_threads=1,solver_presolve=True)
    def route(e):return dict(flight_seconds=10.,arrival=5.,rotor_end=10.,end=10.,energy=[[e/10]*10],exposure_upper=e,edge_slots=[])
    i=dict(id='complement',seed=1,n=3,jobs=[dict(id=j,destination_node=j,release=rel,due=rel+5) for j,rel in enumerate([0,30,15])])
    m=dict(cfg=cfg,receivers=[[0,0]],routes={'0':[route(1.),route(1.5)],'1':[route(1.)],'2':[route(1.),route(.4)]})
    data=core.prepare(m,i)
    a=next(k for k,o in enumerate(data['opts']) if o['job']==0 and o['route']==1)
    b=next(k for k,o in enumerate(data['opts']) if o['job']==2 and o['route']==1)
    assert core.valid(m,i,data,[a,b],'joint',0) and not core.valid(m,i,data,[a],'joint',0)
    assert set(restrict(data,i,{0,2},2)[1]) >= {a,b}
    assert restricted_solve(m,i,data,{0,2},0)['metrics']['served']==2
    assert classify(0,True,0,0)=='empty'
    assert classify(2,True,2,2)=='already_compliant'
    assert classify(2,False,2,2)=='repaired'
    assert classify(2,False,1,1)=='cannot_preserve_all'
    assert classify(2,False,1,2)=='unresolved'
    rejected=0
    for args in [(2,False,2,1),(2,True,1,2),(0,False,0,0)]:
        try:classify(*args)
        except AssertionError:rejected+=1
    assert rejected==3
    old=witness(m,i,data,[a,b],0,'old');same=witness(m,i,data,[a,b],0,'same')
    cost,rows=costs(i,old,same,1.)
    assert cost['total_latency_delta']==cost['flight_seconds_delta']==cost['exposure_delta']==0
    assert cost['route_changes']==cost['departure_changes']==0 and [r['job'] for r in rows]==[0,2]
    import scipy.optimize._highspy._core as native
    original=native._Highs;objects=[]
    def capture():
        h=original();objects.append(h);return h
    native._Highs=capture
    try:restricted_solve(m,i,data,{0,2},0)
    finally:native._Highs=original
    observed=[dict(threads=int(h.getOptionValue('threads')[1]),presolve=h.getOptionValue('presolve')[1]) for h in objects]
    assert observed and all(o['threads']==1 and o['presolve']=='on' for o in observed)
    result=dict(passed=True,exhaustive_cases=len(reports),combinations=combinations,
                noncontiguous_ID_cases=noncontiguous,complementarity_passed=True,
                classification_cases=5,contradictions_rejected=rejected,paired_cost_identity_passed=True,
                native_thread_witness=observed,cases=reports)
    (BASE/'sanity_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'}))

if __name__=='__main__':main()

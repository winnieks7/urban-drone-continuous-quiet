"""Small exhaustive comparison and diagnostics, never city performance selection."""
import importlib.util,itertools,json,copy
from interaction_core import *
spec=importlib.util.spec_from_file_location('interaction_tiny',CITY/'presolve/sanity.py');tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)

def main():
    cases=[];feasible=0;diagnostics=0
    for periodic,protected,edge in itertools.product([False,True],[[0],[0,1]],[False,True]):
        m,i=tiny.fixture(periodic,protected,edge);m['cfg'].update(solver_threads=1,solver_presolve=True);d=core.prepare(m,i)
        groups=[[None]+[k for k,o in enumerate(d['opts']) if o['job']==j] for j in range(3)]
        for q in [15,25]:
            _,keep,_=legacy.screen(m,i,d,q);best_f=best_r=0
            for choices in itertools.product(*groups):
                chosen=[k for k in choices if k is not None]
                f=tiny.cov.oracle(m,i,d,chosen,q);r=set(chosen)<=set(keep) and tiny.cov.oracle(m,i,d,chosen,0)
                assert not f or r
                if f:best_f=max(best_f,len(chosen));feasible+=1
                if r:
                    best_r=max(best_r,len(chosen));singleton_check(m,d,chosen,keep,q)
                    diag=quiet_diagnostic(m,d,chosen,q)
                    assert diag['padded_model_passed']==core.valid(m,i,d,chosen,'joint',q);diagnostics+=1
            got=relax(m,i,d,q)
            assert got['capacity_certified'] and got['metrics']['served']==got['capacity_upper']==best_r
            full=legacy.enhance(m,i,d,q);assert full['metrics']['served']==full['capacity_upper']==best_f
            pair=compare(full,got);assert pair['classification']==('positive' if best_r>best_f else 'zero')
            cases.append(dict(periodic=periodic,protected=protected,edge=edge,q=q,full_optimum=best_f,relaxed_optimum=best_r,passed=True))
    # Explicit temporal fragmentation: individually valid jobs at 15 and 45 s;
    # their separated 10 s events break a 30 s quiet block in a 60 s window.
    m,i=tiny.fixture(False,[0],False);m['cfg'].update(horizon=60,window=60,departure_step=5,hover=0.,turnaround=0.,fleet=2,solver_threads=1,solver_presolve=True)
    T=core.PREF**2;m['receivers']=[[0,0]]
    route=dict(flight_seconds=10.,arrival=5.,rotor_end=10.,end=10.,energy=[[2*T]*2],exposure_upper=20*T,edge_slots=[])
    m['routes']={'0':[copy.deepcopy(route)],'1':[copy.deepcopy(route)]}
    i=dict(id='constructed_fragmentation',seed=0,n=2,jobs=[dict(id=0,destination_node=0,release=15,due=20),dict(id=1,destination_node=1,release=45,due=50)])
    d=core.prepare(m,i);_,keep,_=legacy.screen(m,i,d,25)
    assert len(keep)==2 and core.valid(m,i,d,[0,1],'joint',0) and not core.valid(m,i,d,[0,1],'joint',25)
    assert not quiet_diagnostic(m,d,[0,1],25)['padded_model_passed']
    r=relax(m,i,d,25);f=legacy.enhance(m,i,d,25)
    assert r['metrics']['served']==r['capacity_upper']==2 and f['metrics']['served']==f['capacity_upper']==1
    empty=copy.deepcopy(m);empty['cfg']['peak_db']=-100
    e=relax(empty,i,core.prepare(empty,i),25)
    assert e['solver_status'] is None and e['solve_kind']=='analytic_no_options' and e['capacity_upper']==0
    import scipy.optimize._highspy._core as native
    original=native._Highs;objects=[]
    def capture():
        h=original();objects.append(h);return h
    native._Highs=capture
    try:relax(m,i,d,25)
    finally:native._Highs=original
    witness=[dict(threads=int(h.getOptionValue('threads')[1]),presolve=h.getOptionValue('presolve')[1]) for h in objects]
    assert witness and all(w['threads']==1 and w['presolve']=='on' for w in witness)
    result=dict(passed=True,cases=cases,exhaustive_cases=len(cases),full_feasible_combinations=feasible,relaxed_diagnostics_checked=diagnostics,constructed_positive_control=True,analytic_empty_passed=True,native_thread_witness=witness)
    (BASE/'sanity_results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='cases'}))
if __name__=='__main__':main()

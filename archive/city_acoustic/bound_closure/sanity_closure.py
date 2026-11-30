"""Budget adapter and bound-intersection tests; no new city solve."""
import importlib.util,itertools,json,hashlib
from closure_core import *
spec=importlib.util.spec_from_file_location('closure_tiny',CITY/'presolve/sanity.py');tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)

def rec(l,u):return dict(metrics=dict(served=l),capacity_upper=u)
def main():
    checked=0
    for optimum,relaxed in itertools.combinations_with_replacement(range(5),2):
        for lo,ln in itertools.product(range(optimum+1),repeat=2):
            for hi,hn in itertools.product(range(optimum,6),repeat=2):
                r=combine(rec(lo,hi),rec(ln,hn),rec(relaxed,relaxed));checked+=1
                assert r['full_lower']<=optimum<=r['full_upper']
                assert r['delta_lower']<=relaxed-optimum<=r['delta_upper']
                if r['classification']=='zero':assert optimum==relaxed
                if r['classification']=='positive':assert relaxed>optimum
                assert r['lower_witness']==('F_original' if lo>=ln else 'F60')
    for old,new,relaxed in [(rec(3,3),rec(0,2),rec(4,4)),(rec(4,5),None,rec(3,3))]:
        try:combine(old,new,relaxed)
        except AssertionError:pass
        else:raise AssertionError('Contradiction not rejected')
    import scipy.optimize._highspy._core as native
    cls=native._Highs;objects=[]
    def capture():
        h=cls();objects.append(h);return h
    native._Highs=capture;cases=[]
    try:
        for periodic in [False,True]:
            m,i=tiny.fixture(periodic,[0,1],False);m['cfg'].update(solver_threads=1,solver_presolve=True);d=core.prepare(m,i)
            groups=[[None]+[k for k,o in enumerate(d['opts']) if o['job']==j] for j in range(3)];best=0
            for tup in itertools.product(*groups):
                selected=[k for k in tup if k is not None]
                if tiny.cov.oracle(m,i,d,selected,25):best=max(best,len(selected))
            r=supplemental_solve(m,i,d,25)
            assert interval(r)==(best,best) and r['nominal_budget_seconds']==60.
            assert r['solver_limit_seconds']>50. and core.valid(m,i,d,r['chosen'],'joint',25)
            assert r['schedule']==[d['opts'][k] for k in r['chosen']]
            cases.append(dict(periodic=periodic,optimum=best,passed=True))
    finally:native._Highs=cls
    witness=[dict(threads=int(h.getOptionValue('threads')[1]),presolve=h.getOptionValue('presolve')[1]) for h in objects]
    assert witness and all(w['threads']==1 and w['presolve']=='on' for w in witness)
    from run_closure import selection
    selected,cases_selected=selection();assert len(selected)==50
    old=json.loads((CITY/'interaction/frozen_hashes.json').read_text());paths=['city_acoustic/solve_city.py','city_acoustic/check_city.py','city_acoustic/presolve/algorithm.py','city_acoustic/interaction/interaction_core.py']
    for p in paths:assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==old[p]
    report=dict(passed=True,interval_cases=checked,contradiction_cases=2,tiny_cases=cases,native_thread_witness=witness,selected_problems=50,selected_cases=len(cases_selected),reused_sources_unchanged=True)
    (BASE/'sanity_results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()

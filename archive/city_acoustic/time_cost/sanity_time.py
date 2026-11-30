"""Independent exhaustive full-cohort time optima and bound/fallback checks."""
import importlib.util,itertools
from time_core import *
spec=importlib.util.spec_from_file_location('time_tiny',CITY/'presolve/sanity.py')
tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)

def exhaustive(m,i,data,A,q,mapping=None):
    allowed=set(range(len(data['opts']))) if mapping is None else set(mapping)
    groups=[[k for k,o in enumerate(data['opts']) if o['job']==j and k in allowed] for j in sorted(A)]
    feasible=[];count=0
    for c in itertools.product(*groups):
        count+=1
        if tiny.cov.oracle(m,i,data,list(c),q):
            feasible.append((sum(data['opts'][k]['latency'] for k in c),list(c)))
    return (min(feasible) if feasible else None),count

def fixture():
    T=core.PREF**2
    cfg=dict(height=1.,speed=1.,hover=0.,turnaround=0.,fleet=2,horizon=120,step=5,window=60,
        departure_step=5,quiet_db=0.,peak_db=6.,route_factor=1.2,exposure_factor=1.05,seconds=10.,
        objective='capacity',enforce_edge_capacity=False,periodic=False,quiet_receiver_ids=[0],
        solver_threads=1,solver_presolve=True)
    route=dict(flight_seconds=10.,arrival=5.,rotor_end=10.,end=10.,energy=[[2*T]*2],
               exposure_upper=20*T,edge_slots=[])
    m=dict(cfg=cfg,receivers=[[0,0]],routes={str(j):[copy.deepcopy(route)] for j in range(3)})
    i=dict(id='known_time_price',seed=0,n=3,jobs=[dict(id=j,destination_node=j,release=a,due=b)
                                               for j,(a,b) in enumerate([(0,5),(80,85),(30,40)])])
    return m,i

def check_pair(m,i,data,A,q):
    full,counts=exhaustive(m,i,data,A,q)
    if full is None:return None,counts
    pool,mapping,_=shared_pool(m,i,data,A,q)
    relaxed,more=exhaustive(m,i,data,A,0,mapping);counts+=more
    assert relaxed is not None
    a=witness(m,i,data,relaxed[1],A,0,'old_R')
    b=witness(m,i,data,full[1],A,q,'old_F')
    got=evaluate(m,i,data,pool,mapping,A,q,a,b,['R','F'])
    for arm,optimum in [('R',relaxed[0]),('F',full[0])]:
        iv=got['cumulative'][arm]
        assert iv['lower']<=optimum+1e-8 and iv['upper']>=optimum-1e-8
        assert iv['closed'] and abs(iv['upper']-optimum)<1e-7
        raw=got['raw'][arm]
        assert raw['full_commitment_incumbent']
        assert abs(raw['converted_lower_unpadded']-optimum)<1e-6
    d=got['cumulative']['delta'];truth=full[0]-relaxed[0]
    assert d['lower']<=truth+1e-8 and d['upper']>=truth-1e-8
    return dict(A=sorted(A),q=q,R=relaxed[0],F=full[0],delta=truth,classification=d['classification']),counts

def main():
    reports=[];combos=0;skipped=0
    for periodic,protected,edge in itertools.product([False,True],[[0],[0,1]],[False,True]):
        m,i=tiny.fixture(periodic,protected,edge);m['cfg'].update(solver_threads=1,solver_presolve=True)
        data=core.prepare(m,i)
        for q,mask in itertools.product([15,25],range(1,8)):
            A={j for j in range(3) if mask&(1<<j)}
            r,c=check_pair(m,i,data,A,q);combos+=c
            if r is None:skipped+=1
            else:reports.append(dict(periodic=periodic,protected=protected,edge=edge,**r))
    m,i=fixture();data=core.prepare(m,i);A={0,2};q=20
    positive,c=check_pair(m,i,data,A,q);combos+=c
    assert positive['R']==10 and positive['F']==15 and positive['classification']=='positive'
    zero,c=check_pair(m,i,data,{0},q);combos+=c
    assert zero['classification']=='numerical_zero' and zero['delta']==0
    pool,mapping,_=shared_pool(m,i,data,A,q)
    r0=exhaustive(m,i,data,A,0,mapping)[0];f0=exhaustive(m,i,data,A,q,mapping)[0]
    wr=witness(m,i,data,r0[1],A,0,'old_R');wf=witness(m,i,data,f0[1],A,q,'old_I3')
    original=core.solve
    def no_incumbent(master,instance,pool,method,q,seconds=None,minimum_served=None):
        r=legacy.analytic_record(master,instance,pool,[],q,instance['n'],'simulated_timeout')
        r.update(status=1,dual_bound=None,gap=None);return r
    core.solve=no_incumbent
    try:
        got=evaluate(m,i,data,pool,mapping,A,q,wr,wf,['F','R'])
        assert not any(r['full_commitment_incumbent'] for r in got['raw'].values())
        assert all(set(r['metrics']['served_ids'])==A for r in got['cumulative_witnesses'].values())
        assert got['cumulative']['delta']['classification']=='unresolved'
    finally:core.solve=original
    rejected=0
    for fn in [lambda:arm_interval(16.,wf,['invalid']),
               lambda:delta_interval(dict(lower=20.,upper=20.),dict(lower=15.,upper=15.),2)]:
        try:fn()
        except AssertionError:rejected+=1
    assert rejected==2
    import scipy.optimize._highspy._core as native
    old=native._Highs;seen=[]
    def capture():
        h=old();seen.append(h);return h
    native._Highs=capture
    try:evaluate(m,i,data,pool,mapping,A,q,wr,wf,['R','F'])
    finally:native._Highs=old
    options=[dict(threads=int(h.getOptionValue('threads')[1]),presolve=h.getOptionValue('presolve')[1]) for h in seen]
    assert len(options)==2 and all(o['threads']==1 and o['presolve']=='on' for o in options)
    out=dict(passed=True,exhaustive_feasible_cases=len(reports),infeasible_tiny_subsets_skipped=skipped,
             enumerated_combinations=combos,known_positive=positive,known_zero=zero,
             partial_incumbent_fallback_passed=True,contradictions_rejected=rejected,
             native_thread_witness=options,cases=reports)
    (BASE/'sanity_results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k!='cases'}))

if __name__=='__main__':main()

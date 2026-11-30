"""Tiny endpoint oracle plus fixed holdout-input audit; no performance data solved."""
import copy,importlib.util,itertools,json,hashlib
from shared import BASE,CITY,ARMS,REGIMES,SEEDS,ENVS,core,evaluate
spec=importlib.util.spec_from_file_location('parent_tiny',CITY/'presolve/sanity.py');tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)


def main():
    import scipy.optimize._highspy._core as native
    original_class=native._Highs;objects=[]
    def capture():
        h=original_class();objects.append(h);return h
    native._Highs=capture
    try:
        m,i=tiny.fixture(False,[0],False);m['cfg'].update(solver_threads=1,solver_presolve=True)
        evaluate(m,i,core.prepare(m,i),0,ARMS[0])
    finally:native._Highs=original_class
    witness=[dict(threads=int(h.getOptionValue('threads')[1]),presolve=h.getOptionValue('presolve')[1]) for h in objects]
    assert witness and all(h['threads']==1 and h['presolve']=='on' for h in witness)
    cases=[];feasible=0
    for periodic,protected,edge in itertools.product([False,True],[[0],[0,1]],[False,True]):
        m,i=tiny.fixture(periodic,protected,edge);m['cfg'].update(solver_threads=1,solver_presolve=True);d=core.prepare(m,i)
        groups=[[None]+[k for k,o in enumerate(d['opts']) if o['job']==j] for j in range(3)]
        for q in [0,15,25]:
            best=0
            for choices in itertools.product(*groups):
                chosen=[k for k in choices if k is not None];ok=tiny.cov.oracle(m,i,d,chosen,q)
                assert ok==core.valid(m,i,d,chosen,'joint',q)
                if ok:best=max(best,len(chosen));feasible+=1
            for arm in ARMS:
                r=evaluate(m,i,d,q,arm)
                assert r['metrics']['served']==r['capacity_upper']==best and r['capacity_certified']
            cases.append(dict(periodic=periodic,protected=protected,edge=edge,q=q,optimum=best,passed=True))
    diag=json.loads((BASE/'input_diagnostics.json').read_text());assert diag['passed'] and diag['known_demand_rules_reproduced']
    reference=None;input_checks=[]
    for env in ENVS:
        m=json.loads((BASE/'inputs'/env/'options.json').read_text());c=json.loads((BASE/'inputs'/env/'city.json').read_text())
        old=json.loads((CITY/'coverage/inputs'/env/'options.json').read_text());oldc=json.loads((CITY/'coverage/inputs'/env/'city.json').read_text())
        assert len(m['instances'])==18 and sorted({i['seed'] for i in m['instances']})==SEEDS
        assert m['instances']==c['instances'];assert m['receivers']==old['receivers'] and m['source']==old['source']
        cfg=copy.deepcopy(m['cfg']);cfg['seeds']=old['cfg']['seeds'];assert cfg==old['cfg']
        for key in ['nodes','edges','depot','receivers','eligible_demand_nodes']:assert c[key]==oldc[key]
        assert len(c['eligible_demand_nodes'])==594 and c['summary']['eligible_demand_nodes']==594
        if reference is None:reference=m['instances']
        assert reference==m['instances']
        for seed in SEEDS:
            ii={i['regime']:i for i in m['instances'] if i['seed']==seed};assert set(ii)==set(REGIMES)
            assert ii['finite_burst']['jobs']==ii['periodic_burst']['jobs']
            dests=[[j['destination_node'] for j in ii[r]['jobs']] for r in REGIMES];assert dests[0]==dests[1]==dests[2] and len(set(dests[0]))==12
            for inst in ii.values():
                assert [j['id'] for j in inst['jobs']]==list(range(12))
                assert all(j['due']==j['release']+600 and j['release']%30==0 for j in inst['jobs'])
            assert all(0<=j['release']<=270 for j in ii['finite_burst']['jobs'])
            assert sorted(j['release']//150 for j in ii['periodic_flow']['jobs'])==list(range(12))
        input_checks.append(dict(environment=env,passed=True))
    # Endpoint code must be byte-identical to the completed development ablation.
    oldhash=json.loads((CITY/'ablation/source_hashes.json').read_text())
    reused=['solve_city.py','check_city.py','coverage/run.py','presolve/algorithm.py','presolve/run.py','ablation/common.py','ablation/variants.py']
    for path in reused:assert hashlib.sha256((CITY/path).read_bytes()).hexdigest()==oldhash[path],path
    result=dict(passed=True,exhaustive_cases=24,arm_solves=48,feasible_combinations=feasible,native_thread_witness=witness,
        input_rules_reproduced=True,input_checks=input_checks,performance_implementation_unchanged=True,cases=cases)
    (BASE/'sanity_results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='cases'}))


if __name__=='__main__':main()

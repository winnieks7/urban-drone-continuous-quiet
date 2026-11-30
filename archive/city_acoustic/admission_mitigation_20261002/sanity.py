"""Exhaustive capacity/time checks, including options unlocked by source reduction."""
import copy,importlib.util,itertools,json
import numpy as np
from experiment import BASE,CITY,VARIANTS,ev,solver,save
spec=importlib.util.spec_from_file_location('mitigation_fixtures',CITY/'china_mitigation/sanity.py')
fixture_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture_module)

def main():
    reports=[];unlocks=[]
    for kind in ['positive','loss','fleet','peak_unlock']:
        m,inst,d=fixture_module.fixture('loss' if kind=='peak_unlock' else kind)
        if kind=='peak_unlock':
            threshold=ev.core.PREF**2*10**(m['cfg']['peak_db']/10.)
            d['energies']*=0
            for k,o in enumerate(d['opts']):
                d['energies'][8:,int(o['departure']),k]=1.5*threshold
                o['exposure']=float(d['energies'][:,:,k].sum())
            for j in range(inst['n']):
                m['routes'][str(j)][0]['exposure_upper']=next(o['exposure'] for o in d['opts'] if o['job']==j)
        A=list(range(inst['n']));mapping=list(range(len(d['opts'])))
        subsets=[list(s) for n in range(len(mapping)+1) for s in itertools.combinations(mapping,n)]
        capacities={}
        for v in VARIANTS:
            mm=ev.transform(m,v);scale=10**(v['db']/10.)
            dd=dict(opts=[dict(o,exposure=o['exposure']*scale) for o in d['opts']],resources=d['resources'],energies=d['energies']*scale)
            dd=solver.subset(dd,mapping,inst,v['fleet'])
            for j in A:
                assert abs(mm['cfg']['exposure_factor']*mm['routes'][str(j)][0]['exposure_upper']-
                           m['cfg']['exposure_factor']*m['routes'][str(j)][0]['exposure_upper'])<1e-10
            for q in [0,2,4]:
                feasible=[s for s in subsets if ev.core.valid(mm,inst,dd,s,'joint',q)]
                exact_capacity=max(map(len,feasible));pool,keep,diag=solver.screening.screen(mm,inst,dd,q)
                assert all(set(s)<=set(keep) for s in feasible),'Necessary screen discarded feasible schedule'
                if len(pool['opts']):
                    r=solver.solve(mm,inst,pool,A,'joint',q,'capacity',5.,full=False)
                    assert r['status']==0 and -r['upper']==exact_capacity
                    assert r['lower']<=-exact_capacity<=r['upper']+1e-8
                else:assert exact_capacity==0
                r=solver.solve(mm,inst,pool,A,'joint',q,'time',5.,full=True)
                if exact_capacity<len(A):assert r['status']==2
                else:
                    exact_time=min(sum(dd['opts'][k]['latency'] for k in s) for s in feasible if len(s)==len(A))
                    assert r['status']==0 and abs(r['upper']-exact_time)<1e-7
                    assert r['lower']<=exact_time<=r['upper']+1e-8
                capacities[v['id'],q]=exact_capacity
                reports.append(dict(fixture=kind,variant=v['id'],q=q,capacity=exact_capacity,
                    effective_options=len(keep),blocked_jobs=sorted(set(A)-{o['job'] for o in pool['opts']}),passed=True))
        if kind=='peak_unlock':
            assert capacities['nominal',0]==capacities['fleet3',0]==0
            assert capacities['quiet3db',0]==capacities['combined',0]==len(A)
            unlocks.append(kind)
        if kind=='loss':
            assert capacities['nominal',4]<capacities['quiet3db',4]==len(A)
    assert len(reports)==48
    result=dict(passed=True,exhaustive_configurations=len(reports),source_unlock_fixtures=unlocks,
        fixed_absolute_budget_checked=True,necessary_screen_equivalence_checked=True,reports=reports,
        scope='constructed correctness fixtures only, not empirical Shanghai findings')
    save(BASE/'sanity_results.json',result);print('48 exhaustive configurations passed; peak-unlocked options and absolute budgets verified')
if __name__=='__main__':main()

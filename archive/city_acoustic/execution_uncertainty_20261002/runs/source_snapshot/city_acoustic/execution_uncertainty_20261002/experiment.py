"""Frozen-schedule execution and known-perturbation recourse, fixed commitments."""
from pathlib import Path
import copy,json,math,sys
import numpy as np
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;ROOT=CITY.parent
PRIOR=CITY/'admission_mitigation_20261002';M3=CITY/'china_multidate'
sys.path.insert(0,str(CITY))
from prepare_options import make_route
import stress_core as core
import solver
import geometry_check as geo
QUIET=[180,360]
SCENARIOS=[dict(id='source02',db=.2,field=0),dict(id='source1',db=1.,field=0),dict(id='source3',db=3.,field=0)]+[
    dict(id=f'position{k}',db=0.,field=k) for k in [1,2,3]]+[
    dict(id=f'joint{k}',db=1.,field=k) for k in [1,2,3]]
def read(p):return json.loads(p.read_text())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def transform(geometry,scenario):
    m=copy.deepcopy(geometry);scale=10**(scenario['db']/10)
    m['source']['K']*=scale;m['source']['hover_K']*=scale
    for rs in m['routes'].values():
        for r in rs:
            r['energy']=(np.asarray(r['energy'])*scale).tolist();r['exposure_upper']*=scale
            for leg in r['legs']:leg['K']*=scale
    m['perturbation']=scenario
    return m
def key(e):return f"{e['scenario']}_q{e['q']}"
def easier(a,b):return a['field']==b['field'] and a['db']<=b['db'] and a['q']<=b['q']

def evaluate(task,out):
    previous=read(PRIOR/'runs'/out.name/'result.json');A=previous['allowed_job_ids'];N=len(A)
    geometries={f:read(BASE/'inputs'/task['environment']/f'field{f}.json') for f in range(4)}
    nominal=geometries[0];inst=next(i for i in nominal['instances'] if i['seed']==task['seed'])
    masters={'baseline':nominal};masters.update({s['id']:transform(geometries[s['field']],s) for s in SCENARIOS})
    datasets={s:core.prepare(m,inst) for s,m in masters.items()};d0=datasets['baseline']
    mapping=previous['shared_physical_mapping'];assert mapping==[k for k,o in enumerate(d0['opts']) if o['job'] in A]
    identities=lambda d:[(o['job'],o['route'],o['departure'],o['arrival'],o['end']) for o in d['opts']]
    assert all(identities(d)==identities(d0) for d in datasets.values())
    bank={}
    def add(chosen,source):
        if chosen is None or len(chosen)!=N or not set(chosen)<=set(mapping):return
        if set(d0['opts'][k]['job'] for k in chosen)!=set(A):return
        bank.setdefault(tuple(sorted(chosen)),source)
    for w in previous['shared_evidence_schedules']:add(w['chosen'],w['source'])
    for a in previous['arms']:add(a['witness']['chosen'],f"archive_{a['variant']}_q{a['q']}")
    entries=[];fixed=[];raws=[];screened={}
    for q in QUIET:
        a=next(a for a in previous['arms'] if a['variant']=='nominal' and a['q']==q)
        entries.append(dict(scenario='baseline',db=0.,field=0,q=q,classification=a['retention']['classification'],
            archived_classification=a['retention']['classification'],excluded=a['retention']['upper']<N,
            time_lower=a['time_interval']['lower'] if a['time_interval'] else 0.,
            fixed_chosen=a['witness']['chosen'] if a['retention']['lower']==N else None))
    for s in SCENARIOS:
        m=masters[s['id']];d=datasets[s['id']];pool=solver.subset(d,mapping,inst,2)
        for q in QUIET:
            reduced,keep,diag=solver.screening.screen(m,inst,pool,q);effective=[mapping[k] for k in keep]
            missing=sorted(set(A)-{o['job'] for o in reduced['opts']})
            anchor=m['cfg']['exposure_factor']*sum(m['routes'][str(inst['jobs'][j]['destination_node'])][0]['exposure_anchor'] for j in A)
            min_exp=sum(min((o['exposure'] for o in reduced['opts'] if o['job']==j),default=0.) for j in A)
            analytic=max(0.,sum(min((o['latency'] for o in reduced['opts'] if o['job']==j),default=0.) for j in A)-1e-4)
            e=dict(scenario=s['id'],db=s['db'],field=s['field'],q=q,missing_jobs=missing,
                exposure_cap=anchor,minimum_exposure_bound=min_exp,time_lower=analytic,excluded=False,
                physical_options=len(mapping),effective_options=len(effective),effective_mapping=effective,
                raw=None,analytic_reason=None)
            if missing:e.update(excluded=True,analytic_reason='no_singleton_option')
            elif min_exp>anchor+1e-9:e.update(excluded=True,analytic_reason='minimum_exposure_exceeds_absolute_budget')
            elif any(a['excluded'] for a in entries if easier(a,e)):
                e.update(excluded=True,analytic_reason='weaker_model_exclusion')
            entries.append(e);screened[key(e)]=reduced
    def eligible(e):
        m=masters[e['scenario']];d=datasets[e['scenario']]
        return [(ks,src) for ks,src in bank.items() if core.valid(m,inst,d,ks,'joint',e['q'])]
    def best(e):
        candidates=eligible(e)
        return min(candidates,key=lambda p:(sum(d0['opts'][k]['latency'] for k in p[0]),p[0])) if candidates else None
    for e in entries:
        if e['scenario']=='baseline':continue
        base=next(a for a in entries if a['scenario']=='baseline' and a['q']==e['q'])
        if base['fixed_chosen'] is not None:
            chosen=base['fixed_chosen'];m=masters[e['scenario']];d=datasets[e['scenario']]
            parts=core.components(m,inst,d,chosen,e['q']);met=core.metrics(m,inst,d,chosen)
            fixed.append(dict(scenario=e['scenario'],q=e['q'],chosen=chosen,parts=parts,metrics=met,
                all_pass=all(parts[k] for k in ['resources','flight','peak','exposure','quiet']),
                continuous_quiet_pass=met['minimum_quiet_lower_seconds']>=e['q']-1e-7))
        candidate=best(e)
        if e['excluded']:
            assert candidate is None,(key(e),'excluded but witnessed')
            continue
        if candidate:
            ub=sum(d0['opts'][k]['latency'] for k in candidate[0])
            lb=max(a['time_lower'] for a in entries if easier(a,e))
            if ub-lb<=.001:e['analytic_reason']='closed_time_bound';continue
        raw=solver.solve(masters[e['scenario']],inst,screened[key(e)],A,'joint',e['q'],'time',20.,full=True)
        if raw['chosen'] is not None:raw['chosen']=[e['effective_mapping'][k] for k in raw['chosen']]
        raw.update(scenario=e['scenario'],q=e['q'],mapping=e['effective_mapping'],A=A)
        add(raw['chosen'],key(e)+'_new')
        if raw['status']==2:
            assert candidate is None;e['excluded']=True
        if raw['lower'] is not None:e['time_lower']=max(e['time_lower'],raw['lower'])
        e['raw']=raw;raws.append(raw)
        with (out/'raw_solves.jsonl').open('a') as f:f.write(json.dumps(raw,allow_nan=False)+'\n')
        save(out/'progress.json',dict(stage=key(e),calls=len(raws)))
    for e in entries:
        witness=best(e);exclusions=[key(a) for a in entries if easier(a,e) and a['excluded']]
        assert not(witness and exclusions),(key(e),exclusions)
        e['classification']='full_retention' if witness else 'cannot_preserve_all' if exclusions else 'unresolved'
        e['exclusion_sources']=exclusions;e['witness']=None;e['time_interval']=None
        if witness:
            ks,src=witness;lb=max(a['time_lower'] for a in entries if easier(a,e));ub=sum(d0['opts'][k]['latency'] for k in ks)
            assert lb<=ub+1e-7
            e['witness']=dict(chosen=list(ks),source=src)
            e['time_interval']=dict(lower=lb,upper=ub,closed=ub-lb<=.001)
    result=dict(**task,A=A,target=N,entries=entries,fixed_execution=fixed,actual_milp_calls=sum(not r['analytic'] for r in raws),
        requests=len(raws),scenarios=SCENARIOS,bank=[dict(chosen=list(k),source=s) for k,s in bank.items()])
    save(out/'result.json',result)
    return result,masters,datasets,inst,raws

def check_results(result,masters,datasets,inst,raws,city,out):
    cache={};reconstructed=0;checks=[]
    targets=[dict(scenario=e['scenario'],q=e['q'],chosen=e['witness']['chosen'],kind='final') for e in result['entries'] if e['witness']]
    targets += [dict(scenario=r['scenario'],q=r['q'],chosen=r['chosen'],kind='raw') for r in raws if r['chosen'] is not None]
    targets += [dict(scenario=f['scenario'],q=f['q'],chosen=f['chosen'],kind='fixed',fixed=f) for f in result['fixed_execution']]
    targets += [dict(scenario='baseline',q=e['q'],chosen=e['fixed_chosen'],kind='fixed_nominal') for e in result['entries'] if e['scenario']=='baseline' and e['fixed_chosen'] is not None]
    with (out/'checks.jsonl').open('x') as f:
        for t in targets:
            sid=t['scenario'];m=masters[sid];d=datasets[sid];ks=t['chosen']
            assert {d['opts'][k]['job'] for k in ks}==set(result['A']) and len(ks)==result['target']
            if sid not in cache:
                needed={str(j['destination_node']) for j in inst['jobs']}
                cache[sid]={(dest,rid):geo.reconstruct(m,city,r) for dest,rs in m['routes'].items() if dest in needed for rid,r in enumerate(rs)}
                reconstructed+=len(cache[sid])
            E=np.zeros(d['energies'].shape[:2])
            for k in ks:
                o=d['opts'][k];r=cache[sid][str(inst['jobs'][o['job']]['destination_node']),o['route']]
                start=o['departure']//m['cfg']['step'];E[:,start:start+r['upper'].shape[1]]+=r['upper']
            original=d['energies'][:,:,ks].sum(axis=2);assert np.allclose(E,original,rtol=1e-10,atol=1e-15)
            met=core.metrics(m,inst,d,ks);parts=core.components(m,inst,d,ks,t['q'])
            qmin=min(geo.quiet(row,m['cfg']['step'],m['cfg']['horizon'],m['cfg']['window'],core.PREF**2*10**(m['cfg']['quiet_db']/10)) for row in E)
            assert abs(qmin-met['minimum_quiet_lower_seconds'])<1e-7
            good=all(parts[k] for k in ['resources','flight','peak','exposure','quiet'])
            if t['kind']=='fixed':
                assert parts==t['fixed']['parts'] and good==t['fixed']['all_pass']
                assert met==t['fixed']['metrics']
            else:assert good
            if good:
                record=dict(instance=inst['id'],status=1,method='joint',quiet_seconds=t['q'],schedule=[d['opts'][k] for k in ks],metrics=met)
                checked=geo.check(m,city,record,cache[sid]);assert checked['passed']
            check=dict(scenario=sid,q=t['q'],kind=t['kind'],passed=True,meets_all_constraints=good,
                quiet_lower_seconds=qmin,chosen=ks,scope='geometry and constraint evaluation; invalid fixed executions retained')
            f.write(json.dumps(check)+'\n');checks.append(check)
    return dict(checks=len(checks),reconstructed_routes=reconstructed,all_checks_passed=True)

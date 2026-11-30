"""Reassemble archived evidence on fixed customers/catalogues; never run a solver."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import copy, csv, hashlib, importlib.util, json, statistics

BASE = Path(__file__).resolve().parent
CITY = BASE.parent
M3, M4, OPS = [CITY / p for p in ('china_multidate', 'china_mitigation', 'operations_comparison_20261002')]
spec = importlib.util.spec_from_file_location('mitigation_evaluator', M4 / 'evaluate.py')
ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)

def read(p): return json.loads(p.read_text())
def save(p, x): p.write_text(json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def csvout(p, rows):
    with p.open('w', newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader();w.writerows(rows)
def key(e): return f"{e['variant']}_r{e['receivers']}_q{e['q']}"
def weaker(a,b): return ev.easier(a,b) and (a['q']==0 or a['receivers']<=b['receivers'])
def forbidden(*args, **kwargs): raise AssertionError('No new optimization is permitted in evidence integration')
ev.core.solve=forbidden

def one(task):
    g=f"g{task['index']:02d}"; folder=BASE/'groups'/g;folder.mkdir(exist_ok=True)
    paths=[M3/'runs'/g/'result.json',M4/'runs'/g/'result.json',OPS/'runs'/g/'result.json',
           OPS/'baseline_extension'/g/'result.json',OPS/'summary'/f'{g}_evidence.json',
           M3/'inputs'/task['environment']/'options.json',M3/'inputs'/task['environment']/'city.json']
    frozen={str(p):digest(p) for p in paths}
    m3,m4,ops,ext,new,original,city=map(read,paths)
    A=m3['allowed_job_ids'];N=len(A);mapping=m3['pool_original_indices']
    assert A==m4['allowed_job_ids']==ops['original_A'] and mapping==m4['pool_original_indices']
    inst=next(i for i in original['instances'] if i['seed']==task['seed'])
    masters={v['id']:ev.transform(original,v) for v in ev.VARIANTS}
    data={v:ev.core.prepare(m,inst) for v,m in masters.items()}
    d=data['nominal'];bank=ev.WitnessBank(masters['nominal'],inst,d,A,mapping);bank.add([],'empty')
    for label,obj in [('duration',m3),('mitigation',m4),('operations',ops),('extension',ext),('pooled_operations',new)]:
        for chosen,source in ev.walk_chosen(obj,label):
            if not set(chosen)<=set(mapping):continue
            jobs=[d['opts'][k]['job'] for k in chosen]
            if len(jobs)!=len(set(jobs)):continue
            bank.add(chosen,source)
    entries=[]
    for old in m4['arms']:
        e={k:old[k] for k in ['variant','fleet','db','q']};e['receivers']=32
        e['capacity_upper']=old['retention']['upper']
        e['time_lower']=max(old['time_lower'],0 if old['time_interval'] is None else old['time_interval']['lower'])
        e['input_bound_source']='archived_mitigation_final';entries.append(e)
    for old in m3['settings']:
        if old['receivers']==32 and old['q']!=60:continue
        e=dict(variant='nominal',fleet=2,db=0,q=old['q'],receivers=old['receivers'],
               capacity_upper=old['retention']['upper'],time_lower=m3['R_time']['time_lower'],input_bound_source='archived_duration_final')
        if old['time']:e['time_lower']=max(e['time_lower'],old['time']['cumulative']['F']['lower'])
        entries.append(e)
    assert len(entries)==16
    for a in new['arms']:
        if not a['label'].startswith('strict_joint_q'):continue
        assert a['A']==A and set(a['allowed'])==set(mapping)
        e=next(e for e in entries if e['variant']=='nominal' and e['receivers']==32 and e['q']==a['q'])
        e['operations_bound_source']=a['label']
        if a['classification']=='infeasible':e['capacity_upper']=min(e['capacity_upper'],N-1)
        cap=a.get('capacity_interval_without_time_cap')
        if cap:e['capacity_upper']=min(e['capacity_upper'],cap['upper'])
        if a['interval']:
            assert a['interval']['metric']=='total_completion_seconds'
            e['time_lower']=max(e['time_lower'],a['interval']['lower'])
        # A raw equality-model lower bound remains valid even if it had no incumbent.
        if a['raw'].get('lower') is not None and a['raw'].get('objective')=='time':
            e['time_lower']=max(e['time_lower'],a['raw']['lower'])
    caches={}
    needed={str(j['destination_node']) for j in inst['jobs']}
    for vid in ('nominal','quiet3db'):
        m=masters[vid]
        caches[m['mitigation']['db']]={(dest,i):ev.reconstruct(m,city,r)
            for dest,routes in m['routes'].items() if dest in needed for i,r in enumerate(routes)}
    checks=[]
    for e in entries:
        m=copy.deepcopy(masters[e['variant']]);m['cfg']['quiet_receiver_ids']=list(range(e['receivers']))
        td=data[e['variant']]
        if e['receivers']==32:candidates=bank.eligible(e)
        else:
            c={**e,'q':0}
            candidates=[r for r in bank.eligible(c) if ev.legacy.rows_quiet(r['energy'][:e['receivers']],m['cfg'],e['q']).all()]
        best=min(candidates,key=lambda r:(-r['served'],r['latency'],r['chosen'],r['source']))
        upper=min(x['capacity_upper'] for x in entries if weaker(x,e));lower=best['served']
        assert 0<=lower<=upper<=N,(g,key(e),lower,upper)
        e['retention']=dict(lower=lower,upper=upper,target=N,
            classification='full_retention' if lower==N else 'cannot_preserve_all' if upper<N else 'unresolved',
            upper_sources=[key(x) for x in entries if weaker(x,e) and x['capacity_upper']==upper])
        w=ev.customer.witness(m,inst,td,best['chosen'],e['q'],best['source'])
        e['witness']=w;e['time_interval']=None
        if lower==N:
            lb=max(x['time_lower'] for x in entries if weaker(x,e))
            tw=ev.timing.witness(m,inst,td,best['chosen'],A,e['q'],best['source'])
            e['time_interval']=ev.timing.arm_interval(lb,tw,[key(x) for x in entries if weaker(x,e) and x['time_lower']==lb])
        assert ev.core.valid(m,inst,td,best['chosen'],'joint',e['q'])
        check=ev.independent(m,city,w,caches[e['db']]);assert check['passed']
        check.update(group=task['index'],configuration=key(e),solver_optimality_checked=False)
        checks.append(check)
    for e in entries:
        ref=next(x for x in entries if x['variant']==e['variant'] and x['q']==0)
        nom=next(x for x in entries if x['variant']=='nominal' and x['q']==e['q'] and (x['receivers']==e['receivers'] or x['q']==0))
        e['quiet_premium']=None if e['time_interval'] is None else ev.timing.delta_interval(ref['time_interval'],e['time_interval'],N)
        e['certified_rescue']=nom['retention']['upper']<N and e['retention']['lower']==N
        e['nominal_unresolved_to_full']=nom['retention']['classification']=='unresolved' and e['retention']['lower']==N
        e['time_saving_vs_nominal']=None
        if nom['time_interval'] and e['time_interval']:
            a,b=nom['time_interval'],e['time_interval'];lo=max(0.,a['lower']-b['upper']);hi=max(0.,a['upper']-b['lower'])
            if e['variant']=='nominal':lo=hi=0.
            assert lo<=hi
            e['time_saving_vs_nominal']=dict(lower=lo,upper=hi,mean_lower=lo/N,mean_upper=hi/N,
                classification='positive' if lo>.001 else 'numerical_zero' if hi<=.001 else 'unresolved')
    for a in entries:
        for b in entries:
            if not weaker(a,b):continue
            assert a['retention']['lower']>=b['retention']['lower']
            assert a['retention']['upper']>=b['retention']['upper']
            if a['time_interval'] and b['time_interval']:
                assert a['time_interval']['lower']<=b['time_interval']['lower']+1e-7
                assert a['time_interval']['upper']<=b['time_interval']['upper']+1e-7
    # Adding evidence must never discard a previously demonstrated schedule or loosen bounds.
    for old in m3['settings']:
        e=next(e for e in entries if e['variant']=='nominal' and e['receivers']==old['receivers'] and e['q']==old['q'])
        assert e['retention']['lower']>=old['retention']['lower']
        assert e['retention']['upper']<=old['retention']['upper']
        if old['time']:
            assert e['time_interval']['upper']<=old['time']['cumulative']['F']['upper']+1e-7
            assert e['time_interval']['lower']>=old['time']['cumulative']['F']['lower']-1e-7
    assert all(digest(Path(p))==h for p,h in frozen.items())
    result=dict(**task,target=N,allowed_job_ids=A,pool_original_indices=mapping,arms=entries,
                schedules_in_bank=len(bank.records),input_hashes=frozen,new_milp_calls=0)
    save(folder/'result.json',result);save(folder/'checks.json',checks)
    print(g,'verified',len(checks),'configurations;',len(bank.records),'distinct archived schedules',flush=True)
    return result

def summarize(groups):
    rows=[];changes=[];contrasts=[]
    for g in groups:
        old=read(M4/'runs'/f"g{g['index']:02d}"/'result.json')
        for e in g['arms']:
            ti=e['time_interval'];p=e['quiet_premium'];s=e['time_saving_vs_nominal']
            r=dict(group=g['index'],environment=g['environment'],day=g['day'],seed=g['seed'],target=g['target'],
                **{k:e[k] for k in ['variant','fleet','db','q','receivers','certified_rescue','nominal_unresolved_to_full']},
                retained_lower=e['retention']['lower'],retained_upper=e['retention']['upper'],classification=e['retention']['classification'],
                time_lower=None if ti is None else ti['lower'],time_upper=None if ti is None else ti['upper'],
                premium_classification=None if p is None else p['classification'],
                premium_mean_lower=None if p is None else p['mean_lower'],premium_mean_upper=None if p is None else p['mean_upper'],
                saving_classification=None if s is None else s['classification'],
                saving_mean_lower=None if s is None else s['mean_lower'],saving_mean_upper=None if s is None else s['mean_upper'])
            r['allowance5']=('full_retention_excluded' if r['retained_upper']<g['target'] else 'retention_unresolved') if p is None else (
                'within' if p['upper']<=5*g['target']+.001 else 'above' if p['lower']>5*g['target']+.001 else 'cost_unresolved')
            rows.append(r)
            oldarm=next((a for a in old['arms'] if a['variant']==e['variant'] and a['q']==e['q']),None)
            if oldarm and e['receivers']==32:
                ot=oldarm['time_interval'];changes.append(dict(group=g['index'],configuration=key(e),
                    old_classification=oldarm['retention']['classification'],new_classification=r['classification'],
                    old_lower=oldarm['retention']['lower'],new_lower=r['retained_lower'],
                    old_upper=oldarm['retention']['upper'],new_upper=r['retained_upper'],
                    old_time_lower=None if ot is None else ot['lower'],new_time_lower=r['time_lower'],
                    old_time_upper=None if ot is None else ot['upper'],new_time_upper=r['time_upper']))
        for q in [180,360]:
            aa={e['variant']:e['retention'] for e in g['arms'] if e['q']==q and e['receivers']==32}
            full=lambda v:aa[v]['lower']==g['target'];loss=lambda v:aa[v]['upper']<g['target']
            contrasts.append(dict(group=g['index'],q=q,fleet_full_source_excluded=full('fleet3') and loss('quiet3db'),
                source_full_fleet_excluded=full('quiet3db') and loss('fleet3'),
                both_single_excluded_combined_full=loss('fleet3') and loss('quiet3db') and full('combined')))
    aggregates=[]
    for variant,rec,q in sorted({(r['variant'],r['receivers'],r['q']) for r in rows}):
        rr=[r for r in rows if (r['variant'],r['receivers'],r['q'])==(variant,rec,q)]
        c=Counter(r['classification'] for r in rr);p=Counter(r['premium_classification'] for r in rr if r['premium_classification']);s=Counter(r['saving_classification'] for r in rr if r['saving_classification'])
        a=dict(variant=variant,receivers=rec,q=q,groups=len(rr),full=c['full_retention'],excluded=c['cannot_preserve_all'],unresolved=c['unresolved'],
            premium_positive=p['positive'],premium_zero=p['numerical_zero'],premium_unresolved=p['unresolved'],
            certified_rescues=sum(r['certified_rescue'] for r in rr),nominal_unresolved_to_full=sum(r['nominal_unresolved_to_full'] for r in rr),
            paired_full=sum(s.values()),saving_positive=s['positive'],saving_zero=s['numerical_zero'],saving_unresolved=s['unresolved'])
        for metric in ['premium','saving']:
            for end in ['lower','upper']:
                vals=[r[f'{metric}_mean_{end}'] for r in rr if r[f'{metric}_mean_{end}'] is not None]
                a[f'median_{metric}_{end}']=None if not vals else statistics.median(vals)
        a.update({f'allowance5_{k}':sum(r['allowance5']==k for r in rr) for k in ['within','above','full_retention_excluded','retention_unresolved','cost_unresolved']})
        assert len(rr)==36 and sum(c.values())==36 and sum(p.values())==a['full']
        aggregates.append(a)
    summary=dict(groups=36,reference_customer_records=sum(g['target'] for g in groups),arms=len(rows),new_milp_calls=0,
        geometry_checks=sum(len(read(BASE/'groups'/f"g{g['index']:02d}"/'checks.json')) for g in groups),
        aggregates=aggregates,changed_retention_classifications=[c for c in changes if c['old_classification']!=c['new_classification']],
        intervention_contrasts=[dict(q=q,**{k:sum(r[k] for r in contrasts if r['q']==q) for k in ['fleet_full_source_excluded','source_full_fleet_excluded','both_single_excluded_combined_full']}) for q in [180,360]],passed=True)
    csvout(BASE/'summary/all_settings.csv',rows);csvout(BASE/'summary/aggregate.csv',aggregates)
    csvout(BASE/'summary/evidence_changes.csv',changes);csvout(BASE/'summary/intervention_contrasts.csv',contrasts)
    save(BASE/'summary/summary.json',summary)
    save(BASE/'VERIFICATION.json',dict(passed=True,new_milp_calls=0,groups=36,geometry_checks=summary['geometry_checks'],
        fixed_customers=True,fixed_catalogues=True,absolute_nominal_exposure_budgets=True,input_files_unchanged=True,
        inputs={p:h for g in groups for p,h in g['input_hashes'].items()},nesting_and_interval_checks_passed=True))
    print(json.dumps({k:v for k,v in summary.items() if k!='aggregates'},ensure_ascii=False,indent=2))

if __name__=='__main__':
    tasks=read(M4/'design.json')['cases']
    with ProcessPoolExecutor(max_workers=4) as pool: groups=list(pool.map(one,tasks))
    summarize(groups)

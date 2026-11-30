"""Resource interventions on the separately accepted broad-catalogue customers."""
from pathlib import Path
import copy,importlib.util,json,math,sys,time
import numpy as np

BASE=Path(__file__).resolve().parent;CITY=BASE.parent;ROOT=CITY.parent
OPS=CITY/'operations_comparison_20261002';M3=CITY/'china_multidate';M4=CITY/'china_mitigation'
spec=importlib.util.spec_from_file_location('mitigation_evaluator',M4/'evaluate.py')
ev=importlib.util.module_from_spec(spec);spec.loader.exec_module(ev)
spec=importlib.util.spec_from_file_location('operational_solver',OPS/'solver.py')
solver=importlib.util.module_from_spec(spec);spec.loader.exec_module(solver)
VARIANTS=ev.VARIANTS;QUIET=[0,360,180]
def read(p):return json.loads(p.read_text())
def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def key(e):return f"{e['variant']}_q{e['q']}"

def evaluate(original,inst,operation,op_evidence,archives,out,budget=30.):
    acceptance=operation['new_acceptance'];A=acceptance['A'];N=len(A)
    assert acceptance['capacity_closed'] and acceptance['lower']==acceptance['upper']==N
    masters={v['id']:ev.transform(original,v) for v in VARIANTS}
    datasets={v:ev.core.prepare(m,inst) for v,m in masters.items()};d=datasets['nominal']
    mapping=[k for k,o in enumerate(d['opts']) if o['job'] in A]
    assert len(mapping)>0
    identity=lambda data:[(o['job'],o['route'],o['departure'],o['arrival']) for o in data['opts']]
    assert all(identity(dd)==identity(d) for dd in datasets.values())
    bank=ev.WitnessBank(masters['nominal'],inst,d,A,mapping);bank.add([],'empty')
    for archive_name,archive in [('operations',operation),('final_operations',op_evidence)]+archives:
        for chosen,source in ev.walk_chosen(archive,archive_name):
            if not set(chosen)<=set(mapping):continue
            jobs=[d['opts'][k]['job'] for k in chosen]
            if len(jobs)!=len(set(jobs)):continue
            bank.add(chosen,source)
    records=[];entries=[];screened={};allraw=[]
    for v in VARIANTS:
        m=masters[v['id']];dd=datasets[v['id']]
        pool=solver.subset(dd,mapping,inst,v['fleet'])
        for q in QUIET:
            reduced,keep,diagnostic=solver.screening.screen(m,inst,pool,q)
            effective=[mapping[k] for k in keep]
            active=sorted({o['job'] for o in reduced['opts']})
            e=dict(variant=v['id'],fleet=v['fleet'],db=v['db'],q=q,capacity_upper=len(active),
                time_lower=max(0.,sum(min((o['latency'] for o in reduced['opts'] if o['job']==j),default=0.) for j in A)-1e-4),
                input_options=len(mapping),effective_options=len(effective),effective_mapping=effective,
                singleton_blocked_jobs=sorted(set(A)-set(active)),peak_failures=diagnostic['peak_failures'],
                quiet_failures=diagnostic['quiet_failures'],capacity_raw=None,time_raw=None,origin='new_intervention')
            screened[key(e)]=reduced
            if v['id']=='nominal':
                prior=next(a for a in op_evidence['arms'] if a['label']==f'newA_joint_q{q}')
                assert prior['A']==A
                # The old nominal peak-screened domain has the identical effective set.
                oldpool=solver.subset(dd,prior['allowed'],inst,v['fleet'])
                _,oldkeep,_=solver.screening.screen(m,inst,oldpool,q)
                assert set(effective)=={prior['allowed'][k] for k in oldkeep}
                e['origin']='archived_newA_equivalent_domain'
                if prior['classification']=='infeasible':e['capacity_upper']=min(e['capacity_upper'],N-1)
                cap=prior.get('capacity_interval_without_time_cap')
                if cap:e['capacity_upper']=min(e['capacity_upper'],cap['upper'])
                if prior['interval']:
                    assert prior['interval']['metric']=='total_completion_seconds'
                    e['time_lower']=max(e['time_lower'],prior['interval']['lower'])
                if prior['raw'].get('objective')=='time' and prior['raw'].get('lower') is not None:
                    e['time_lower']=max(e['time_lower'],prior['raw']['lower'])
            entries.append(e)
    def call(e,objective,full):
        pool=screened[key(e)]
        if not len(pool['opts']) and not full:
            r=dict(status=0,message='Empty effective catalogue',chosen=[],lower=-1e-6,upper=0.,seconds=0.,analytic=True)
        else:r=solver.solve(masters[e['variant']],inst,pool,A,'joint',e['q'],objective,budget,full=full)
        if r['chosen'] is not None:r['chosen']=[e['effective_mapping'][k] for k in r['chosen']]
        label=key(e)+'_'+objective
        r.update(label=label,variant=e['variant'],q=e['q'],fleet=e['fleet'],db=e['db'],objective=objective,
                 full=full,A=A,mapping=e['effective_mapping'],catalogue='shared_full_physical_newA')
        if r['chosen'] is not None:
            assert bank.add(r['chosen'],label)
            assert any(w['chosen']==sorted(r['chosen']) for w in bank.eligible(e))
            records.append(dict(variant=e['variant'],q=e['q'],chosen=r['chosen'],source=label))
        with (out/'raw_solves.jsonl').open('a') as f:f.write(json.dumps(r,allow_nan=False)+'\n')
        allraw.append(r)
        save(out/'progress.json',dict(stage=label,actual_milp_calls=sum(not a['analytic'] for a in allraw)))
        return {k:v for k,v in r.items() if k!='mapping'}
    for e in entries:
        if e['variant']=='nominal':continue
        if bank.best(e)['served']<N:
            r=call(e,'capacity',False);e['capacity_raw']=r
            if r['lower'] is not None:e['capacity_upper']=min(e['capacity_upper'],math.floor(-r['lower']+1e-6))
        best=bank.best(e);e['gate_full']=best['served']==N
        if e['gate_full']:
            lb=max(x['time_lower'] for x in entries if ev.easier(x,e))
            if best['latency']-lb<=.001:
                e['time_skip']='Already closed by a valid bound and checked full-customer schedule'
            else:
                r=call(e,'time',True);e['time_raw']=r
                assert r['status']!=2,'Known full-customer feasibility contradicted'
                if r['lower'] is not None:e['time_lower']=max(e['time_lower'],r['lower'])
    # All scheduled calls finish before common-evidence comparison.
    for e in entries:
        best=bank.best(e);lower=best['served'];upper=min(x['capacity_upper'] for x in entries if ev.easier(x,e))
        assert 0<=lower<=upper<=N,(key(e),lower,upper,N)
        e['retention']=dict(lower=lower,upper=upper,target=N,
            classification='full_retention' if lower==N else 'cannot_preserve_all' if upper<N else 'unresolved',
            upper_sources=[key(x) for x in entries if ev.easier(x,e) and x['capacity_upper']==upper])
        e['time_interval']=None;e['witness']=dict(chosen=best['chosen'],source=best['source'])
        if lower==N:
            lb=max(x['time_lower'] for x in entries if ev.easier(x,e));ub=best['latency']
            assert lb<=ub+1e-7,(key(e),lb,ub)
            e['time_interval']=dict(lower=lb,upper=ub,closed=ub-lb<=.001,
                lower_sources=[key(x) for x in entries if ev.easier(x,e) and x['time_lower']==lb],upper_source=best['source'])
        records.append(dict(variant=e['variant'],q=e['q'],chosen=best['chosen'],source=key(e)+'_final'))
    for e in entries:
        ref=next(x for x in entries if x['variant']==e['variant'] and x['q']==0)
        nom=next(x for x in entries if x['variant']=='nominal' and x['q']==e['q'])
        e['quiet_premium']=None if e['time_interval'] is None else ev.timing.delta_interval(ref['time_interval'],e['time_interval'],N)
        e['certified_rescue']=nom['retention']['upper']<N and e['retention']['lower']==N
        e['nominal_unresolved_to_full']=nom['retention']['classification']=='unresolved' and e['retention']['lower']==N
        e['time_saving_vs_nominal']=None
        if e['time_interval'] and nom['time_interval']:
            ni,ei=nom['time_interval'],e['time_interval'];lo=max(0.,ni['lower']-ei['upper']);hi=max(0.,ni['upper']-ei['lower'])
            if e['variant']=='nominal':lo=hi=0.
            assert lo<=hi
            e['time_saving_vs_nominal']=dict(lower=lo,upper=hi,mean_lower=lo/N,mean_upper=hi/N,
                classification='positive' if lo>.001 else 'numerical_zero' if hi<=.001 else 'unresolved')
    for a in entries:
        for b in entries:
            if not ev.easier(a,b):continue
            assert a['retention']['lower']>=b['retention']['lower'] and a['retention']['upper']>=b['retention']['upper']
            if a['time_interval'] and b['time_interval']:
                assert a['time_interval']['lower']<=b['time_interval']['lower']+1e-7
                assert a['time_interval']['upper']<=b['time_interval']['upper']+1e-7
    result=dict(target=N,allowed_job_ids=A,original_A=operation['original_A'],shared_physical_mapping=mapping,
        arms=entries,requests=len(allraw),actual_milp_calls=sum(not r['analytic'] for r in allraw),
        shared_evidence_schedules=[dict(chosen=r['chosen'],source=r['source']) for r in bank.records.values()],
        full_physical_options=len(d['opts']),customer_scope='fixed archived newA; not reselected',
        catalogue_scope='full physical options before nominal peak/quiet screening',absolute_nominal_exposure_budgets=True)
    return result,records,masters,datasets

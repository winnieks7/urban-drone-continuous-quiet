"""Fixed-customer evaluation over a partially ordered family of quiet requirements."""
from pathlib import Path
import copy, sys
import numpy as np
BASE=Path(__file__).resolve().parent;CITY=BASE.parent
sys.path.insert(0,str(CITY/'time_cost'))
import time_core as timing
customer=timing.prior;interaction=customer.prior
core,legacy=timing.core,timing.legacy
independent,reconstruct=timing.independent,timing.reconstruct
DEFAULT_CONDITIONS=[dict(q=q,receivers=r) for q in [360,180,60] for r in [32,8]]


def configure(original,r):
    m=copy.copy(original);m['cfg']=copy.deepcopy(original['cfg'])
    m['cfg'].update(periodic=False,quiet_receiver_ids=list(range(r)),objective='capacity',solver_threads=1,solver_presolve=True)
    return m


def weaker(a,b):
    """q=0 is unconstrained in quiet, even with more diagnostic receivers."""
    return a['q']==0 or (a['q']<=b['q'] and a['receivers']<=b['receivers'])


def solve_capacity(m,inst,data,pool,mapping,A,q,budget):
    r=legacy.enhance(m,inst,pool,q,budget=budget)
    def remap(record):
        record['chosen']=[mapping[k] for k in record['chosen']]
        record['schedule']=[data['opts'][k] for k in record['chosen']]
        record['metrics']=core.metrics(m,inst,data,record['chosen'])
        assert set(record['metrics']['served_ids'])<=A
        assert core.valid(m,inst,data,record['chosen'],'joint',q)
    remap(r)
    if r['raw_milp'] is not None:remap(r['raw_milp'])
    r['heuristic_chosen']=[mapping[k] for k in r['heuristic_chosen']]
    r['heuristic_metrics']=core.metrics(m,inst,data,r['heuristic_chosen'])
    r.update(nominal_budget_seconds=budget,allowed_job_ids=sorted(A))
    assert r['capacity_upper']<=len(A)
    return r


def evaluate(original,inst,data,budget=30.,conditions=None,progress=None):
    conditions=copy.deepcopy(DEFAULT_CONDITIONS if conditions is None else conditions)
    reference=dict(q=max(c['q'] for c in conditions),receivers=max(c['receivers'] for c in conditions))
    base=configure(original,reference['receivers']);masters={r:configure(original,r) for r in {c['receivers'] for c in conditions}}
    targets=[];available=[];cache={};requests=1;actual=0
    R=interaction.relax(base,inst,data,reference['q'],budget=budget)
    actual+=int(R.get('raw_milp') is not None)
    A=set(R['metrics']['served_ids']);target=len(A)
    def target_record(label,record,q,r):
        targets.append(dict(label=label,record=record,q=q,receivers=r))
    def capacity_targets(label,record,q,r):
        target_record(label,record,q,r)
        if record.get('raw_milp') is not None:target_record(label+'_raw',record['raw_milp'],q,r)
        h=copy.deepcopy(record);h.update(chosen=record['heuristic_chosen'],schedule=[data['opts'][k] for k in record['heuristic_chosen']],metrics=record['heuristic_metrics'])
        target_record(label+'_heuristic',h,q,r)
        return [record]+([record['raw_milp']] if record.get('raw_milp') is not None else [])+[h]
    capacity_targets('R_capacity',R,0,reference['receivers'])
    result=dict(reference=reference,R_capacity=R,target=target,allowed_job_ids=sorted(A),
        reference_capacity_closed=target==R['capacity_upper'],settings=[],R_time=None)
    if progress:progress('reference',dict(target=target,upper=R['capacity_upper']))
    if not result['reference_capacity_closed'] or not target:
        label='empty' if result['reference_capacity_closed'] else 'reference_unresolved'
        result['settings']=[dict(**c,classification=label,retention=None,time=None) for c in conditions]
        result.update(requests=requests,actual_milp_calls=actual)
        return result,targets
    pool,mapping,diag=timing.shared_pool(base,inst,data,A,reference['q'])
    mapping=list(map(int,mapping));mapping_set=set(mapping)
    const=timing.constants(inst,pool,A)
    def add(label,record):
        assert set(record['chosen'])<=mapping_set
        assert set(record['metrics']['served_ids'])<=A
        key=tuple(sorted(record['chosen']))
        if not any(w['key']==key for w in available):
            available.append(dict(key=key,source=label,chosen=list(record['chosen']),served=record['metrics']['served'],latency=record['metrics']['latency_seconds']))
    def eligible(c):
        output=[];m=masters[c['receivers']]
        for w in available:
            key=(w['key'],c['q'],c['receivers'])
            if key not in cache:
                energy=data['energies'][:,:,w['chosen']].sum(axis=2)
                cache[key]=bool(legacy.rows_quiet(energy[:c['receivers']],m['cfg'],c['q']).all())
            if cache[key]:output.append(w)
        return output
    def cap_witness(w,c):
        return customer.witness(masters[c['receivers']],inst,data,w['chosen'],c['q'],w['source'])
    def full_best(c):
        return min((w for w in eligible(c) if w['served']==target),key=lambda w:(w['latency'],w['key'],w['source']))
    add('R_capacity',R)
    rt=timing.solve_arm(base,inst,data,pool,mapping,A,0,'R',budget)
    result['R_time']=rt;requests+=1;actual+=1;target_record('R_time',rt,0,reference['receivers']);add('R_time',rt)
    entries=[]
    for c in conditions:
        m=masters[c['receivers']];q=c['q'];label=f"q{q}_r{c['receivers']}"
        candidates=eligible(c);best=max((w['served'] for w in candidates),default=0)
        cap=None;cap_upper=target
        if best<target:
            cap=solve_capacity(m,inst,data,pool,mapping,A,q,budget);requests+=1;actual+=int(cap['raw_milp'] is not None)
            for i,record in enumerate(capacity_targets(label+'_capacity',cap,q,c['receivers'])):add(label+'_capacity_'+str(i),record)
            cap_upper=min(target,cap['capacity_upper'])
        candidates=eligible(c)
        assert candidates
        w=min(candidates,key=lambda w:(-w['served'],w['latency'],w['key']))
        baseline_passed=core.valid(m,inst,data,R['chosen'],'joint',q)
        gate=customer.interval_view(target,baseline_passed,cap_witness(w,c),[('target_or_capacity',cap_upper)])
        ft=None
        if gate['lower']==target:
            ft=timing.solve_arm(m,inst,data,pool,mapping,A,q,label,budget)
            requests+=1;actual+=1;target_record(label+'_time',ft,q,c['receivers']);add(label+'_time',ft)
        entries.append(dict(**c,baseline_passed=baseline_passed,gate_retention=gate,capacity=cap,time_raw=ft))
        if progress:progress(label,dict(retention=gate['classification'],lower=gate['lower'],upper=gate['upper'],time_status=None if ft is None else ft['status']))
    # Final evidence assembly after all allocated solves; no added solves.
    for e in entries:
        c=dict(q=e['q'],receivers=e['receivers']);m=masters[c['receivers']]
        w=min(eligible(c),key=lambda w:(-w['served'],w['latency'],w['key']))
        rw=cap_witness(w,c)
        uppers=[('target',target)]+[(f"q{x['q']}_r{x['receivers']}",x['gate_retention']['upper']) for x in entries if weaker(x,c)]
        e['retention']=customer.interval_view(target,e['baseline_passed'],rw,uppers)
        e['retention_witness']=rw;e['classification']=e['retention']['classification'];e['time']=None
        target_record(f"q{c['q']}_r{c['receivers']}_retention_final",rw,c['q'],c['receivers'])
        if e['retention']['lower']==target:
            rc=dict(q=0,receivers=c['receivers'])
            rb=full_best(rc);fb=full_best(c)
            tr=timing.witness(m,inst,data,rb['chosen'],A,0,rb['source'])
            tf=timing.witness(m,inst,data,fb['chosen'],A,c['q'],fb['source'])
            bounds=[('shared_R_lower',rt['time_lower'])]+[(f"q{x['q']}_r{x['receivers']}_lower",x['time_raw']['time_lower']) for x in entries if weaker(x,c) and x['time_raw'] is not None]
            lower=max(v for _,v in bounds)
            pair=timing.pair_view(timing.arm_interval(rt['time_lower'],tr,['shared_R_lower']),
                timing.arm_interval(lower,tf,[s for s,v in bounds if v==lower]),target)
            e['time']=dict(cumulative=pair,witnesses=dict(R=tr,F=tf),evaluation='allocated_solve' if e['time_raw'] is not None else 'post_gate_witness')
            target_record(f"q{c['q']}_r{c['receivers']}_R_final",tr,0,c['receivers'])
            target_record(f"q{c['q']}_r{c['receivers']}_F_final",tf,c['q'],c['receivers'])
    for weak in entries:
        for strong in entries:
            if weaker(weak,strong):
                assert weak['retention']['upper']>=strong['retention']['lower']
                if weak['time'] is not None and strong['time'] is not None:
                    assert weak['time']['cumulative']['F']['lower']<=strong['time']['cumulative']['F']['upper']
    result.update(settings=entries,pool_original_indices=mapping,pool_diagnostics=diag,constants=const,
        requests=requests,actual_milp_calls=actual)
    assert requests<=2+2*len(conditions)
    return result,targets

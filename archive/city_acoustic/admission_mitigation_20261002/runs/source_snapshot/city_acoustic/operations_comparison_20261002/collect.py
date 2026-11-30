"""Rebuild complete tables with explicit bound transfer and paired denominators."""
from pathlib import Path
import copy, csv, hashlib, json, statistics

BASE = Path(__file__).resolve().parent
CITY = BASE.parent


def save(p,obj): p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def csvout(p,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)


def weaker(a,b):
    return (a['policy']!='exposure' and b['policy']!='exposure' and a['A']==b['A'] and a['q']<=b['q']
            and set(b['allowed'])<=set(a['allowed']) and (a['policy']=='joint' or a['policy']==b['policy']
                or (a['policy']=='batch_extended' and b['policy']=='batch')))


def feasible_weaker(a,b):
    pa='joint' if a['policy']=='exposure' else a['policy']
    pb='joint' if b['policy']=='exposure' else b['policy']
    caps=(a['time_cap'] is None or (b['time_cap'] is not None and b['time_cap']<=a['time_cap']+1e-7))
    return (a['A']==b['A'] and a['q']<=b['q'] and set(b['allowed'])<=set(a['allowed']) and caps
            and (pa=='joint' or pa==pb or (pa=='batch_extended' and pb=='batch')))


def contrast(f,r,n,nonnegative=True):
    if f['interval'] is None or r['interval'] is None:return None
    assert f['A']==r['A'] and f['interval']['metric']==r['interval']['metric']=='total_completion_seconds'
    lo=f['interval']['lower']-r['interval']['upper'];hi=f['interval']['upper']-r['interval']['lower']
    if nonnegative:lo=max(0.,lo);hi=max(0.,hi)
    assert lo<=hi+1e-5
    return dict(lower=lo,upper=hi,per_customer_lower=lo/n,per_customer_upper=hi/n,
                classification='positive' if lo>1e-3 else 'zero' if hi<=1e-3 else 'unresolved')


def summarize_contrasts(rows):
    pairs=[r for r in rows if r.get('lower') is not None]
    return dict(groups=len(rows),paired_full=len(pairs),positive=sum(r['classification']=='positive' for r in pairs),
        zero=sum(r['classification']=='zero' for r in pairs),unresolved_pairs=sum(r['classification']=='unresolved' for r in pairs),
        median_per_customer_lower=None if not pairs else statistics.median(r['per_customer_lower'] for r in pairs),
        median_per_customer_upper=None if not pairs else statistics.median(r['per_customer_upper'] for r in pairs))


def main():
    completion=json.loads((BASE/'completion.json').read_text());assert completion['groups']==36 and completion['all_checks_passed']
    out=BASE/'summary';out.mkdir(exist_ok=True)
    groups=[json.loads(p.read_text()) for p in sorted((BASE/'runs').glob('g*/result.json'))]
    assert len(groups)==36 and sum(g['target'] for g in groups)==275
    allrows=[];natural=[];comparisons=[];premiums=[];pool=[];acceptance=[];transfers=[];exposure=[]
    for g in groups:
        arms=copy.deepcopy(g['arms'])
        extension=json.loads((BASE/'baseline_extension'/f"g{g['index']:02d}"/'result.json').read_text())
        assert extension['all_checks_passed']
        arms+=copy.deepcopy(extension['arms'])
        # New witnesses improve all compatible policies, not only the extension.
        for r in arms:
            ws=[]
            if r['witness']:ws.append(r['witness'])
            for w in extension['new_witnesses']:
                if set(w['jobs'])!=set(r['A']) or not set(w['chosen'])<=set(r['allowed']):continue
                if r['q'] not in w['padded_q_pass']:continue
                if r['time_cap'] is not None and w['time']>r['time_cap']+1e-5:continue
                if r['policy']=='route_first' and not w['original_route_first']:continue
                if r['policy']=='batch' and not w['original_batch']:continue
                if r['policy']=='batch_extended' and not w['extended_batch']:continue
                ws.append(w)
            if ws:
                assert r['raw']['status']!=2
                if r['policy']=='exposure':
                    emin=min(w['exposure'] for w in ws)
                    w=min((w for w in ws if w['exposure']<=emin+1e-9),key=lambda w:(w['time'],w['chosen']))
                    upper=w['exposure'];metric='exposure_pa2_s';tol=1e-8
                else:
                    w=min(ws,key=lambda w:(w['time'],w['chosen']));upper=w['time'];metric='total_completion_seconds';tol=1e-3
                lb=max(0.,r['raw']['lower'] or 0.) if r['interval'] is None else r['interval']['lower']
                assert lb<=upper+1e-5
                r['witness']=copy.deepcopy(w);r['classification']='full_retention'
                r['interval']=dict(lower=lb,upper=upper,metric=metric,closed=upper-lb<=tol)
        by={r['label']:r for r in arms};assert len(by)==36
        old=json.loads((CITY/'china_multidate/runs'/f"g{g['index']:02d}"/'result.json').read_text())
        old_m4=json.loads((CITY/'china_mitigation/runs'/f"g{g['index']:02d}"/'result.json').read_text())
        # Existing lower bounds concern exactly the same strict finite catalogue.
        for q in [0,60,180,360]:
            r=by[f'strict_joint_q{q}']
            entry=None if q==0 else next(x for x in old['settings'] if x['q']==q and x['receivers']==32)
            lb=old['R_time']['time_lower'] if q==0 else None if entry['time'] is None else entry['time']['cumulative']['F']['lower']
            if lb is not None and r['interval'] is not None and lb>r['interval']['lower']:
                transfers.append(dict(group=g['index'],source='archived_M3',target=r['label'],lower=lb))
                r['interval']['lower']=lb
            if entry is not None and entry['retention']['upper']<g['target']:
                assert r['witness'] is None
                r['classification']='infeasible'
            if q in (0,180,360):
                e4=next(x for x in old_m4['arms'] if x['q']==q and x['variant']=='nominal')
                assert old_m4['allowed_job_ids']==r['A'] and set(old_m4['pool_original_indices'])==set(r['allowed'])
                if e4['retention']['upper']<g['target']:
                    assert r['witness'] is None
                    r['classification']='infeasible'
                if e4['time_interval'] is not None and r['interval'] is not None:
                    lb4=e4['time_interval']['lower']
                    if lb4>r['interval']['lower']:
                        transfers.append(dict(group=g['index'],source='archived_M4_nominal',target=r['label'],lower=lb4))
                        r['interval']['lower']=lb4
        # Two passes propagate aliases and weak-to-strong bounds across the small poset.
        for _ in range(3):
            for r in arms:
                if 'alias_of' in r:
                    original=by[r['alias_of']]
                    assert original['classification']==r['classification'] or r['classification']=='unresolved'
                    if original['classification']=='infeasible':r['classification']='infeasible'
                    if original['interval'] and r['interval']:
                        r['interval']['lower']=max(r['interval']['lower'],original['interval']['lower'])
                feasible_sources=[x for x in arms if feasible_weaker(x,r)]
                impossible=any(x['classification']=='infeasible' for x in feasible_sources)
                if r['time_cap'] is not None:
                    impossible=impossible or any(x['interval'] and x['interval']['metric']=='total_completion_seconds'
                        and x['interval']['lower']>r['time_cap']+1e-3 for x in feasible_sources)
                if impossible:
                    assert r['witness'] is None
                    r['classification']='infeasible'
                if r['policy']=='exposure':
                    if r['interval']:
                        candidates=[x for x in feasible_sources if x['policy']=='exposure' and x['interval']]
                        r['interval']['lower']=max(x['interval']['lower'] for x in candidates)
                        assert r['interval']['lower']<=r['interval']['upper']+1e-8
                        r['interval']['closed']=r['interval']['upper']-r['interval']['lower']<=1e-8
                    continue
                sources=[x for x in arms if weaker(x,r)]
                if any(x['classification']=='infeasible' for x in sources):
                    assert r['witness'] is None
                    r['classification']='infeasible'
                if r['interval']:
                    source=max((x for x in sources if x['interval']),key=lambda x:x['interval']['lower'])
                    if source['interval']['lower']>r['interval']['lower']:
                        r['interval']['lower']=source['interval']['lower']
                        transfers.append(dict(group=g['index'],source=source['label'],target=r['label'],lower=r['interval']['lower']))
                    assert r['interval']['lower']<=r['interval']['upper']+1e-5
                    r['interval']['closed']=r['interval']['upper']-r['interval']['lower']<=1e-3
        meta={k:g[k] for k in ('index','region','environment','side','seed','day')}
        for r in arms:
            w=r['witness'];iv=r['interval'];met={} if w is None else w['metrics']
            allrows.append(dict(**meta,label=r['label'],policy=r['policy'],q=r['q'],target=len(r['A']),
                allowance=r['allowance'],time_cap=r['time_cap'],classification=r['classification'],
                objective=None if iv is None else iv['metric'],objective_lower=None if iv is None else iv['lower'],
                objective_upper=None if iv is None else iv['upper'],closed=None if iv is None else iv['closed'],
                witness_total_time=met.get('latency_seconds'),witness_exposure=met.get('exposure_upper_pa2_s'),
                witness_min_quiet=met.get('minimum_quiet_lower_seconds'),alias_of=r.get('alias_of'),
                raw_status=r['raw']['status'],witness_source=None if w is None else w['source']))
            if r['label'].startswith('strict_') and r['q']==0:
                natural.append(dict(**meta,label=r['label'],full=w is not None,target=len(r['A']),
                    min_quiet=met.get('minimum_quiet_lower_seconds'),time=met.get('latency_seconds'),
                    exposure=met.get('exposure_upper_pa2_s'),objective_closed=None if iv is None else iv['closed'],
                    **{f'continuous_q{q}':None if w is None else met['minimum_quiet_lower_seconds']>=q-1e-7 for q in (60,180,360)}))
        for q in [0,60,180,360]:
            joint=by[f'strict_joint_q{q}']
            for policy in ('route_first','batch','route_eligible','batch_extended'):
                b=by[f'strict_{policy}_q{q}'];d=contrast(b,joint,g['target'])
                comparisons.append(dict(**meta,q=q,policy=policy,joint_class=joint['classification'],baseline_class=b['classification'],
                    joint_full_baseline_infeasible=joint['witness'] is not None and b['classification']=='infeasible',
                    **(d or dict(lower=None,upper=None,classification='unpaired'))))
            broad=by[f'broad_joint_q{q}'];d=contrast(joint,broad,g['target'])
            pool.append(dict(**meta,q=q,strict_options=g['strict_options'],broad_options=g['broad_fixed_A_options'],
                strict_class=joint['classification'],broad_class=broad['classification'],
                **(d or dict(lower=None,upper=None,classification='unpaired'))))
            for allowance in (0,60):
                r=by[f'strict_exposure{allowance}_q{q}'];base=by[f'strict_exposure{allowance}_q0']
                iv=r['interval'];bi=base['interval'];ei=None
                if iv and bi:
                    lo=max(0.,iv['lower']-bi['upper']);hi=max(0.,iv['upper']-bi['lower'])
                    assert lo<=hi+1e-8
                    ei=dict(exposure_increment_lower=lo,exposure_increment_upper=hi,
                            exposure_increment_positive=lo>1e-8)
                exposure.append(dict(**meta,q=q,allowance=allowance,classification=r['classification'],
                    reference_class=base['classification'],**(ei or {})))
            if q:
                for catalogue in ('strict','broad','newA'):
                    r=by[f'{catalogue}_joint_q0'];f=by[f'{catalogue}_joint_q{q}'];d=contrast(f,r,len(f['A']))
                    premiums.append(dict(**meta,q=q,catalogue=catalogue,target=len(f['A']),F_class=f['classification'],
                        **(d or dict(lower=None,upper=None,classification='unpaired'))))
        new=g['new_acceptance']
        acceptance.append(dict(**meta,old_count=g['target'],new_count=new['lower'],new_upper=new['upper'],
            closed=new['capacity_closed'],same_A=new['same_A'],old_A=';'.join(map(str,g['original_A'])),
            new_A=';'.join(map(str,new['A'])),added=';'.join(map(str,sorted(set(new['A'])-set(g['original_A'])))),
            removed=';'.join(map(str,sorted(set(g['original_A'])-set(new['A']))))))
        save(out/f'g{g["index"]:02d}_evidence.json',dict(arms=arms))
    tables={'all_settings':allrows,'natural_quiet':natural,'policy_comparisons':comparisons,
            'quiet_premiums':premiums,'catalogue_effects':pool,'new_acceptance':acceptance,
            'exposure_tradeoffs':exposure,'bound_transfers':transfers}
    for name,rows in tables.items():csvout(out/f'{name}.csv',rows)
    aggregate=[]
    for label in dict.fromkeys(r['label'] for r in allrows):
        rows=[r for r in allrows if r['label']==label]
        aggregate.append(dict(label=label,groups=len(rows),full=sum(r['classification']=='full_retention' for r in rows),
            infeasible=sum(r['classification']=='infeasible' for r in rows),unresolved=sum(r['classification']=='unresolved' for r in rows),
            objective_closed=sum(bool(r['closed']) for r in rows)))
    csvout(out/'aggregate.csv',aggregate)
    agmap={r['label']:r for r in aggregate}
    contrast_summary={f'{p}_q{q}':summarize_contrasts([r for r in comparisons if r['policy']==p and r['q']==q])
                      for p in ('route_first','batch','route_eligible','batch_extended') for q in [0,60,180,360]}
    premium_summary={f'{c}_q{q}':summarize_contrasts([r for r in premiums if r['catalogue']==c and r['q']==q])
                     for c in ('strict','broad','newA') for q in [60,180,360]}
    natural_summary=[]
    for label in dict.fromkeys(r['label'] for r in natural):
        rows=[r for r in natural if r['label']==label];full=[r for r in rows if r['full']]
        natural_summary.append(dict(label=label,groups=36,full=len(full),
            median_min_quiet=None if not full else statistics.median(r['min_quiet'] for r in full),
            **{f'continuous_q{q}':sum(bool(r[f'continuous_q{q}']) for r in full) for q in (60,180,360)}))
    extension_done=json.loads((BASE/'baseline_extension/completion.json').read_text())
    exposure_summary={}
    exposure_witness_pairs=[]
    for allowance in (0,60):
        for q in (60,180,360):
            rows=[r for r in exposure if r['allowance']==allowance and r['q']==q]
            paired=[r for r in rows if 'exposure_increment_lower' in r]
            same_bound=sum(r['exposure_increment_upper']<=1e-8 for r in paired)
            exposure_summary[f'allowance{allowance}_q{q}']=dict(groups=36,paired_full=len(paired),
                positive_exposure_increment=sum(r['exposure_increment_positive'] for r in paired),
                zero_exposure_increment=same_bound,
                unresolved_exposure_increment=len(paired)-same_bound-sum(r['exposure_increment_positive'] for r in paired))
            for j in range(36):
                rr=next(r for r in allrows if r['index']==j and r['label']==f'strict_exposure{allowance}_q{q}')
                bb=next(r for r in allrows if r['index']==j and r['label']==f'strict_exposure{allowance}_q0')
                if rr['witness_total_time'] is None or bb['witness_total_time'] is None:continue
                exposure_witness_pairs.append(dict(index=j,allowance=allowance,q=q,
                    same_exposure=abs(rr['witness_exposure']-bb['witness_exposure'])<=1e-8,
                    exposure_change=rr['witness_exposure']-bb['witness_exposure'],
                    time_change=rr['witness_total_time']-bb['witness_total_time'],
                    quiet_change=rr['witness_min_quiet']-bb['witness_min_quiet'],
                    original_quiet=bb['witness_min_quiet'],new_quiet=rr['witness_min_quiet']))
    csvout(out/'exposure_witness_pairs.csv',exposure_witness_pairs)
    summary=dict(completion=completion,extension_completion=extension_done,groups=36,arms=len(allrows),aggregate=agmap,
        policy_contrasts=contrast_summary,quiet_premiums=premium_summary,natural_quiet=natural_summary,
        exposure_tradeoffs=exposure_summary,
        same_exposure_longer_quiet_pairs=sum(r['same_exposure'] and r['quiet_change']>1e-7 for r in exposure_witness_pairs),
        catalogue_options_changed=sum(r['q']==0 and r['strict_options']!=r['broad_options'] for r in pool),
        catalogue_q0_time=summarize_contrasts([r for r in pool if r['q']==0]),
        new_acceptance=dict(closed=sum(r['closed'] for r in acceptance),same_A=sum(r['same_A'] for r in acceptance),
            greater_count=sum(r['new_count']>r['old_count'] for r in acceptance),
            old_customer_records=sum(r['old_count'] for r in acceptance),new_customer_records=sum(r['new_count'] for r in acceptance)),
        failures_included=True,denominator='36 scenario groups; 18 task-date samples paired across two depot locations; no independence-based p-values')
    assert len(allrows)==1296 and all(r['full']+r['infeasible']+r['unresolved']==36 for r in aggregate)
    save(out/'summary.json',summary)
    save(out/'numeric_checks.json',dict(passed=True,groups=36,arms=1296,paired_customer_ids_checked=True,
        bound_consistency_checked=True,all_classifications_accounted_for=True,source_result_files=36,
        no_inferential_p_values=True,sha256={str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((BASE/'runs').glob('g*/result.json'))}))
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()

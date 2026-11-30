"""Recompute the published accounting and bound transformations from saved evidence."""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import json
import math

BASE=Path(__file__).resolve().parent; ROOT=BASE.parents[1]


def read(p):return json.loads(p.read_text())
def weak(a,b):return a['q']<=b['q'] and a['fleet']>=b['fleet'] and a['db']<=b['db']
def close(a,b):assert math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-8),(a,b)
def name(a):return f"{a['variant']}_q{a['q']}"


def main():
    rows=list(csv.DictReader((BASE/'summary/all_settings.csv').open()))
    assert len(rows)==288
    indexed={(int(r['group']),r['variant'],int(r['q'])):r for r in rows};assert len(indexed)==288
    reg=read(BASE/'registration.json')
    for p,h in reg['files'].items():assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p
    for p,h in read(BASE/'summary/evidence_hashes.json').items():assert hashlib.sha256((BASE/p).read_bytes()).hexdigest()==h,p
    calls=times=upper_sources=lower_sources=0; statuses=Counter();Nsum=0
    for j in range(36):
        r=read(BASE/'runs'/f'g{j:02d}'/'result.json')
        old=read(BASE.parent/'china_multidate/runs'/f'g{j:02d}'/'result.json')
        N=r['target'];Nsum+=N;const=r['constants'];M=const['M']
        assert r['allowed_job_ids']==old['allowed_job_ids'] and r['pool_original_indices']==old['pool_original_indices']
        assert M==const['Lmax']+1 and N==len(r['allowed_job_ids'])==const['target']
        arms={name(a):a for a in r['arms']};assert len(arms)==12
        cc=0
        for a in arms.values():
            for rec in ([a['time_raw']] if a['time_raw'] is not None else [])+([a['capacity']['raw_milp']] if a['capacity'] is not None and a['capacity']['raw_milp'] is not None else []):
                cc+=1;statuses[str(rec['status'])]+=1
                assert set(rec['chosen'])<=set(r['pool_original_indices'])
                assert set(rec['metrics']['served_ids'])<=set(r['allowed_job_ids'])
            if a['time_raw'] is not None:
                x=a['time_raw'];assert x['constants']==const
                dual=x['dual_bound'];converted=None if dual is None else dual+M*N
                if converted is not None:close(converted,x['converted_lower_unpadded'])
                expected=max(0.,const['analytic_minimum']-.0001,-math.inf if converted is None else converted-.0001)
                close(expected,x['time_lower']);close(a['time_lower'],expected)
                if x['full_commitment_incumbent']:close(x['time_upper'],x['metrics']['latency_seconds'])
                else:assert x['time_upper'] is None
                times+=1
            if a['variant']=='nominal':
                if a['q']==0:close(a['time_lower'],old['R_time']['time_lower'])
                else:
                    archived=next(x for x in old['settings'] if x['q']==a['q'] and x['receivers']==32)
                    assert a['capacity_upper']==archived['retention']['upper']
                    expected=max(0.,const['analytic_minimum']-.0001) if archived['time'] is None else archived['time']['cumulative']['F']['lower']
                    close(a['time_lower'],expected)
            possible=[x for x in arms.values() if weak(x,a)]
            expected_upper=min(x['capacity_upper'] for x in possible)
            iv=a['retention'];assert iv['upper']==expected_upper and iv['lower']==a['retention_witness']['metrics']['served']
            assert iv['upper_sources']==[name(x) for x in possible if x['capacity_upper']==expected_upper]
            for s in iv['upper_sources']:assert weak(arms[s],a);upper_sources+=1
            expected_label='full_retention' if iv['lower']==N else ('cannot_preserve_all' if iv['upper']<N else 'unresolved')
            assert iv['classification']==expected_label and 0<=iv['lower']<=iv['upper']<=N
            if iv['lower']==N:
                t=a['time_interval'];expected_lower=max(x['time_lower'] for x in possible)
                close(t['lower'],expected_lower);close(t['upper'],a['time_witness']['metrics']['latency_seconds'])
                assert t['lower_sources']==[name(x) for x in possible if x['time_lower']==expected_lower]
                for s in t['lower_sources']:assert weak(arms[s],a);lower_sources+=1
                assert 0<=t['lower']<=t['upper']
            else:assert a['time_interval'] is None
        assert cc==r['actual_milp_calls'];calls+=cc
        for e in r['settings']:
            x=indexed[(j,e['variant'],e['q'])];iv=e['retention']
            assert int(x['retained_lower'])==iv['lower'] and int(x['retained_upper'])==iv['upper'] and x['classification']==iv['classification']
            base=arms[f"nominal_q{e['q']}"]
            assert e['certified_rescue']==(base['retention']['upper']<N and iv['lower']==N)
            if e['time_interval'] is not None:
                rr=arms[f"{e['variant']}_q0"]['time_interval'];ff=e['time_interval'];d=e['quiet_premium']
                close(d['lower'],max(0.,ff['lower']-rr['upper']));close(d['upper'],ff['upper']-rr['lower'])
                for endpoint in ['lower','upper']:
                    close(d['mean_'+endpoint],d[endpoint]/N)
                    close(float(x['mean_premium_'+endpoint+'_s']),d['mean_'+endpoint])
                    close(float(x['mean_time_'+endpoint+'_s']),ff[endpoint]/N)
                label='positive' if d['lower']>.001 else ('numerical_zero' if d['upper']<=.001 else 'unresolved')
                assert d['classification']==label
                if base['time_interval'] is not None:
                    d=e['time_saving_vs_nominal'];bn=base['time_interval']
                    lo=0. if e['variant']=='nominal' else max(0.,bn['lower']-ff['upper'])
                    hi=0. if e['variant']=='nominal' else max(0.,bn['upper']-ff['lower'])
                    close(d['lower'],lo);close(d['upper'],hi)
                    close(d['mean_lower'],lo/N);close(d['mean_upper'],hi/N)
                    assert lo<=hi
    summary=read(BASE/'summary/summary.json')
    assert calls==summary['actual_milp_calls'] and Nsum==summary['reference_customer_records']==275
    assert dict(statuses)==summary['raw_milp_status_counts']
    for a in summary['aggregates']:
        rr=[r for r in rows if int(r['q'])==a['q'] and r['variant']==a['variant']]
        c=Counter(r['classification'] for r in rr);assert len(rr)==a['groups']==36
        for col,label in [('full_retention','full_retention'),('retention_loss','cannot_preserve_all'),('retention_unresolved','unresolved')]:assert a[col]==c[label]
        for field in ['certified_rescue','certified_rescue_vs_archived','nominal_unresolved_to_full']:
            assert a[field]==sum(r[field]=='True' for r in rr)
        counts=Counter(r['saving_classification'] for r in rr if r['saving_classification'])
        assert a['paired_full_sets']==sum(counts.values())
        for col,label in [('saving_positive','positive'),('saving_zero','numerical_zero'),('saving_unresolved','unresolved')]:assert a[col]==counts[label]
    contrasts=list(csv.DictReader((BASE/'summary/intervention_contrasts.csv').open()))
    for r in contrasts:
        j,q=int(r['group']),int(r['q']);dd={v:indexed[(j,v,q)] for v in ['nominal','fleet3','quiet3db','combined']}
        full=lambda v:int(dd[v]['retained_lower'])==int(dd[v]['target'])
        lost=lambda v:int(dd[v]['retained_upper'])<int(dd[v]['target'])
        expected=dict(fleet_full_source_excluded=full('fleet3') and lost('quiet3db'),source_full_fleet_excluded=full('quiet3db') and lost('fleet3'),both_single_excluded_combined_full=lost('fleet3') and lost('quiet3db') and full('combined'))
        for k,v in expected.items():assert (r[k]=='True')==v
    result=dict(passed=True,groups=36,settings=288,actual_milp_calls=calls,raw_time_bound_identities_checked=times,
        retention_upper_source_uses_checked=upper_sources,time_lower_source_uses_checked=lower_sources,
        unchanged_registered_files=len(reg['files']),unchanged_raw_evidence_files=108,
        fixed_A_and_catalogue=True,scope='Saved numbers, identities and classifications; not independent re-solving or physical validation')
    (BASE/'summary/numeric_checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()

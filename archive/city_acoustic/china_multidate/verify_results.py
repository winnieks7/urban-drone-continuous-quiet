"""Recompute summaries and numeric bound identities from all saved solve records."""
from pathlib import Path
from collections import Counter
import csv,json,math
BASE=Path(__file__).resolve().parent


def weak(a,b):return a['q']<=b['q'] and a['receivers']<=b['receivers']


def main():
    summary=json.loads((BASE/'summary/summary.json').read_text())
    rows=list(csv.DictReader((BASE/'summary/all_settings.csv').open()))
    assert len(rows)==216
    raw_calls=0;raw_times=0;cancel_groups=[];customer_total=0
    for task in json.loads((BASE/'design.json').read_text())['cases']:
        r=json.loads((BASE/'runs'/f"g{task['index']:02d}"/'result.json').read_text())
        customer_total+=r['target'];raw_calls+=r['actual_milp_calls']
        if not r['reference_capacity_closed'] or not r['target']:continue
        const=r['constants'];M=const['M'];N=r['target'];assert N==const['target'] and M==const['Lmax']+1
        rr=[r['R_time']]+[e['time_raw'] for e in r['settings'] if e['time_raw'] is not None]
        for x in rr:
            assert x['constants']==const and set(x['metrics']['served_ids'])<=set(r['allowed_job_ids'])
            dual=x['dual_bound'];converted=None if dual is None else dual+M*N
            if dual is not None:assert math.isclose(converted,x['converted_lower_unpadded'],abs_tol=1e-9)
            lower=max(0.,const['analytic_minimum']-.0001,-math.inf if converted is None else converted-.0001)
            assert math.isclose(lower,x['time_lower'],abs_tol=1e-9)
            if x['full_commitment_incumbent']:assert x['time_upper']==x['metrics']['latency_seconds']
            else:assert x['time_upper'] is None
            raw_times+=1
        for e in r['settings']:
            x=next(x for x in rows if int(x['group'])==task['index'] and int(x['q'])==e['q'] and int(x['receivers'])==e['receivers'])
            assert int(x['target'])==N and int(x['retained_lower'])==e['retention']['lower'] and int(x['retained_upper'])==e['retention']['upper']
            if e['classification']=='cannot_preserve_all':cancel_groups.append((task['index'],e['q'],e['receivers']))
            if e['time'] is None:continue
            t=e['time'];p=t['cumulative'];d=p['delta']
            for arm in ['R','F']:
                assert set(t['witnesses'][arm]['metrics']['served_ids'])==set(r['allowed_job_ids'])
                assert math.isclose(p[arm]['upper'],t['witnesses'][arm]['metrics']['latency_seconds'],abs_tol=1e-9)
            expected_lower=max(0,p['F']['lower']-p['R']['upper']);expected_upper=p['F']['upper']-p['R']['lower']
            assert math.isclose(expected_lower,d['lower'],abs_tol=1e-9) and math.isclose(expected_upper,d['upper'],abs_tol=1e-9)
            assert math.isclose(float(x['mean_delta_upper_s']),d['upper']/N,abs_tol=1e-9)
            label='positive' if expected_lower>.001 else ('numerical_zero' if expected_upper<=.001 else 'unresolved')
            assert label==d['classification']==x['time_classification']
        for a in r['settings']:
            for b in r['settings']:
                if weak(a,b):
                    assert a['retention']['upper']>=b['retention']['lower']
                    if a['time'] is not None and b['time'] is not None:assert a['time']['cumulative']['F']['lower']<=b['time']['cumulative']['F']['upper']
    assert raw_calls==summary['actual_milp_calls'] and customer_total==summary['reference_customer_records']
    for a in summary['aggregates']:
        ss=[r for r in rows if int(r['q'])==a['q'] and int(r['receivers'])==a['receivers']]
        counts=Counter(r['classification'] for r in ss)
        assert len(ss)==36 and counts['repaired']==a['repaired'] and counts['cannot_preserve_all']==a['retention_loss']
    report=dict(passed=True,settings_checked=216,groups_checked=36,raw_time_bound_identities_checked=raw_times,
        actual_milp_calls=raw_calls,reference_customer_records=customer_total,non_preservable_settings=len(cancel_groups),
        common_customer_identity_checked=True,partially_ordered_requirement_bounds_checked=True,
        scope='Saved numeric identities, classifications and evidence consistency; not independent re-solving or physical validation')
    (BASE/'summary/numeric_checks.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()

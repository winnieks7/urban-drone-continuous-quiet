"""Check the described workflow against implementation and archived result records."""
from pathlib import Path
import hashlib,json,math

BASE=Path(__file__).resolve().parent
CITY=BASE.parent


def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    assert not (BASE/'INVENTORY.json').exists()
    mapping=[
        ('Algorithm 1: configurations and feasible-set order','china_mitigation/evaluate.py','easier','Quiet duration, fleet and source level define the weaker-to-stronger direction.'),
        ('Algorithm 1: acoustic transformation','china_mitigation/evaluate.py','transform','Source terms scale; nominal absolute exposure anchors remain fixed.'),
        ('Algorithm 1: target checks','china_mitigation/evaluate.py','eligible','Every stored schedule is evaluated against target resources, peak, exposure, flight and quiet constraints.'),
        ('Algorithm 1: solve gates and common evidence','china_mitigation/evaluate.py','evaluate','Nominal evidence reused; new capacity/time requests gated; final evidence assembled after calls.'),
        ('Algorithm 1: dual conversion and partial returns','time_cost/time_core.py','solve_arm','Full-A feasibility gates time solving; partial incumbents cannot supply full-A upper bounds.'),
        ('Algorithm 1: quiet-premium intervals','time_cost/time_core.py','delta_interval','Uses interval subtraction with the nonnegative premium implied by nesting.'),
        ('Algorithm 1: reconstruction and archive','china_mitigation/run.py','one_case','Reported schedules are reconstructed and checked; optimizer bounds are not independently re-solved.'),
        ('Algorithm S1: candidate construction','prepare_options.py','main','Finite route/departure candidate preparation.'),
        ('Algorithm S1: matched reference','interaction/interaction_core.py','relax','Strongest individual screen followed by relaxed joint-quiet capacity evaluation.'),
        ('Algorithm S1: frozen customers and catalogue','china_multidate/evaluate.py','evaluate','Requires a closed, nonempty reference; freezes customer IDs and common option indices.'),
        ('Algorithm S2: screening','presolve/algorithm.py','screen','Peak and individual padded-quiet eligibility.'),
        ('Algorithm S2: feasible construction','presolve/algorithm.py','greedy','Four order-priority rules; repeated insertion passes and complete constraint checks.'),
        ('Algorithm S2: cutoff and request budget','presolve/algorithm.py','enhance','Feasible served-count cutoff with preprocessing charged to the wrapper; no MIP warm start.'),
    ]
    lines=['# Pseudocode–implementation correspondence','',
        'The pseudocode describes the existing implementation. This is a deterministic consistency check, not an independent re-solve or new algorithm experiment.','',
        '|Procedure|Implementation|Meaning|','|---|---|---|']
    inputs={}
    for label,name,function,note in mapping:
        p=CITY/name;source=p.read_text().splitlines()
        matches=[i+1 for i,s in enumerate(source) if s.lstrip().startswith('def '+function+'(')]
        # Candidate preparation is a top-level script; link its source start if needed.
        line=matches[0] if matches else 1
        assert matches or name=='prepare_options.py'
        inputs[name]=sha(p)
        lines.append(f'|{label}|[{name}:{function}]({p}:{line})|{note}|')
    (BASE/'qa/ALGORITHM_CODE_MAP.md').write_text('\n'.join(lines)+'\n')
    counts=dict(groups=0,arms=0,protected_settings=0,time_calls=0,dual_conversions=0,full_A_time_witnesses=0,capacity_bound_sources=0,time_bound_sources=0)
    for p in sorted((CITY/'china_mitigation/runs').glob('g[0-9][0-9]/result.json')):
        result=read(p);counts['groups']+=1;inputs[str(p.relative_to(CITY))]=sha(p)
        A=result['allowed_job_ids'];N=len(A);assert N>0
        assert result['variants']==[dict(id='nominal',fleet=2,db=0),dict(id='fleet3',fleet=3,db=0),dict(id='quiet3db',fleet=2,db=-3),dict(id='combined',fleet=3,db=-3)]
        assert result['quiet_seconds']==[360,180]
        arms=result['arms'];lookup={f"{a['variant']}_q{a['q']}":a for a in arms}
        assert len(arms)==12
        assert [(a['variant'],a['q']) for a in arms]==[(v['id'],q) for v in result['variants'] for q in [0,360,180]]
        for a in arms:
            counts['arms']+=1;counts['protected_settings']+=int(a['q']>0)
            if a['variant']=='nominal':assert a['time_raw'] is None and a['capacity'] is None
            if a['time_raw'] is not None:
                assert a['gate_full'];counts['time_calls']+=1
                t=a['time_raw'];constants=t['constants'];D=t['dual_bound']
                converted=-math.inf if D is None else D+constants['M']*N
                expected=max(0,constants['analytic_minimum']-.0001,converted-.0001)
                assert abs(t['time_lower']-expected)<1e-6
                if D is not None:counts['dual_conversions']+=1
                if not t['full_commitment_incumbent']:assert t['time_upper'] is None
            r=a['retention'];assert 0<=r['lower']<=r['upper']<=N
            expected='full_retention' if r['lower']==N else 'cannot_preserve_all' if r['upper']<N else 'unresolved'
            assert r['classification']==expected
            for key in r['upper_sources']:
                s=lookup[key];assert s['q']<=a['q'] and s['fleet']>=a['fleet'] and s['db']<=a['db']
                assert r['upper']==s['capacity_upper'];counts['capacity_bound_sources']+=1
            if r['lower']==N:
                t=a['time_interval'];w=a['time_witness'];counts['full_A_time_witnesses']+=1
                assert sorted(w['metrics']['served_ids'])==sorted(A)
                assert abs(t['upper']-w['time_upper'])<1e-6
                for key in t['lower_sources']:
                    s=lookup[key];assert s['q']<=a['q'] and s['fleet']>=a['fleet'] and s['db']<=a['db']
                    assert t['lower']==s['time_lower'];counts['time_bound_sources']+=1
            else:assert a['time_interval'] is None
    assert counts['groups']==36 and counts['arms']==432 and counts['protected_settings']==288
    for p in (CITY/'china_3d_figures/source_data').glob('*'):
        if p.is_file():inputs[str(p.relative_to(CITY))]=sha(p)
    for name in ['china_mitigation/summary/aggregate.csv','china_mitigation/INVENTORY.json','china_3d_figures/INVENTORY.json',
                 'china_3d_figures/manuscript/FULL_MANUSCRIPT_SHANGHAI_3D.md','china_3d_figures/manuscript/SHANGHAI_SUPPLEMENT_3D.md']:
        inputs[name]=sha(CITY/name)
    (BASE/'INPUT_HASHES.json').write_text(json.dumps(inputs,indent=2)+'\n')
    checks=dict(passed=True,**counts,nominal_arms_not_resolved_again=True,registered_order_matches=True,
                full_A_gate_matches=True,partial_incumbents_excluded_from_time_upper=True,weaker_bound_direction_matches=True,
                algorithm_code_links=len(mapping),new_optimization_calls=0,scope='Archived-record and implementation consistency; no new proof or independent optimizer audit.')
    (BASE/'qa/algorithm_checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps(checks))


if __name__=='__main__':main()

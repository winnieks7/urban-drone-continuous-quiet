"""Summarize archived execution records without rerunning or modifying experiments."""
from pathlib import Path
from collections import Counter
import argparse, csv, hashlib, json, math, statistics

def read(p): return json.loads(p.read_text())
def write_csv(p, rows):
    with p.open('w', newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader(); w.writerows(rows)
def quantile(values, p):
    v=sorted(values); pos=(len(v)-1)*p; lo=math.floor(pos); hi=math.ceil(pos)
    return v[lo]*(hi-pos)+v[hi]*(pos-lo) if hi!=lo else v[lo]
def desc(values):
    return dict(n=len(values),minimum=min(values),median=statistics.median(values),p95=quantile(values,.95),maximum=max(values)) if values else None

def main(city, out):
    out.mkdir(parents=True,exist_ok=True)
    stages=[('Operations: primary','operations_comparison_20261002/runs',1246),
            ('Operations: extended policies','operations_comparison_20261002/baseline_extension',368),
            ('Resources after acceptance','admission_mitigation_20261002/runs',242),
            ('Acoustic perturbations','execution_uncertainty_20261002/runs',209)]
    ledger=[]; groups=[]; summaries=[]; inputs={}
    for label,rel,expected in stages:
        actual=[]; analytic=0
        for p in sorted((city/rel).glob('g*/raw_solves.jsonl')):
            inputs[str(p.relative_to(city))]=hashlib.sha256(p.read_bytes()).hexdigest()
            for i,line in enumerate(p.read_text().splitlines()):
                r=json.loads(line)
                if r.get('analytic',False): analytic+=1; continue
                rec={k:r.get(k) for k in ['status','variables','constraints','nonzeros','build_seconds','seconds','nominal_solver_seconds','gap','q','objective','policy','label','scenario']}
                rec.update(stage=label,group=int(p.parent.name[1:]),source=str(p.relative_to(city)),line=i+1,
                           options=len(r.get('mapping',[])) if 'options' not in r else r['options'])
                assert all(rec[k] is not None for k in ['variables','constraints','build_seconds','seconds'])
                assert rec['seconds']>=rec['build_seconds']>=0
                ledger.append(rec);actual.append(rec)
        assert len(actual)==expected,(label,len(actual),expected)
        counts=Counter(r['status'] for r in actual)
        summary=dict(stage=label,actual_milp_calls=len(actual),analytic_returns=analytic,
                     optimal=counts[0],time_limit=counts[1],infeasible=counts[2])
        for k in ['options','variables','constraints','nonzeros','build_seconds','seconds']:
            summary[k]=desc([float(r[k]) for r in actual])
        # This residual includes solver execution and the adapter's post-solve checks.
        summary['after_build_seconds']=desc([r['seconds']-r['build_seconds'] for r in actual])
        summaries.append(summary)
    for label,rel in [('Original duration study','china_multidate/runs'),('Original resource study','china_mitigation/runs'),
                      ('Operations: primary','operations_comparison_20261002/runs'),('Operations: extended policies','operations_comparison_20261002/baseline_extension'),
                      ('Acoustic perturbations','execution_uncertainty_20261002/runs')]:
        times=[]
        for p in sorted((city/rel).glob('g*/completion.json')):
            r=read(p);assert 'seconds' in r
            times.append(float(r['seconds']))
            inputs[str(p.relative_to(city))]=hashlib.sha256(p.read_bytes()).hexdigest()
        assert len(times)==36
        groups.append(dict(stage=label,**desc(times)))
    runtime={}
    for n in ['china_multidate','china_mitigation','operations_comparison_20261002','admission_mitigation_20261002','execution_uncertainty_20261002']:
        runtime[n]=read(city/n/'registration.json')['runtime']
    result=dict(scope='Recorded non-analytic MILP adapter calls, including unsuccessful and time-limited calls. Group times include the work executed in that stage and its checks, not earlier reused evidence or input construction.',
                stages=summaries,group_wall_seconds=groups,historical_runtime=runtime,
                historical_cpu_model=None,historical_ram_bytes=None,
                unavailable_group_elapsed='Post-acceptance resource completion receipts record checker repair time only; no end-to-end group time is inferred.',
                inputs_sha256=inputs,total_measured_calls=len(ledger))
    write_csv(out/'computational_requests.csv',ledger)
    write_csv(out/'group_wall_times.csv',groups)
    (out/'computational_summary.json').write_text(json.dumps(result,indent=2)+'\n')
    def ints(d):return f"{int(d['minimum'])}--{int(d['maximum'])}"
    def times(d):return f"{d['median']:.3f} / {d['p95']:.3f}"
    lines=[r'\begin{table}[htbp]\centering\scriptsize',r'\setcounter{table}{16}',r'\caption{Recorded model sizes and request times for the operational, post-acceptance resource and perturbation studies.}\label{tab:s17}',
           r'\begin{tabularx}{\linewidth}{p{.21\linewidth}YYYYYY}\toprule',
           r'Study & Calls & Options (range) & Variables (range) & Constraints (range) & Build time (s), median / 95th & Request time (s), median / 95th \\ \midrule']
    for s in summaries:
        lines.append(f"{s['stage']} & {s['actual_milp_calls']} & {ints(s['options'])} & {ints(s['variables'])} & {ints(s['constraints'])} & {times(s['build_seconds'])} & {times(s['seconds'])}"+r' \\')
    lines += [r'\bottomrule\end{tabularx}',r'\par\smallskip{\footnotesize\raggedright Counts include every executed MILP request in these stages. Request time includes matrix construction, the solver call and adapter checks; it excludes prior option preparation and work outside the adapter. The 95th percentile uses linear interpolation. Analytic returns, aliases and reused bounds are not counted as new solver calls.\par}',r'\end{table}',
              r'\begin{table}[htbp]\centering\footnotesize',r'\caption{Recorded group wall times and solver outcomes.}\label{tab:s18}',r'\begin{tabularx}{\linewidth}{p{.35\linewidth}YYYY}\toprule',r'Study & Timed groups & Median (s) & 95th percentile (s) & Maximum (s) \\ \midrule']
    for g in groups:lines.append(f"{g['stage']} & {g['n']} & {g['median']:.2f} & {g['p95']:.2f} & {g['maximum']:.2f}"+r' \\')
    lines += [r'\bottomrule\end{tabularx}',r'\par\smallskip{\footnotesize\raggedright Each group time covers the computations and checks executed for that group in the named stage. Input construction and previously completed stages are outside this timer. Four workers could run concurrently, so sums of group times are not batch elapsed times. Post-acceptance resource receipts record the later checking pass separately and do not supply a comparable group timer.\par}',r'\medskip',r'\begin{tabularx}{\linewidth}{p{.35\linewidth}YYY}\toprule',r'Study & Optimal & Time limit & Infeasible \\ \midrule']
    for s in summaries:lines.append(f"{s['stage']} & {s['optimal']} & {s['time_limit']} & {s['infeasible']}"+r' \\')
    lines += [r'\bottomrule\end{tabularx}',r'\par\smallskip{\footnotesize\raggedright Status counts describe individual solver calls, not final customer-retention classifications. Valid schedules and bounds from compatible settings can resolve a configuration after an individual call reaches its limit.\par}',r'\end{table}']
    (out/'computational_tables.tex').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'stages':summaries,'group_wall_seconds':groups,'total_calls':len(ledger)},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--city',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();main(a.city.resolve(),a.out.resolve())

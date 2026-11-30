"""Portable entry points; all generated files go to a new output directory."""
from pathlib import Path
import argparse, csv, hashlib, importlib.util, json, os, platform, shutil, subprocess, sys, tempfile, time
sys.dont_write_bytecode = True
for _key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[_key] = '1'

ROOT = Path(__file__).resolve().parent
CITY = ROOT/'archive/city_acoustic'
OPS = 'operations_comparison_20261002'
EV = 'evidence_integration_20261002'
ADM = 'admission_mitigation_20261002'
UNC = 'execution_uncertainty_20261002'
FIGURES = [
    ('01', 'china_districts_20261001', 'study_area'),
    ('02', 'china_presentation_20261001', 'scene_3d'),
    ('03', OPS, 'temporal_reorganization'), ('04', OPS, 'policy_retention'),
    ('05', EV, 'mitigation_retention'),
    ('06', 'china_presentation_20261001', 'spacetime_comparison'),
    ('07', ADM, 'paired_resource_cases'), ('08', UNC, 'execution_recourse')]

def save(p, value):
    p.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def verify():
    manifest = json.loads((ROOT/'MANIFEST.json').read_text())
    failures = [name for name, h in manifest.items()
                if not (ROOT/name).is_file() or digest(ROOT/name) != h]
    if failures: raise RuntimeError('Archive checksum failures: '+repr(failures))
    print(f'Verified {len(manifest)} archived files.', flush=True)
    return len(manifest)

def run(code_or_script, cwd, log, code=False):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', MPLBACKEND='Agg')
    for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
        env[key] = '1'
    cmd = [sys.executable, '-c', code_or_script] if code else [sys.executable, str(code_or_script)]
    with log.open('w') as f:
        subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, check=True)

def compare_csv(actual, expected):
    with actual.open() as f: a = list(csv.DictReader(f))
    with expected.open() as f: b = list(csv.DictReader(f))
    if a != b: raise AssertionError(f'Rebuilt values differ: {actual.name}')
    return len(a)

def tables(out):
    """Reaggregate all main study CSVs; no optimization is invoked."""
    report = []
    with tempfile.TemporaryDirectory(prefix='quiet-tables-') as tmp:
        arch = Path(tmp)/'archive'; shutil.copytree(ROOT/'archive', arch)
        city = arch/'city_acoustic'
        for stage in [OPS, EV, ADM, UNC]:
            print('Reaggregating '+stage, flush=True)
            folder = city/stage
            if stage == EV:
                code = "import integrate as m; m.summarize([m.read(p) for p in sorted((m.BASE/'groups').glob('g*/result.json'))])"
                run(code, folder, out/(stage+'.log'), code=True)
            else:
                run(folder/'collect.py', folder, out/(stage+'.log'))
            rebuilt = out/stage; rebuilt.mkdir()
            for p in sorted((folder/'summary').glob('*.csv')):
                # Select files actually emitted by collect/summarize, excluding archived auxiliary outputs.
                names = {
                    OPS: ['all_settings','natural_quiet','policy_comparisons','quiet_premiums','catalogue_effects','new_acceptance','bound_transfers','exposure_tradeoffs','exposure_witness_pairs','aggregate'],
                    EV: ['all_settings','aggregate','evidence_changes','intervention_contrasts'],
                    ADM: ['all_settings','aggregate','nominal_evidence_changes','singleton_mechanisms','intervention_contrasts'],
                    UNC: ['all_settings','fixed_execution','aggregate','nominal_evidence']}[stage]
                if p.stem not in names: continue
                count = compare_csv(p, CITY/stage/'summary'/p.name)
                shutil.copy2(p, rebuilt/p.name)
                report.append(dict(stage=stage, file=p.name, rows=count, archived_values_match=True))
            shutil.copy2(folder/'summary/summary.json', rebuilt/'summary.json')
            # Later stages validate frozen upstream hashes. Restore the original stage records.
            shutil.rmtree(folder); shutil.copytree(CITY/stage, folder)
    with (out/'computational_summary.log').open('w') as log:
        subprocess.run([sys.executable, str(ROOT/'summarize_computation.py'), '--city',str(CITY), '--out',str(out/'computation')], stdout=log, stderr=subprocess.STDOUT, check=True)
    for name in ['computational_requests.csv','group_wall_times.csv']:
        compare_csv(out/'computation'/name, ROOT/'computation'/name)
    save(out/'verification.json', dict(passed=True, new_optimization_calls=0, rebuilt=report))
    print(f'Rebuilt and matched {len(report)} CSV tables and both runtime datasets.', flush=True)

def figures(out):
    env=dict(os.environ, QUIET_FIGURE_OUTPUT=str(out), MPLBACKEND='Agg', PYTHONDONTWRITEBYTECODE='1')
    with (out/'render.log').open('w') as log:
        subprocess.run([sys.executable,str(ROOT/'figure_scripts/redraw_figures.py'), *[str(i) for i in range(1,9)], 'B1'], env=env,
                       stdout=log,stderr=subprocess.STDOUT,check=True)
    ids=[str(i) for i in range(1,9)]+['B1']
    for num in ids:
        assert (out/f'Figure_{num}.pdf').read_bytes().startswith(b'%PDF')
    save(out/'verification.json',dict(passed=True,figures=ids,new_optimization_calls=0))
    print('Rebuilt Figures 1–8 and B1.',flush=True)


def smoke(out, group, q, seconds):
    """Fresh solve on the archived original-customer design, independently reconstructed."""
    import numpy as np
    import scipy
    sys.path.insert(0,str(CITY/OPS))
    import solver as s
    from check_city import reconstruct, check
    read=lambda p:json.loads(p.read_text())
    old=read(CITY/'china_multidate/runs'/f'g{group:02d}'/'result.json')
    master=read(CITY/'china_multidate/inputs'/old['environment']/'options.json')
    city=read(CITY/'china_multidate/inputs'/old['environment']/'city.json')
    master['cfg'].update(quiet_receiver_ids=list(range(32)),periodic=False,solver_threads=1,solver_presolve=True)
    inst=next(i for i in master['instances'] if i['seed']==old['seed'])
    started=time.perf_counter()
    data=s.core.prepare(master,inst); outer=old['pool_original_indices']; A=old['allowed_job_ids']
    pool=s.subset(data,outer,inst,master['cfg']['fleet'])
    pool,keep,screen=s.screening.screen(master,inst,pool,q); mapping=[outer[k] for k in keep]
    raw=s.solve(master,inst,pool,A,'joint',q,'time',seconds=seconds)
    save(out/'raw_solve.json',raw)
    if raw['chosen'] is None:
        raise RuntimeError('No feasible witness returned within this budget; see raw_solve.json. This is not evidence of infeasibility unless solver status is 2.')
    chosen=[mapping[k] for k in raw['chosen']]
    assert s.policy_valid(master,inst,data,chosen,A,'joint',q)
    met=s.core.metrics(master,inst,data,chosen)
    result=dict(instance=inst['id'],method='joint',quiet_seconds=q,status=raw['status'],
                objective_kind='fixed_customer_completion_time',schedule=[data['opts'][k] for k in chosen],metrics=met)
    cache={(dest,i):reconstruct(master,city,r) for dest,rs in master['routes'].items() for i,r in enumerate(rs)}
    checked=check(master,city,result,cache)
    save(out/'schedule.json',result);save(out/'geometry_check.json',checked)
    report=dict(passed=True,kind='new verification run; not a manuscript result',group=group,q=q,
                served=len(chosen),required=len(A),raw_status=raw['status'],
                lower=raw['lower'],upper=raw['upper'],wall_seconds=time.perf_counter()-started,
                runtime=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),machine=platform.machine()))
    save(out/'verification.json',report);print(json.dumps(report,indent=2))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['verify','tables','figures','smoke'])
    parser.add_argument('--out',type=Path)
    parser.add_argument('--group',type=int,choices=range(36),default=0)
    parser.add_argument('--quiet',type=int,choices=[0,60,180,360],default=180)
    parser.add_argument('--seconds',type=float,default=30.)
    a=parser.parse_args(); verify()
    if a.command=='verify': return
    if a.out is None: parser.error('--out must name a new output directory')
    out=a.out.resolve()
    if out==ROOT or ROOT in out.parents: parser.error('--out must be outside the read-only package')
    out.mkdir(parents=True,exist_ok=False)
    if a.command=='tables':tables(out)
    elif a.command=='figures':figures(out)
    else:smoke(out,a.group,a.quiet,a.seconds)

if __name__=='__main__': main()

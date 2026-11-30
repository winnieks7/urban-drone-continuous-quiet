"""Portable entry point for Supplement S7; install as run_validation.py at package root."""
from pathlib import Path
import argparse,json,os,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parent
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['tables','acoustics','parameters']);p.add_argument('--out',required=True);a=p.parse_args()
 src=ROOT/'archive/city_acoustic/validation_20261113';out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False)
 city=out/'city_acoustic';city.mkdir();dst=city/'validation_20261113';dst.mkdir()
 for q in (ROOT/'archive/city_acoustic').iterdir():
  if q.name!='validation_20261113':(city/q.name).symlink_to(q,target_is_directory=q.is_dir())
 (out/'data_audit').symlink_to(ROOT/'archive/data_audit',target_is_directory=True)
 for name in ['parameter_study.py','collect.py','acoustic_check.py']:
  shutil.copy2(src/name,dst/name)
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
 def run(script,*args):
  with (out/(script+'.log')).open('a') as log:subprocess.run([sys.executable,str(dst/script),*args],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
 if a.mode=='tables':
  shutil.copytree(src/'runs',dst/'runs');run('collect.py')
  names=['parameter_all_settings.csv','parameter_aggregate.csv','parameter_resource_cases.csv','parameter_summary.json']
  for name in names:assert (dst/name).read_bytes()==(src/name).read_bytes(),name
 elif a.mode=='acoustics':
  shutil.copytree(src/'audio',dst/'audio');run('acoustic_check.py')
  # Parsed numerical comparisons tolerate only platform-level floating-point changes.
  import csv,numpy as np
  for name in ['acoustic_metrics.csv','acoustic_curves.csv']:
   actual=list(csv.DictReader((dst/name).open()));expected=list(csv.DictReader((src/name).open()));assert len(actual)==len(expected)
   assert actual[0].keys()==expected[0].keys()
   for x,y in zip(actual,expected):
    for k in x:assert np.isclose(float(x[k]),float(y[k]),rtol=1e-10,atol=1e-10),(name,k,x[k],y[k])
 else:
  run('parameter_study.py','sanity');run('parameter_study.py','run');run('collect.py')
 (out/'verification.json').write_text(json.dumps(dict(mode=a.mode,passed=True,python=sys.version,output=str(dst),fresh_optimization=a.mode=='parameters'),indent=2)+'\n')
 print('Completed',a.mode,'at',dst,flush=True)
if __name__=='__main__':main()

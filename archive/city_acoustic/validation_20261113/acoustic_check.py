"""Fixed-model check on two additional, version-pinned flyover events."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
import hashlib,importlib.util,json,sys,csv
import numpy as np
BASE=Path(__file__).resolve().parent;CITY=BASE.parent
sys.path.insert(0,str(CITY))
import validate_source as source
AUDIO=BASE/'audio';AUDIO.mkdir(exist_ok=True)
metadata=json.loads((CITY.parent/'data_audit/salford_audio/article_v3.json').read_text())
fit_path=CITY/'runs/source_validation_v1/source_validation.json';fit=json.loads(fit_path.read_text())
K,beta=fit['selected']['K'],fit['selected']['beta']
files=[f for f in metadata['files'] if f['name'] in [f'Ed_M3_10_F15_N_E_dw_ev{e}_M{m}.wav' for e in [4,5] for m in range(1,10)]]
assert len(files)==18
plan=dict(events=[4,5],microphones=list(range(1,10)),thresholds=[45,50,55],K=K,beta=beta,fit_sha256=hashlib.sha256(fit_path.read_bytes()).hexdigest(),doi=metadata['doi'],license=metadata['license'],files=files,alignment='Each event uses its central M5 peak; no K/beta refitting')
planfile=BASE/'acoustic_plan.json'
if planfile.exists():assert json.loads(planfile.read_text())==plan
else:planfile.write_text(json.dumps(plan,indent=2)+'\n')
def fetch(f):
 p=AUDIO/f['name']
 if not p.exists():
  with urlopen(Request(f['download_url'],headers={'User-Agent':'UrbanQuietResearch/0.2'}),timeout=50) as r:blob=r.read(5_000_001)
  assert len(blob)==f['size'] and hashlib.md5(blob).hexdigest()==f['computed_md5'];p.write_bytes(blob)
 assert hashlib.md5(p.read_bytes()).hexdigest()==f['computed_md5']
 return dict(name=f['name'],url=f['download_url'],sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
with ThreadPoolExecutor(max_workers=4) as pool:records=list(pool.map(fetch,files))
(BASE/'acoustic_sources.json').write_text(json.dumps(records,indent=2)+'\n')
source.AUDIO=AUDIO
rows=[];curves=[]
for event in [4,5]:
 data=[source.load(f'Ed_M3_10_F15_N_E_dw_ev{event}_M{m}.wav') for m in range(1,10)]
 t0=data[4]['peak_time']
 for mic,d in enumerate(data,1):
  lateral=float(10*np.tan(np.deg2rad((mic-5)*15)))
  pred=source.model(d['time'],K,beta,t0,lateral)
  row=dict(event=event,microphone=mic,lateral_m=lateral,observed_sel_db=float(source.db(d['energy'].sum()*.1)),predicted_sel_db=float(source.db(pred.sum()*.1)),observed_peak_db=float(source.db(d['energy'].max())),predicted_peak_db=float(source.db(pred.max())),background_db=float(source.db(d['background'])))
  row['sel_error_db']=row['predicted_sel_db']-row['observed_sel_db'];row['peak_error_db']=row['predicted_peak_db']-row['observed_peak_db']
  for threshold in [45,50,55]:
   cut=source.PREF**2*10**(threshold/10)
   row[f'observed_above_{threshold}_s']=float((d['energy']>cut).sum()*.1)
   row[f'predicted_above_{threshold}_s']=float((pred>cut).sum()*.1)
   row[f'duration_error_{threshold}_s']=row[f'predicted_above_{threshold}_s']-row[f'observed_above_{threshold}_s']
  rows.append(row)
  curves.extend(dict(event=event,microphone=mic,time_s=float(t),observed_pa2=float(obs),predicted_pa2=float(pr)) for t,obs,pr in zip(d['time'],d['energy'],pred))
for name,rr in [('acoustic_metrics.csv',rows),('acoustic_curves.csv',curves)]:
 with (BASE/name).open('w') as f:w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
summary=[]
for event in [4,5]:
 rr=[r for r in rows if r['event']==event];row={'event':event,'channels':len(rr)}
 for key in ['sel_error_db','peak_error_db']+[f'duration_error_{t}_s' for t in [45,50,55]]:
  a=np.abs([r[key] for r in rr]);row['median_abs_'+key]=float(np.median(a));row['max_abs_'+key]=float(max(a))
 summary.append(row)
(BASE/'acoustic_summary.json').write_text(json.dumps(dict(event_summaries=summary,independent_events=2,correlated_channels_per_event=9,refitted=False,height_m=10,speed_mps=15,K=K,beta=beta),indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)

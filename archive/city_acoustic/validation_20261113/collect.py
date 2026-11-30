"""Reconstruct complete finite sensitivity tables from retained group records."""
from pathlib import Path
from collections import Counter
import csv,json
BASE=Path(__file__).resolve().parent
def write(name,rows):
 with (BASE/name).open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
 results=[json.loads(p.read_text()) for p in sorted((BASE/'runs').glob('g*/result.json'))]
 assert len(results)==36 and sum(r['target'] for r in results)==315
 rows=[]
 for r in results:
  for e in r['arms']:
   if e['classification']=='full':assert e['geometry_check']['passed'] and len(e['witness']['chosen'])==r['target']
   rows.append(dict(group=r['task']['index'],customers=r['target'],**{k:e[k] for k in ['parameter','theta','rho','variant','fleet','db','q','classification','effective_options']},blocked_customers=len(e['blocked_jobs']),witness_source=e['witness']['source'] if e['witness'] else '',exclusion_source=e['source'] or ''))
 assert len(rows)==390
 aggregate=[]
 for label in ['nominal','threshold42','threshold48','budget110','budget120']:
  for q in [180,360]:
   a=[r for r in rows if r['variant']=='nominal' and r['parameter']==label and r['q']==q];assert len(a)==36
   c=Counter(r['classification'] for r in a)
   aggregate.append(dict(parameter=label,theta=a[0]['theta'],rho=a[0]['rho'],q=q,full=c['full'],excluded=c['excluded'],unresolved=c['unresolved'],singleton_blocked_customers=sum(r['blocked_customers'] for r in a)))
 write('parameter_all_settings.csv',rows);write('parameter_aggregate.csv',aggregate)
 write('parameter_resource_cases.csv',[r for r in rows if r['group'] in [0,1] and r['q']==360])
 summary=dict(groups=36,settings=len(rows),customer_records=315,checked_full_schedules=sum(r['classification']=='full' for r in rows),milp_calls=sum(r['milp_calls'] for r in results),aggregate=aggregate)
 (BASE/'parameter_summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()

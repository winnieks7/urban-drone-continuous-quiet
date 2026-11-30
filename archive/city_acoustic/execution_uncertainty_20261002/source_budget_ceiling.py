"""Analytic interpretation of the predeclared minimum-exposure exclusion."""
from pathlib import Path
import csv,json,math
BASE=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def main():
    assert read(BASE/'completion.json')['all_checks_passed']
    rows=[]
    for task in read(BASE/'design.json')['cases']:
        g=task['index'];r=read(BASE/'runs'/f'g{g:02d}'/'result.json')
        m=read(BASE/'inputs'/task['environment']/'field0.json')
        inst=next(i for i in m['instances'] if i['seed']==task['seed']);cfg=m['cfg']
        emin=anchor=0.
        for j in r['A']:
            job=inst['jobs'][j];routes=m['routes'][str(job['destination_node'])]
            possible=[a for a in routes if job['release']<=math.floor(min(job['due']-a['arrival'],cfg['horizon']-a['end']))]
            assert possible
            emin+=min(a['exposure_upper'] for a in possible);anchor+=routes[0]['exposure_anchor']
        budget=cfg['exposure_factor']*anchor;ceiling=10*math.log10(budget/emin)
        rows.append(dict(group=g,environment=task['environment'],target=len(r['A']),absolute_exposure_budget=budget,
            sum_individual_minimum_exposure=emin,source_shift_ceiling_db=ceiling,
            interpretation='Necessary upper limit only; ignores quiet and joint resource restrictions'))
    with (BASE/'summary/source_budget_ceiling.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print('36 analytic source-shift ceilings saved')
if __name__=='__main__':main()

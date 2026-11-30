"""Fill free worker slots as primary groups finish; total concurrency stays <= 4."""
from concurrent.futures import ProcessPoolExecutor
import json, os, time
from pathlib import Path
import extend_baselines as ext


def main():
    for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):assert os.environ.get(name)=='1'
    reg=json.loads((ext.OUT/'registration.json').read_text())
    for p,h in reg['files'].items():assert ext.digest(ext.BASE/p)==h
    assert json.loads((ext.OUT/'sanity_results.json').read_text())['passed']
    cases=json.loads((ext.BASE/'design.json').read_text())['cases'];pending=cases[:];running={};done=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        while pending or running:
            assert not list((ext.BASE/'runs').glob('g*/failure.txt'))
            primary_done={json.loads(p.read_text())['index'] for p in (ext.BASE/'runs').glob('g*/completion.json')}
            primary_remaining=36-len(primary_done)
            # Count all unfinished primary groups as potentially active, so the bound is conservative.
            available=max(0,4-primary_remaining)
            for f in list(running):
                if f.done():
                    result=f.result();done.append(result);del running[f];print(json.dumps(result),flush=True)
            while pending and len(running)<available:
                ready=next((t for t in pending if t['index'] in primary_done),None)
                if ready is None:break
                pending.remove(ready);running[pool.submit(ext.one,ready)]=ready
            if pending or running:time.sleep(2)
    assert len(done)==36
    ext.save(ext.OUT/'completion.json',dict(groups=36,arms=288,new_witnesses=sum(r['new_witnesses'] for r in done),
        actual_milp_calls=sum(r['actual_milp_calls'] for r in done),all_checks_passed=True,
        execution='Free-slot queue; at most four primary plus extension workers combined'))


if __name__=='__main__':main()

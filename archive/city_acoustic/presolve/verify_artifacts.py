"""Verify frozen inputs, executed sources and complete result provenance."""
from pathlib import Path
import hashlib
import json

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent.parent


def main():
    checks = []

    def record(label, passed):
        checks.append(dict(check=label, passed=bool(passed)))

    snapshot = BASE / 'runs/source_snapshot'
    for name in ['solve_city.py', 'check_city.py', 'coverage_run.py', 'algorithm.py', 'run.py', 'sanity.py', 'collect.py']:
        current = BASE.parent / name if name in ['solve_city.py', 'check_city.py'] else BASE / name
        if name == 'coverage_run.py':
            current = BASE.parent / 'coverage/run.py'
        record(f'Frozen source {name}', (snapshot / name).read_bytes() == current.read_bytes())
    old_inventory = BASE.parent / 'coverage/ARTIFACT_INVENTORY_20260927_052348.json'
    old = json.loads(old_inventory.read_text())
    checked_inputs = 0
    for entry in old['artifacts']:
        name = entry['path']
        if name.startswith('city_acoustic/coverage/inputs/') or name in [
            'city_acoustic/coverage/runs/raw_results.jsonl',
            'city_acoustic/coverage/summary/results.jsonl',
        ]:
            record(f'Historical evidence unchanged {name}', hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == entry['sha256'])
            checked_inputs += name.startswith('city_acoustic/coverage/inputs/')
    record('Historical input evidence was found', checked_inputs > 0)
    raw = [json.loads(line) for line in (BASE / 'runs/raw_results.jsonl').read_text().splitlines()]
    keys = [(r['environment'], r['seed'], r['regime'], r['condition'], r['algorithm']) for r in raw]
    record('540 unique new method calls', len(raw) == len(set(keys)) == 540)
    protocol = (ROOT / 'refine-logs/CITY_SOUND_PRESOLVE_PLAN.md').read_bytes()
    cases = list((BASE / 'runs').glob('*/s*/completion.json'))
    record('30 complete cases', len(cases) == 30)
    total_checks = 0
    for case in cases:
        done = json.loads(case.read_text())
        check_file = json.loads((case.parent / 'independent_checks.json').read_text())
        record(f'Complete checked case {case.parent.relative_to(BASE)}', done['records'] == 18 and done['all_checks_passed'] and done['checks'] == check_file['records'])
        total_checks += check_file['records']
        record(f'Unchanged case protocol {case.parent.relative_to(BASE)}', (case.parent / 'protocol.md').read_bytes() == protocol)
    pooled = [json.loads(line) for line in (BASE / 'summary/pooled_results.jsonl').read_text().splitlines()]
    pooled_checks = json.loads((BASE / 'summary/pooled_independent_checks.json').read_text())
    record('270 checked pooled plans', len(pooled) == pooled_checks['records'] == 270)
    record('Every pooled interval consistent', all(r['metrics']['served'] <= r['capacity_upper'] and r['capacity_certified'] == (r['metrics']['served'] == r['capacity_upper']) for r in pooled))
    result = dict(all_passed=all(c['passed'] for c in checks), raw_method_calls=540,
                  new_plan_checks=total_checks, pooled_plan_checks=270,
                  frozen_input_files=checked_inputs, checks=checks,
                  scope='Existing project inventory and pre-first-real source snapshot. Later report, plot and analysis scripts are recorded separately in the final inventory.')
    (BASE / 'source_consistency.json').write_text(json.dumps(result, indent=2) + '\n')
    assert result['all_passed'], [c for c in checks if not c['passed']]
    print(json.dumps({k: v for k, v in result.items() if k != 'checks'}))


if __name__ == '__main__':
    main()

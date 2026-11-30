"""Descriptive breakdowns of every paired outcome; no new solves or p-values."""
from pathlib import Path
from collections import defaultdict
import csv
import json
import numpy as np

BASE = Path(__file__).resolve().parent


def main():
    out = BASE / 'summary'
    rows = [json.loads(line) for line in (BASE / 'runs/raw_results.jsonl').read_text().splitlines()]
    index = {(r['environment'], r['seed'], r['regime'], r['condition'], r['algorithm']): r for r in rows}
    assert len(index) == 540
    grouped = defaultdict(list)
    for key in sorted({k[:-1] for k in index}):
        a, b = (index[(*key, method)] for method in ['plain', 'reduced_bound'])
        pair = (a, b)
        for dimension, label in [('environment', key[0]), ('seed', key[1]), ('regime', key[2]), ('condition', key[3])]:
            grouped[(dimension, str(label))].append(pair)
    breakdown = []
    for (dimension, label), pairs in grouped.items():
        ga = [a['capacity_upper'] - a['metrics']['served'] for a, b in pairs]
        gb = [b['capacity_upper'] - b['metrics']['served'] for a, b in pairs]
        lower_changes = [b['metrics']['served'] - a['metrics']['served'] for a, b in pairs]
        retained = [b['preprocess']['retained_options'] / b['preprocess']['original_options'] for a, b in pairs]
        breakdown.append(dict(
            dimension=dimension, label=label, paired_problems=len(pairs),
            plain_certified=sum(a['capacity_certified'] for a, b in pairs),
            enhanced_certified=sum(b['capacity_certified'] for a, b in pairs),
            plain_gap_sum=sum(ga), enhanced_gap_sum=sum(gb),
            lower_better=sum(x > 0 for x in lower_changes),
            lower_equal=sum(x == 0 for x in lower_changes),
            lower_worse=sum(x < 0 for x in lower_changes),
            gap_smaller=sum(y < x for x, y in zip(ga, gb)),
            gap_equal=sum(y == x for x, y in zip(ga, gb)),
            gap_larger=sum(y > x for x, y in zip(ga, gb)),
            plain_pipeline_seconds=sum(a['pipeline_seconds'] for a, b in pairs),
            enhanced_pipeline_seconds=sum(b['pipeline_seconds'] for a, b in pairs),
            median_retained_fraction=float(np.median(retained)),
        ))
    with (out / 'paired_breakdowns.csv').open('w') as f:
        writer = csv.DictWriter(f, fieldnames=breakdown[0])
        writer.writeheader()
        writer.writerows(breakdown)
    ceilings = []
    for r in rows:
        if r['algorithm'] != 'reduced_bound':
            continue
        d = r['preprocess']
        ceilings.append(dict(environment=r['environment'], seed=r['seed'], regime=r['regime'],
                             condition=r['condition'], offered=12, active_jobs=d['active_jobs'],
                             served=r['metrics']['served'], capacity_upper=r['capacity_upper'],
                             ceiling_attained=d['active_jobs'] == r['metrics']['served'],
                             peak_failures=d['peak_failures'], quiet_failures=d['quiet_failures']))
    with (out / 'screening_ceiling.csv').open('w') as f:
        writer = csv.DictWriter(f, fieldnames=ceilings[0])
        writer.writeheader()
        writer.writerows(ceilings)
    with (out / 'paired_comparison.csv').open() as f:
        paired = list(csv.DictReader(f))
    worse = [r for r in paired if int(r['lower_change']) < 0 or int(r['gap_change']) > 0]
    result = dict(
        scope='Descriptive summaries of the same 270 pairs. Six previously seen demand seeds; no independence or inferential claim.',
        breakdowns=breakdown,
        all_worsened_pairs=worse,
        heuristic_fallback_calls=sum(r.get('solution_source') == 'verified_greedy_bound' for r in rows),
    )
    # Component attribution is intentionally left for a separate registered ablation.
    (out / 'diagnostics.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(breakdown_rows=len(breakdown), worsened_pairs=len(worse))))


if __name__ == '__main__':
    main()

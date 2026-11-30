"""Join archived intervention schedules with all ten 600 s nominal searches.

No optimization is run and no archived result is overwritten.
"""
from pathlib import Path
import csv
import hashlib
import json

import argparse
ROOT = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument('--out', required=True, type=Path)
args = p.parse_args()
R = args.out.resolve()
R.mkdir(parents=True, exist_ok=False)
CITY = ROOT / 'archive/city_acoustic'
DATA = ROOT / 'source_data'


def read_csv(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_json(path):
    return json.loads(path.read_text())


source = DATA / 'evidence_integration_20261002__summary__all_settings.csv'
extension_path = DATA / 'revision_20261115__extended_budget.csv'
rows = read_csv(source)
extension = {int(row['group']): row for row in read_csv(extension_path)}
settings = {(int(row['group']), int(row['q']), row['variant']): row
            for row in rows if row['receivers'] == '32' and row['q'] in {'180', '360'}}
assert len(settings) == 36 * 2 * 4
assert set(extension) == {g for g in range(36)
                          if settings[g, 360, 'nominal']['classification'] == 'unresolved'}

identity_checks = []
for group, ext in extension.items():
    old = read_json(CITY / f'china_multidate/runs/g{group:02d}/result.json')
    integrated = read_json(CITY / f'evidence_integration_20261002/groups/g{group:02d}/result.json')
    raw = read_json(ROOT / f'budget_extension/g{group:02d}.json')
    assert old['allowed_job_ids'] == integrated['allowed_job_ids']
    assert old['pool_original_indices'] == integrated['pool_original_indices']
    assert raw['required'] == int(ext['required']) == len(old['allowed_job_ids'])
    assert raw['classification'] == ext['classification']
    assert raw['raw']['status'] == int(ext['status'])
    assert raw['raw']['nominal_solver_seconds'] == 600
    assert raw['raw']['objective'] == 'time'
    assert raw['raw']['chosen'] is None
    if ext['classification'] == 'excluded':
        assert raw['raw']['status'] == 2 and 'Infeasible' in raw['raw']['message']
    else:
        assert raw['raw']['status'] == 1
    checked = []
    for path, expected in integrated['input_hashes'].items():
        if '/china_multidate/inputs/' in path or '/china_multidate/runs/' in path:
            assert hashlib.sha256((CITY / path.split('/city_acoustic/', 1)[1]).read_bytes()).hexdigest() == expected
            checked.append(path)
    assert len(checked) == 3
    identity_checks.append({'group': group, 'accepted_customers': old['allowed_job_ids'],
                            'catalogue_size': len(old['pool_original_indices']),
                            'original_input_hashes_match': True})

class_name = {'cannot_preserve_all': 'excluded', 'full_retention': 'full_retention',
              'unresolved': 'unresolved'}
joined = []
summaries = []
for q in (180, 360):
    for variant in ('nominal', 'fleet3', 'quiet3db', 'combined'):
        subset = []
        for group in range(36):
            arm = settings[group, q, variant]
            nominal = settings[group, q, 'nominal']
            before = class_name[nominal['classification']]
            after = extension[group]['classification'] if q == 360 and group in extension else before
            full = arm['classification'] == 'full_retention'
            old_restoration = before == 'excluded' and full
            new_restoration = after == 'excluded' and full
            assert old_restoration == (arm['certified_rescue'] == 'True')
            result = dict(group=group, q=q, variant=variant, target=int(arm['target']),
                          intervention_initial_status=class_name[arm['classification']],
                          nominal_initial_status=before, nominal_extended_status=after,
                          proved_restoration_initial=old_restoration,
                          proved_restoration_extended=new_restoration,
                          nominal_still_unresolved_intervention_full=after == 'unresolved' and full)
            subset.append(result)
        joined.extend(subset)
        old_groups = [row['group'] for row in subset if row['proved_restoration_initial']]
        final_groups = [row['group'] for row in subset if row['proved_restoration_extended']]
        unresolved = [row['group'] for row in subset if row['nominal_still_unresolved_intervention_full']]
        summaries.append(dict(q=q, variant=variant,
                              original_full=sum(row['intervention_initial_status'] == 'full_retention' for row in subset),
                              proved_restorations_initial=len(old_groups),
                              proved_restorations_extended=len(final_groups),
                              restoration_groups=';'.join(map(str, final_groups)),
                              newly_proved_groups=';'.join(str(g) for g in final_groups if g not in old_groups),
                              nominal_still_unresolved_full_groups=';'.join(map(str, unresolved))))
        print(q, variant, 'restorations', len(old_groups), '->', len(final_groups),
              'groups', final_groups, 'nominal still unresolved', unresolved)

assert [(s['proved_restorations_initial'], s['proved_restorations_extended']) for s in summaries] == [
    (0, 0), (1, 1), (0, 0), (1, 1), (0, 0), (1, 2), (0, 3), (2, 5)]
write_csv(R / 'revision_round2_20261115__restoration_groups.csv', joined)
write_csv(R / 'revision_round2_20261115__restoration_summary.csv', summaries)
(R / 'restoration_checks.json').write_text(json.dumps({
    'new_solver_calls': 0, 'all_ten_previous_unresolved_groups_included': True,
    'method': 'Group-wise match of nominal infeasibility and archived full-customer intervention schedules.',
    'customer_catalogue_and_input_checks': identity_checks,
    'source_hashes': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (source, extension_path)},
    'summary': summaries}, ensure_ascii=False, indent=2) + '\n')

for filename in ['revision_round2_20261115__restoration_groups.csv','revision_round2_20261115__restoration_summary.csv']:
    assert read_csv(R/filename)==read_csv(DATA/filename), filename
print('Restoration tables match the manuscript data.')

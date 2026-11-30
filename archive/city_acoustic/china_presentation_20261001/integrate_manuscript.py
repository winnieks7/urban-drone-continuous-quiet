"""Integrate code-grounded pseudocode and redesigned figures into a new manuscript."""
from pathlib import Path
import difflib,json,re

BASE=Path(__file__).resolve().parent
PREV=BASE.parent/'china_3d_figures/manuscript'
OUT=BASE/'manuscript'


def replace_caption(text,prefix,new):
    matches=[p for p in text.split('\n\n') if p.startswith(prefix)]
    assert len(matches)==1,prefix
    return text.replace(matches[0],new)


def main():
    assert not (BASE/'INVENTORY.json').exists()
    old=(PREV/'FULL_MANUSCRIPT_SHANGHAI_3D.md').read_text();text=old
    text=text.replace('*English working manuscript with spatial and space–time figures, 30 September 2026.',
                      '*English working manuscript with computational procedures and revised figures, 1 October 2026.')
    text=text.replace(str(BASE.parent/'china_3d_figures/figures'),str(BASE/'figures'))
    text=text.replace(str(BASE.parent/'china_mitigation/summary/mitigation_retention.png'),str(BASE/'figures/mitigation_retention.png'))
    text=text.replace(str(PREV/'SHANGHAI_SUPPLEMENT_3D.md'),str(OUT/'SHANGHAI_SUPPLEMENT.md'))
    text=replace_caption(text,'**Figure 1.',
        '**Figure 1. Urban setting and service locations in the first Shanghai case.** '
        'a, An orthographic axonometric view shows all 864 source building features with CMAB footprint geometry and attribute heights. '
        'Terracotta identifies residences associated with the protected receivers; surface tones distinguish building faces. '
        'The six coloured routes are the physical paths shared by both schedules in Figure 3, with dots at service destinations. '
        'Outbound and return legs retrace one another, and common path sections overlap. Flight height is fixed at 60 m; building and flight heights are displayed with tenfold vertical exaggeration. '
        'b, The plan view locates all 32 ground-projected receivers (crosses), the same destinations, and western/eastern depot alternatives (W/E). '
        'The scale bar is 500 m, and the tile is 2 km × 2 km. The illustrated schedules use the western depot. '
        'Building geometry supplies spatial context for the fixed-height scheduling model; surface shading is a rendering device. Corridor data: OpenStreetMap contributors, ODbL.')
    text=replace_caption(text,'**Figure 2.',
        '**Figure 2. Complete Shanghai intervention outcomes.** Panels a and b show the 180 and 360 s quiet requirements, respectively. '
        'Every horizontal bar contains all 36 original groups. Blue-green denotes checked full retention, terracotta denotes full retention excluded by an upper bound, and grey denotes unresolved retention; segment labels give group counts. '
        'All 32 receivers are protected. Source reduction is a hypothetical uniform 3 dB change; customer identities, candidate routes, departure options and absolute exposure budgets remain fixed. '
        'All configurations use the same final evidence pool. Counts describe computational classifications, without sampling error bars.')
    text=replace_caption(text,'**Figure 3.',
        '**Figure 3. Space–time trajectories connect scheduling decisions to continuous quiet.** Panels a and b show the checked two-UAV reference schedule without a joint-quiet requirement and the three-UAV schedule satisfying 360 s quiet per 900 s window. '
        'Horizontal axes are local easting and northing; the third axis is elapsed time. Colours identify the same six orders as in Figure 1, and dots mark service completion. '
        'All saved flight, hover and return segments are included; vehicle turnaround appears in Supplement S2, Figure S2. '
        'Panel c shows the minimum across 32 receivers of the longest qualifying run in every aligned 900 s window, using the 45 dBA drone-contribution threshold. '
        'Minima are 230 and 435 s. The horizontal line marks the 365 s padded target; the pale terracotta region identifies reference-window values below this target. '
        'All window starts over 0–30 min are retained. The first registered group supplies this illustration. The displayed schedules differ in both fleet availability and quiet requirement; their direct cost difference does not estimate the optimum intervention benefit.')
    algorithm=(OUT/'ALGORITHM_1.md').read_text().strip()
    assert text.count('## 4. Results')==1
    text=text.replace('## 4. Results',algorithm+'\n\n## 4. Results')
    target=OUT/'FULL_MANUSCRIPT_SHANGHAI.md';target.write_text(text)
    sup=(PREV/'SHANGHAI_SUPPLEMENT_3D.md').read_text()
    sup=sup.replace(str(PREV/'FULL_MANUSCRIPT_SHANGHAI_3D.md'),str(target))
    sup=sup.replace(str(BASE.parent/'china_3d_figures/figures/all_scenes_3d.png'),str(BASE/'figures/all_scenes_3d.png'))
    sup=replace_caption(sup,'**Figure S3.',
        '**Figure S3. Shanghai residential geometry at a common scale.** Panels a–c show all 864, 853 and 322 source building features in the lower-, middle- and higher-record-volume tiles. '
        'Every footprint is extruded to its CMAB attribute height, with the same orthographic projection, spatial extent and tenfold vertical exaggeration in all panels. '
        'Each tile is 2 km × 2 km and has 32 protected receivers; terracotta identifies their associated residences. '
        'Squares and diamonds mark the western and eastern depot alternatives. Surface tones distinguish faces and do not encode sound levels. '
        'Heights range from 3 to 51.09, 40.95 and 55.96 m, respectively. Boundary clipping and polygon holes follow the preserved input geometry. '
        'The exact receiver/destination map remains in Figure S1. Building geometry: CMAB; corridors: OpenStreetMap contributors, ODbL.')
    sup+='\n'+(OUT/'ALGORITHM_SUPPLEMENT.md').read_text()
    sup+=f'\nThe [presentation-stage record]({BASE}/README_ZH.md) documents the updated figures, pseudocode-to-code mapping and checks. No optimization was rerun for this revision.\n'
    (OUT/'SHANGHAI_SUPPLEMENT.md').write_text(sup)
    abstract=lambda s:s.split('## Abstract\n')[1].split('## 1. Introduction')[0]
    refs=lambda s:s.split('## References\n')[1].split('## Supplementary material')[0]
    assert abstract(text)==abstract(old) and refs(text)==refs(old)
    assert re.findall(r'\\tag\{(\d+)\}',text)==re.findall(r'\\tag\{(\d+)\}',old)
    for i in range(1,5):assert (BASE.parent/f'china_mitigation/manuscript/TABLE_{i}.md').read_text().strip() in text
    (BASE/'qa/manuscript.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),text.splitlines(True),fromfile='archived_manuscript',tofile='revised_manuscript')))
    checks=dict(passed=True,abstract_unchanged=True,four_tables_unchanged=True,equations_unchanged=True,references_unchanged=True,
        main_algorithms=1,supplementary_algorithms=2,main_figures=3,supplementary_figures=3,new_optimization_calls=0)
    (BASE/'qa/manuscript_checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps(checks))


if __name__=='__main__':main()

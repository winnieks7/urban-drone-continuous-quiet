"""Add verified spatial/temporal illustrations without changing archived results."""
from pathlib import Path
import difflib
import json
import re

BASE = Path(__file__).resolve().parent
OLD = BASE.parent / 'china_mitigation' / 'manuscript'
OUT = BASE / 'manuscript'


def main():
    assert not (BASE/'INVENTORY.json').exists(), 'Stage already archived'
    old = (OLD/'FULL_MANUSCRIPT_SHANGHAI.md').read_text()
    text = old.replace('**Figure 1.', '**Figure 2.').replace('(Table 3; Figure 1)', '(Table 3; Figure 2)')
    text = text.replace('(Figure 2). The displayed', '(Figure 3). The displayed')
    anchor = 'Data processing, coordinate assumptions, eligibility rules and the complete sampling manifest are given in Supplement S2.\n'
    assert text.count(anchor) == 1
    scene = f'''
Figure 1 places the first registered case within its building geometry and fixed-height corridors. The six displayed customer routes are shared by both schedules examined in Figure 3. This spatial view locates the service operations relative to protected residences; the space–time view then shows the timing decisions. All three tiles are shown at the same scale in Supplement S2, Figure S3.

![Shanghai building geometry and fixed-height flight paths]({BASE}/figures/scene_3d.png)

**Figure 1. Residential setting and physical flight paths in the first Shanghai case.** The 2 km × 2 km tile contains 864 source building features, shown using CMAB footprints and attribute heights. Terracotta highlights the buildings associated with the 32 protected ground-projected receivers. Squares and diamonds locate the western and eastern depot alternatives; the illustrated schedules use the western depot. Colours identify the six served orders, and dots mark their destinations. Outbound and return paths retrace one another at the modelled 60 m height; shared path sections overlap in this spatial projection. Coordinates are local easting and northing. The height scale is exaggerated tenfold for legibility. Building geometry supplies spatial context; flight height remains fixed, and shielding and reflections are outside the acoustic model. Corridor data: OpenStreetMap contributors, ODbL.
'''
    text = text.replace(anchor, anchor + scene)
    text = text.replace(
        'Both use the nominal source. The illustration shows how a different allocation of flight activity can create longer low-contribution intervals;',
        'Both use the nominal source and the same six spatial routes. Their departure times differ, relocating flight activity in time without changing those paths. The illustration links this temporal allocation to longer low-contribution intervals;')
    old_image = f'![Checked schedules for the first registered group]({OLD.parent}/summary/first_group_schedule.png)'
    assert text.count(old_image) == 1
    text = text.replace(old_image, f'![Space–time trajectories and continuous quiet in the first registered group]({BASE}/figures/spacetime_comparison.png)')
    old_caption = next(p for p in old.split('\n\n') if p.startswith('**Figure 2.'))
    new_caption = '''**Figure 3. Space–time trajectories connect scheduling decisions to continuous quiet.** Panels a and b show the checked two-UAV reference schedule without a joint-quiet requirement and the three-UAV schedule satisfying 360 s quiet per 900 s window, respectively. Horizontal axes are local easting and northing; the vertical axis is elapsed time, not altitude. Colours identify the same six orders as in Figure 1, and dots mark service completion. Every saved flight, destination-hover and return segment is included; vehicle turnaround is shown in the complementary Gantt view in Supplement S2, Figure S2. Panel c shows the minimum, across all 32 receivers, of the longest qualifying run in each aligned 900 s window, using the 45 dBA drone-contribution threshold. Minima are 230 and 435 s; the padded grid target is 365 s. The first registered group was retained as the illustration. The displayed schedules differ in both fleet availability and joint-quiet requirement; their direct cost difference is not used to estimate the optimum intervention benefit.'''
    # The original second caption has not been renamed by the first-figure edit.
    assert text.count(old_caption) == 1
    text = text.replace(old_caption, new_caption)
    text = text.replace(str(OLD/'SHANGHAI_SUPPLEMENT.md'), str(OUT/'SHANGHAI_SUPPLEMENT_3D.md'))
    text = text.replace('*English working manuscript, 30 September 2026.', '*English working manuscript with spatial and space–time figures, 30 September 2026.')
    for i in range(1,5):
        table = (OLD/f'TABLE_{i}.md').read_text().strip()
        assert table in old and table in text, f'Table {i} changed'
    abstract = lambda s:s.split('## Abstract\n',1)[1].split('## 1. Introduction',1)[0]
    assert abstract(old) == abstract(text)
    assert re.findall(r'\\tag\{(\d+)\}', old) == re.findall(r'\\tag\{(\d+)\}', text)
    refs = lambda s:s.split('## References\n',1)[1].split('## Supplementary material',1)[0]
    assert refs(old) == refs(text)
    OUT.mkdir(exist_ok=True)
    target = OUT/'FULL_MANUSCRIPT_SHANGHAI_3D.md'
    target.write_text(text)
    supplement = (OLD/'SHANGHAI_SUPPLEMENT.md').read_text()
    supplement += f'''
## Spatial and space–time illustrations

The revised [main manuscript]({target}) adds building-height context and exact space–time trajectories. These illustrations reconstruct archived schedules and do not introduce new optimization runs. The first registered group, 24 July 2022 in the lower-record-volume tile with the western depot, supplies both displayed schedules. Orders 0, 1, 2, 7, 8 and 11 all use route 0 in both schedules. Local coordinates are metres in EPSG:32651 after subtraction of the tile origin; main-figure horizontal axes use kilometres. The source GeoJSON building coordinates are transformed from longitude/latitude and clipped to the original tile boundary before extrusion. No source feature is removed and no building height is invented. Polygon holes are preserved.

All physical flight segments are at the modelled 60 m height. For the space–time panels, each stored leg endpoint is paired with its exact absolute time. Destination hover and return flight are retained; the model does not supply ascent or descent trajectories. Vehicle turnaround remains in the Gantt view below. Shared sections can overlap in the physical view, whereas the time axis separates successive uses of a corridor.

![Vehicle schedules including return and turnaround]({OLD.parent}/summary/first_group_schedule.png)

**Figure S2. Vehicle occupation for the schedules displayed in main Figure 3.** This is the original archived Gantt and quiet-window figure. Colours identify the same six orders, ticks mark service completion, and bars include return and turnaround. The reference uses two UAVs without a joint-quiet requirement; the quiet-feasible schedule uses three UAVs with the 360 s requirement. The bottom panel shows the minimum longest qualifying run across 32 receivers for each aligned window. The comparison illustrates two feasible schedules under different requirements; fixed-q capacity bounds establish the fleet-enabled restoration.

![Building-height context for all registered Shanghai tiles]({BASE}/figures/all_scenes_3d.png)

**Figure S3. Three-dimensional building context for all Shanghai layouts.** Panels a–c retain every source building feature in the lower-, middle- and higher-record-volume tiles: 864, 853 and 322 features, respectively. Each footprint is extruded to its CMAB attribute height; features intersecting the boundary are clipped to the same 2 km × 2 km tile used in the experiments. Heights range from 3 to 51.09, 40.95 and 55.96 m, respectively. Terracotta identifies buildings associated with protected receivers, and depot symbols match main Figure 1. All panels use the same horizontal and height ranges, with tenfold vertical exaggeration; E and N denote local easting and northing. Height is shown in metres. These views complement the exact receiver/destination map in Figure S1. Building context does not add urban shielding or reflection physics. Corridor data: OpenStreetMap contributors, ODbL.

The [figure-stage record]({BASE}/README_ZH.md), [input hashes]({BASE}/INPUT_HASHES.json) and [data checks]({BASE}/DATA_CHECKS.json) document geometry transformations and schedule identity. Editable PDF/SVG figures, high-resolution PNG previews, the full trajectory-segment CSV, schedule-time CSV and rolling-window values are preserved in `city_acoustic/china_3d_figures/`. Dense building surfaces are rasterized at 600 dpi in vector exports; axes, text and trajectory lines remain vector elements. Python reconstruction and plotting scripts are included. Original empirical tables, abstract values and adverse or unresolved results are unchanged.
'''
    (OUT/'SHANGHAI_SUPPLEMENT_3D.md').write_text(supplement)
    (BASE/'qa/manuscript.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),text.splitlines(True),fromfile=str(OLD/'FULL_MANUSCRIPT_SHANGHAI.md'),tofile=str(target))))
    checks = dict(passed=True,abstract_unchanged=True,four_tables_unchanged=True,equations_unchanged=True,references_unchanged=True,
        main_figure_numbers=re.findall(r'\*\*Figure (\d+)\.',text),new_optimization_calls=0)
    assert checks['main_figure_numbers'] == ['1','2','3']
    (BASE/'qa/manuscript_checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps(checks))


if __name__=='__main__':
    main()

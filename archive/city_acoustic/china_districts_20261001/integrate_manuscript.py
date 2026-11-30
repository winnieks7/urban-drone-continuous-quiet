"""Integrate district context while preserving all scientific results and algorithms."""
from pathlib import Path
import json,re,shutil
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;OLD=CITY/'china_study_area_20261001'
OFFICIAL='https://mzj.sh.gov.cn/MZ_zhuzhan1539_0-2-8-1459/20260727/0534d80cdd8d4507ab8f9e3c0f7849c2.html'

def main():
    previous=(OLD/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').read_text();paper=previous
    old_paragraph=next(p for p in paper.split('\n\n') if p.startswith('Figure 1 locates the three study areas'))
    paragraph='Figure 1 locates the three study areas within Shanghai, showing the administrative districts and the eligible grid used for selection. The lower-record-volume tile lies mainly in Jiading and crosses small parts of Putuo and Changning; the middle- and higher-record-volume tiles lie in Pudong New Area. The same geographic design supports comparisons of service commitments, fleet capacity and source reduction.'
    old_caption=next(p for p in paper.split('\n\n') if p.startswith('**Figure 1.'))
    caption='**Figure 1. Shanghai study areas in their district context.** a, Regional locator in eastern China. b, Shanghai municipal and district boundaries with all 234 eligible 2 km × 2 km cells; the dashed rectangle marks the extent enlarged in c. c, Locations of the three selected tiles, with thin grey district boundaries and selected district labels. L, M and H denote lower, middle and higher record volume, selected at the 25th, 50th and 75th percentile ranks of the eligible-cell counts. L intersects Jiading, Putuo and Changning, with most of its area in Jiading; M and H are within Pudong New Area. The bottom labels give district context, record counts and derived tile-centre coordinates. Grey fill retains the complete candidate-grid layer, spatially cropped in c. Selection precedes the optimization outcomes. City maps use WGS84 / UTM zone 51N, metric scale bars and true north. Physical land: [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/). Boundaries: [OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright), snapshot 1 October 2026. Coordinate assumptions and geometric overlap checks are documented in Supplement S2.'
    paper=paper.replace(old_paragraph,paragraph).replace(old_caption,caption)
    paper=paper.replace(str(OLD/'figures/study_area.png'),str(BASE/'figures/study_area.png'))
    paper=paper.replace(str(OLD/'manuscript/SHANGHAI_SUPPLEMENT.md'),str(BASE/'manuscript/SHANGHAI_SUPPLEMENT.md'))
    (BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').write_text(paper)
    sup=(OLD/'manuscript/SHANGHAI_SUPPLEMENT.md').read_text();sup_old=sup
    start=sup.index('### Study-area geography and map provenance')
    stop=sup.index('![Shanghai layouts, receivers and paired depots]',start)
    old_section=sup[start:stop]
    section=old_section.split('The square tile boundaries')[0]
    section+='''The square tile boundaries are defined in EPSG:32651 and each has area 4 km². Centre coordinates are obtained by transforming the UTM centre to WGS84 longitude/latitude; four-decimal display precision does not establish the accuracy of the unconfirmed LaDe coordinate datum. All three selected polygons are contained in the OpenStreetMap Shanghai municipal geometry. All 234 eligible cells remain fully displayed in panel b, retaining the original broad-box selection even where a cell meets or crosses the municipal context boundary. The enlarged panel intersects 185 cells from this same layer.

The boundary overlay identifies the following geometric district overlaps. Percentages refer to the area of the fixed square tile, not the distribution of residents, deliveries or noise exposure.

| Tile | District | Mapped tile area (%) | Contains tile centre |
|---|---|---:|---|
'''
    assignments=json.loads((BASE/'source_data/tile_district_intersections.json').read_text())
    for t in assignments:
        for r in sorted(t['districts'],key=lambda r:-r['share']):
            section+=f"| {t['code']} | {r['district']} | {100*r['share']:.2f} | {'Yes' if r['contains_centre'] else 'No'} |\n"
    section+='''
Municipal and district geometries come from an OpenStreetMap snapshot at 02:02:04 UTC on 1 October 2026. The query retrieves Shanghai relation 913067 and all 16 administrative-level-6 subrelations. Outer and inner way rings are reconstructed with checks for closure and valid polygons. District polygons do not overlap in area; their union agrees with the municipal geometry within the displayed Shanghai extent. Remote components in some source relations are preserved in the input geometry and lie outside the figure viewport. The 16 district names are checked against the '''+f'[Shanghai Civil Affairs table as of 30 June 2026]({OFFICIAL})'+'''. This checks administrative naming and completeness, rather than validating the boundary coordinates against an official survey.

The physical land background is [Natural Earth 1:10m land, version 5.1.1](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/), provided in the [public domain](https://www.naturalearthdata.com/about/terms-of-use/). It is a generalized coastline layer. The regional locator uses a Lambert azimuthal equal-area projection centred at 117° E, 32° N. City panels use EPSG:32651, and north arrows follow transformed true north at each panel centre. Administrative borders may extend over water; they are drawn separately from physical land. OpenStreetMap data are attributed to [OpenStreetMap contributors under ODbL](https://www.openstreetmap.org/copyright). Neither municipal nor district boundaries enter the scheduling or acoustic model.

'''
    section+=f'The [district-map record]({BASE}/README_ZH.md), [source provenance]({BASE}/SOURCE_PROVENANCE.json), [tile-overlap table]({BASE}/source_data/tile_district_intersections.csv) and [geometric checks]({BASE}/qa/district_geometry_checks.json) preserve the inputs and transformations. The [derived centre table]({OLD}/source_data/selected_tile_centres.csv) and all original experimental geometry remain unchanged. No experiments were rerun for this addition.\n\n'
    sup=sup[:start]+section+sup[stop:]
    sup=sup.replace(str(OLD/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'),str(BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'))
    (BASE/'manuscript/SHANGHAI_SUPPLEMENT.md').write_text(sup)
    (BASE/'manuscript/FIGURE_1_CAPTION.md').write_text(caption+'\n')
    for name in ['ALGORITHM_1.md','ALGORITHM_SUPPLEMENT.md']:shutil.copy2(OLD/'manuscript'/name,BASE/'manuscript'/name)
    inverse=paper.replace(paragraph,old_paragraph).replace(caption,old_caption).replace(str(BASE/'figures/study_area.png'),str(OLD/'figures/study_area.png')).replace(str(BASE/'manuscript/SHANGHAI_SUPPLEMENT.md'),str(OLD/'manuscript/SHANGHAI_SUPPLEMENT.md'))
    assert inverse==previous
    inverse_sup=sup.replace(section,old_section).replace(str(BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'),str(OLD/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'))
    assert inverse_sup==sup_old
    for i in range(1,5):assert (CITY/f'china_mitigation/manuscript/TABLE_{i}.md').read_text().strip() in paper
    assert re.findall(r'\\tag\{(\d+)\}',paper)==[str(i) for i in range(1,12)]
    assert re.findall(r'\*\*Figure (\d+)\.',paper)==['1','2','3','4']
    assert re.findall(r'\*\*Figure S(\d+)\.',sup)==['1','2','3']
    checks=dict(passed=True,only_geographic_text_caption_and_figure_link_changed=True,abstract_unchanged=True,all_four_result_tables_unchanged=True,eleven_equations_unchanged=True,references_unchanged=True,algorithms_unchanged=True,original_experiment_geometry_unchanged=True,main_figures=4,supplementary_figures=3,new_optimization_calls=0)
    (BASE/'qa/manuscript_checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps(checks))
if __name__=='__main__':main()
